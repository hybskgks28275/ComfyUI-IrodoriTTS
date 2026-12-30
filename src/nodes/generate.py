import gc
import hashlib
import logging
import tempfile
import threading
from pathlib import Path

import soundfile as sf
import torch

import comfy.model_management as mm
import comfy.utils
import folder_paths
from comfy_api.latest import io

from ..modules.models import DEFAULT_MODEL, MODEL_SPECS, resolve_models
from ..modules.adapters import (
    NONE, list_assets, resolve_asset, asset_fingerprint,
    validate_lora_strength, require_lora_support, apply_lora,
)
from ..modules.vendor.irodori_tts.attention import ATTENTION_BACKENDS, use_attention_backend
from ..modules.long_generation import split_long_text
from .reference_audio import ReferenceAudios

MODES = ["text", "text_caption", "text_reference", "text_caption_reference", "text_speaker", "text_caption_speaker"]
LOGGER = logging.getLogger(__name__)
_RUNTIME_LOCK = threading.Lock()
_RUNTIME = None
_RUNTIME_KEY = None
_RUNTIME_LORA_KEY = None
_RUNTIME_MANAGER = None


def _clear_runtime_cache():
    global _RUNTIME, _RUNTIME_KEY, _RUNTIME_MANAGER, _RUNTIME_LORA_KEY
    if _RUNTIME_MANAGER is not None:
        _RUNTIME_MANAGER.close()
        _RUNTIME_MANAGER = None
    _RUNTIME = None
    _RUNTIME_KEY = None
    _RUNTIME_LORA_KEY = None
    gc.collect()
    mm.soft_empty_cache()


def release_cached_runtime():
    """Release the shared runtime without racing an active generation."""
    if not _RUNTIME_LOCK.acquire(blocking=False):
        return "busy"
    try:
        if _RUNTIME is None and _RUNTIME_MANAGER is None:
            return "empty"
        _clear_runtime_cache()
        LOGGER.info("[Irodori TTS] Released cached model and codec")
        return "released"
    finally:
        _RUNTIME_LOCK.release()


def prepare_reference(audio: dict, path: Path) -> str:
    waveform = audio["waveform"]
    sample_rate = audio["sample_rate"]
    if not isinstance(waveform, torch.Tensor) or waveform.ndim != 3:
        raise ValueError("reference_audio must be ComfyUI AUDIO with shape [batch, channels, samples].")
    if waveform.shape[0] != 1:
        raise ValueError("Connect reference clips individually; batched audio is not supported.")
    if waveform.shape[1] < 1 or waveform.shape[2] < 1:
        raise ValueError("Reference audio is empty.")
    if not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError("Reference audio sample_rate must be a positive integer.")
    waveform = waveform.detach().to(device="cpu", dtype=torch.float32)
    if not torch.isfinite(waveform).all():
        raise ValueError("Reference audio contains NaN or Inf.")
    # The official runtime handles sample-rate conversion and loudness normalization.
    mono = waveform[0].mean(dim=0).numpy()
    sf.write(str(path), mono, sample_rate, subtype="FLOAT")
    # Float WAV headers may contain a changing PEAK timestamp. Hash the PCM
    # and rate instead of the temporary path or serialized container bytes.
    digest = hashlib.sha256(sample_rate.to_bytes(8, "little"))
    digest.update(mono.tobytes())
    return digest.hexdigest()


class IrodoriTTSGenerate(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="IrodoriTTSGenerate",
            display_name="Irodori TTS Generate",
            category="audio/Irodori TTS",
            description="Generate Japanese speech with compatible Irodori-TTS models from models.json. Reference audio transcripts are not required.",
            inputs=[
                io.Combo.Input("mode", options=MODES, default="text"),
                io.String.Input("text", multiline=True, default="こんにちは。音声合成のテストです。"),
                io.Int.Input("seed", default=0, min=0, max=0xffffffffffffffff,
                             control_after_generate=True),
                io.Int.Input("steps", default=40, min=1, max=200),
                io.Float.Input("cfg_text", default=3.0, min=0.0, max=20.0, step=0.1),
                io.Float.Input("cfg_reference", default=5.0, min=0.0, max=20.0, step=0.1),
                io.Float.Input("cfg_caption", default=3.0, min=0.0, max=20.0, step=0.1),
                io.Float.Input("seconds", default=0.0, min=0.0, max=60.0, step=0.1,
                               tooltip="Use 0 to predict the duration automatically, or specify a fixed duration in seconds."),
                io.Float.Input("duration_scale", default=1.0, min=0.1, max=3.0, step=0.05),
                io.Combo.Input("device", options=["auto", "cuda", "cpu"], default="auto"),
                io.Combo.Input("precision", options=["fp32", "bf16", "fp16"], default="fp32",
                               tooltip="Precision for non-quantized models. Quantized models always use BF16."),
                io.Combo.Input("codec_device", options=["cpu", "cuda"], default="cpu"),
                io.Boolean.Input("allow_download", default=True,
                                 tooltip="Download missing model files on the first run."),
                io.String.Input("caption", optional=True, multiline=True, default="",
                                tooltip="Describe vocal expression and speaking style for text_caption and text_caption_reference modes."),
                io.MultiType.Input("reference_audio", [io.Audio, ReferenceAudios], optional=True,
                                   tooltip="Connect one or more clips from Load Reference Audios, or one clip from the standard Load Audio node."),
                io.Boolean.Input("unload_after_generate", optional=True, default=False,
                                 tooltip="Keep the model for reuse when disabled. Release it after generation when enabled."),
                # Append new widgets so existing workflows retain positional values.
                io.Combo.Input("model_name", options=list(MODEL_SPECS), optional=True, default=DEFAULT_MODEL,
                               tooltip="Choose a model from models.json. Restart ComfyUI after editing the list. Quantized models use CUDA and BF16. Changing the model reloads it."),
                io.Boolean.Input("dynamic_vram", optional=True, default=True,
                                 tooltip="Offload TTS model weights as needed when ComfyUI Dynamic VRAM is enabled. Otherwise, or on CPU, use standard loading. Codec device is configured separately."),
                io.Combo.Input("speaker_embedding", options=list_assets("speakers"), optional=True, default=NONE,
                               tooltip="Speaker Inversion file under models/irodori_tts/speakers. Used only in text_speaker and text_caption_speaker modes."),
                io.Combo.Input("speaker_uncond_mode", options=["mask", "noise"], optional=True, default="mask",
                               tooltip="Unconditional speaker guidance method for Speaker Inversion."),
                io.Combo.Input("lora_adapter", options=list_assets("loras"), optional=True, default=NONE,
                               tooltip="PEFT adapter folder under models/irodori_tts/loras. Select none to use the base model."),
                io.Float.Input("lora_strength", optional=True, default=1.0, min=0.0, max=2.0, step=0.05,
                               tooltip="LoRA scale multiplier. 1 uses the trained adapter scale. Changing the adapter or strength reloads the model."),
                io.Boolean.Input("split_rare_tokens", optional=True, default=True,
                                 tooltip="Correct listed words in v5 without reloading weights. v4 Small splits rare tokens and reloads on change. Large is unaffected."),
                io.Combo.Input("attention_backend", options=list(ATTENTION_BACKENDS), optional=True, default="auto",
                               tooltip="Auto uses FlashAttention-3 when available or PyTorch SDPA. Comfy Kitchen uses INT8 attention when supported and falls back to SDPA."),
                io.Boolean.Input("length_check", optional=True, default=False,
                                 tooltip="For v4.1-Small with automatic duration, check for excess length and regenerate at a shorter duration when needed."),
                io.Boolean.Input("long_generation", optional=True, default=False,
                                 tooltip="Generate long text in sections and return one joined audio clip."),
                io.Int.Input("chunk_max_chars", optional=True, default=80, min=20, max=1000,
                             tooltip="Target character count excluding tags. A scoped passage stays together even when longer."),
                io.Int.Input("pause_ms", optional=True, default=250, min=0, max=10000,
                             tooltip="Silence between sections in milliseconds. Set to 0 for no added pause."),
                io.String.Input("style_caption", optional=True, multiline=True, default="",
                                tooltip="v5 delivery, emotion and pace. May be combined with a reference or voice caption."),
                io.Float.Input("cfg_style", optional=True, default=5.0, min=0.0, max=20.0, step=0.1),
                io.Float.Input("cfg_tag", optional=True, default=5.0, min=0.0, max=20.0, step=0.1),
                io.Audio.Input("continuation_audio", optional=True),
                io.String.Input("original_text", optional=True, multiline=True, default="",
                                tooltip="v5 transcript of the preceding audio. Put only the new speech in Text."),
                io.Combo.Input("codec_model", options=["standard", "fast"], optional=True, default="standard",
                               tooltip="Standard outputs 48 kHz. Fast uses the smaller 24 kHz decoder."),
                io.Boolean.Input("predict_only", optional=True, default=False,
                                 tooltip="Estimate audio duration including pauses. Skip sampling and saving."),
                io.Boolean.Input("cuda_graph", optional=True, default=False,
                                 tooltip="Capture v5 RF sampling on NVIDIA GPUs. Requires resident weights and additional VRAM."),
            ],
            outputs=[io.Audio.Output("audio")],
        )

    @classmethod
    def execute(cls, mode, text, seed, steps, cfg_text, cfg_reference, cfg_caption,
                seconds, duration_scale, device, precision, codec_device, allow_download,
                caption="", reference_audio=None, unload_after_generate=False,
                model_name=DEFAULT_MODEL, dynamic_vram=True, speaker_embedding=NONE,
                speaker_uncond_mode="mask", lora_adapter=NONE, lora_strength=1.0,
                split_rare_tokens=True, attention_backend="auto", length_check=False,
                long_generation=False, chunk_max_chars=80, pause_ms=250, style_caption="", cfg_style=5.0, cfg_tag=5.0,
                continuation_audio=None, original_text="", codec_model="standard", predict_only=False, cuda_graph=False) -> io.NodeOutput:
        global _RUNTIME, _RUNTIME_KEY, _RUNTIME_MANAGER, _RUNTIME_LORA_KEY
        if model_name not in MODEL_SPECS:
            raise ValueError(f"Unsupported model_name: {model_name}")
        v5 = MODEL_SPECS[model_name][0] in {
            "Aratako/Irodori-TTS-v5-Small", "Aratako/Irodori-TTS-v5-Small-Quantized",
        }
        if not v5 and (seconds > 30 or style_caption.strip() or continuation_audio is not None or original_text.strip()):
            raise ValueError("Style caption, continuation and durations over 30 seconds require v5.")
        if (continuation_audio is not None) != bool(original_text.strip()):
            raise ValueError("Provide both continuation_audio and its original_text.")
        if continuation_audio is not None and long_generation:
            raise ValueError("Disable split generation when providing continuation audio.")
        if mode not in MODES:
            raise ValueError(f"Unsupported mode: {mode}")
        if not text.strip():
            raise ValueError("Enter text to synthesize.")
        if long_generation and pause_ms < 0:
            raise ValueError("pause_ms must be nonnegative.")
        chunks = split_long_text(text, chunk_max_chars) if long_generation else [text]
        use_reference = mode in {"text_reference", "text_caption_reference"}
        use_speaker = mode in {"text_speaker", "text_caption_speaker"}
        use_caption = mode in {"text_caption", "text_caption_reference", "text_caption_speaker"}
        if speaker_uncond_mode not in {"mask", "noise"}:
            raise ValueError("speaker_uncond_mode must be mask or noise.")
        speaker_path = resolve_asset("speakers", speaker_embedding) if use_speaker else None
        if use_speaker and speaker_path is None:
            raise ValueError("This mode requires a speaker_embedding.")
        if use_speaker and reference_audio is not None:
            raise ValueError("Speaker Inversion cannot be combined with reference_audio. Disconnect reference_audio.")
        validate_lora_strength(lora_strength)
        lora_path = resolve_asset("loras", lora_adapter)
        if lora_strength == 0:
            lora_path = None
        if lora_path:
            require_lora_support()
        lora_stamp = asset_fingerprint(lora_path)
        references = []
        if use_reference:
            if isinstance(reference_audio, dict):
                references = [reference_audio]
            elif isinstance(reference_audio, (list, tuple)):
                references = list(reference_audio)
            elif reference_audio is not None:
                raise ValueError("Connect Load Reference Audios or Load Audio to reference_audio.")
        if use_reference and not references:
            raise ValueError("This mode requires reference_audio. Connect a reference audio loader.")
        if use_caption and not caption.strip() and not (v5 and style_caption.strip()):
            raise ValueError("This mode requires a caption.")
        if device not in {"auto", "cuda", "cpu"} or codec_device not in {"cuda", "cpu"}:
            raise ValueError("Invalid device / codec_device.")
        device = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
        if (device == "cuda" or codec_device == "cuda") and not torch.cuda.is_available():
            raise ValueError("CUDA is unavailable. Set device and codec_device to cpu.")
        if precision not in {"fp32", "bf16", "fp16"}:
            raise ValueError("precision must be fp32, bf16 or fp16.")
        if "/" in model_name:
            from ..modules.quantized_runtime import resolve_quantized_precision
            precision = resolve_quantized_precision(model_name, device, precision)
        if precision == "fp16" and device != "cuda":
            raise ValueError("FP16 requires CUDA.")
        if precision == "bf16" and (device != "cuda" or not torch.cuda.is_bf16_supported()):
            raise ValueError("bf16 requires a compatible CUDA GPU. Set precision to fp32.")

        # Lazy import keeps node discovery independent of optional codec dependencies.
        if v5:
            from ..modules.vendor.irodori_v5.inference_runtime import InferenceRuntime, RuntimeKey, SamplingRequest
        else:
            from ..modules.vendor.irodori_tts.inference_runtime import InferenceRuntime, RuntimeKey, SamplingRequest
        use_dynamic = bool(dynamic_vram and device == "cuda" and
                           getattr(getattr(comfy, "memory_management", None), "aimdo_enabled", False))

        mm.throw_exception_if_processing_interrupted()
        use_graph = bool(cuda_graph and v5 and device == "cuda" and torch.version.hip is None
                         and not use_dynamic and "/" not in model_name and not predict_only)
        if cuda_graph and not use_graph and not predict_only:
            LOGGER.info("[Irodori TTS] CUDA Graph skipped. Requires non-quantized v5 on NVIDIA CUDA without Dynamic VRAM.")
        if use_graph:
            LOGGER.info("[Irodori TTS] CUDA Graph enabled for v5 RF sampling.")
        progress = comfy.utils.ProgressBar(len(chunks) * steps + 3)
        # Share one runtime across node instances and serialize its use/replacement.
        with _RUNTIME_LOCK, use_attention_backend(attention_backend):
            succeeded = False
            try:
                with tempfile.TemporaryDirectory(prefix="irodori-") as tmp:
                    preceding_path = None
                    if continuation_audio is not None:
                        preceding_path = Path(tmp) / "preceding.wav"
                        prepare_reference(continuation_audio, preceding_path)
                    reference_paths = []
                    reference_cache_key = []
                    for index, audio in enumerate(references):
                        mm.throw_exception_if_processing_interrupted()
                        reference_path = Path(tmp) / f"reference_{index:04d}.wav"
                        content_key = prepare_reference(audio, reference_path)
                        reference_paths.append(str(reference_path))
                        reference_cache_key.append(content_key)
                    checkpoint, codec = resolve_models(Path(folder_paths.models_dir) / "irodori_tts", allow_download, model_name, codec_model)
                    mm.throw_exception_if_processing_interrupted()
                    key = RuntimeKey(
                        checkpoint=str(checkpoint), model_device=device, model_precision=precision,
                        codec_repo=str(codec), codec_device=codec_device, codec_precision="fp32",
                        comfy_dynamic_vram=use_dynamic, split_rare_tokens=False if v5 else split_rare_tokens)
                    if not use_dynamic:
                        mm.unload_all_models()
                    lora_key = (lora_stamp, lora_strength if lora_path else None)
                    if _RUNTIME is None or _RUNTIME_KEY != key or _RUNTIME_LORA_KEY != lora_key:
                        # Free the previous model before allocating its replacement.
                        _clear_runtime_cache()
                        LOGGER.info("[Irodori TTS] Loading %s (%s / %s)", model_name, device, precision)
                        # ComfyUI wraps execution in inference_mode. torchao's
                        # tensor reconstruction/transfer requires normal tensors;
                        # synthesis enters its own inference_mode afterwards.
                        with torch.inference_mode(False), torch.no_grad():
                            runtime_class = InferenceRuntime
                            if lora_path and v5:
                                from ..modules.personalized_v5 import PersonalizedV5Runtime
                                runtime_class = PersonalizedV5Runtime
                            elif lora_path:
                                from ..modules.personalized_runtime import PersonalizedRuntime
                                runtime_class = PersonalizedRuntime
                            _RUNTIME = runtime_class.from_key(key)
                            if lora_path:
                                apply_lora(_RUNTIME, lora_path, lora_strength)
                            if use_dynamic:
                                from ..modules.dynamic_vram import DynamicModel
                                _RUNTIME_MANAGER = DynamicModel(_RUNTIME.model, device)
                        _RUNTIME_KEY = key
                        _RUNTIME_LORA_KEY = lora_key
                    else:
                        LOGGER.info("[Irodori TTS] Reusing loaded %s (%s / %s)", model_name, device, precision)
                    if v5:
                        _RUNTIME.set_token_split(split_rare_tokens)
                    progress.update_absolute(1)
                    if _RUNTIME_MANAGER is not None:
                        with torch.inference_mode(False), torch.no_grad():
                            _RUNTIME_MANAGER.load()

                    completed_steps = 0

                    def step_callback(step, total):
                        nonlocal completed_steps
                        mm.throw_exception_if_processing_interrupted()
                        progress.update_absolute(completed_steps + step + 1,
                                                 completed_steps + total + remaining_chunks * steps + 3)
                        if step + 1 == total:
                            completed_steps += total

                    def log(message):
                        mm.throw_exception_if_processing_interrupted()
                        LOGGER.info("[Irodori TTS] %s", message)

                    predicted = 0.0
                    pieces = []
                    sample_rate = None
                    for index, chunk in enumerate(chunks):
                        remaining_chunks = len(chunks) - index - 1
                        mm.throw_exception_if_processing_interrupted()
                        if long_generation:
                            log(f"[long_generation] Section {index + 1}/{len(chunks)}")
                        if v5:
                            speaker_condition = use_reference or use_speaker
                            caption_text = caption.strip() if use_caption else ""
                            if speaker_condition and caption_text and style_caption.strip():
                                raise ValueError("Use one style description when a reference or speaker embedding is selected.")
                            conditions = dict(
                                rf_cuda_graph=use_graph,
                                voice_caption=(caption_text or None) if not speaker_condition else None,
                                style_caption=style_caption.strip() or (caption_text if speaker_condition else None),
                                cfg_scale_voice=cfg_caption, cfg_scale_style=cfg_style, cfg_scale_tag=cfg_tag,
                                continuation_wav=str(preceding_path) if preceding_path else None,
                                original_text=original_text.strip() or None,
                            )
                        else:
                            conditions = dict(caption=caption if use_caption else None, cfg_scale_caption=cfg_caption,
                                              no_ref=not (use_reference or use_speaker),
                                              reference_cache_key=tuple(reference_cache_key) if reference_paths else None)
                        request = SamplingRequest(
                            text=chunk, **conditions,
                            ref_wavs=reference_paths or None,
                            ref_embed=str(speaker_path) if speaker_path else None,
                            speaker_uncond_mode=speaker_uncond_mode,
                            seed=(seed + index) % (1 << 64), num_steps=steps,
                            cfg_scale_text=cfg_text, cfg_scale_speaker=cfg_reference,
                            seconds=seconds or None,
                            duration_scale=duration_scale,
                        )
                        if predict_only:
                            predicted += _RUNTIME.predict_seconds(request, log_fn=log)
                            progress.update_absolute(index + 1, len(chunks))
                            continue
                        if length_check and not v5 and request.seconds is None:
                            from ..modules.vendor.irodori_tts import length_check as duration_check
                            result, length_info = duration_check.synthesize(
                                _RUNTIME, request, log_fn=log, step_callback=step_callback,
                            )
                            log(f"[length_check] {length_info['length_check']}")
                        else:
                            result = _RUNTIME.synthesize(request, log_fn=log, step_callback=step_callback)
                        waveform = result.audio.detach().to(device="cpu", dtype=torch.float32).unsqueeze(0).contiguous()
                        if waveform.numel() == 0 or not torch.isfinite(waveform).all():
                            raise RuntimeError("Generated audio is empty or contains non-finite values. Retry with fp32 or a different seed.")
                        if sample_rate is None:
                            sample_rate = result.sample_rate
                        elif result.sample_rate != sample_rate or waveform.shape[:-1] != pieces[0].shape[:-1]:
                            raise RuntimeError("Audio format changed between sections.")
                        if index and pause_ms:
                            pieces.append(waveform.new_zeros((*waveform.shape[:-1], round(sample_rate * pause_ms / 1000))))
                        pieces.append(waveform)
                    if predict_only:
                        from comfy_execution.graph import ExecutionBlocker
                        predicted += (len(chunks) - 1) * pause_ms / 1000
                        log(f"Estimated audio duration: {predicted:.3f} s")
                        succeeded = True
                        return io.NodeOutput(ExecutionBlocker(None), ui={"irodori_seconds": [predicted]})
                    waveform = torch.cat(pieces, dim=-1) if len(pieces) > 1 else pieces[0]
                    progress.update_absolute(completed_steps + 3, completed_steps + 3)
                    succeeded = True
                    return io.NodeOutput({"waveform": waveform, "sample_rate": sample_rate}, ui={"irodori_seconds": []})
            finally:
                if unload_after_generate or not succeeded:
                    # Clear the entire runtime, including codec and watermark models.
                    _clear_runtime_cache()

    @classmethod
    def fingerprint_inputs(cls, mode="text", speaker_embedding=NONE, lora_adapter=NONE, **kwargs):
        speaker = resolve_asset("speakers", speaker_embedding) if mode in {"text_speaker", "text_caption_speaker"} else None
        return (asset_fingerprint(speaker), asset_fingerprint(resolve_asset("loras", lora_adapter)))
