# Third-party code

`src/modules/vendor/irodori_tts` contains the inference dependency closure from
[Aratako/Irodori-TTS](https://github.com/Aratako/Irodori-TTS), commit
`382205679ebc32295b7d1bfb329327d04c8f4eed` (2026-11-09).
MIT license: `src/modules/vendor/IRODORI_LICENSE`.

Training scripts, dataset, optimizer, training progress, and Gradio helpers are omitted.
Some internal classes/functions for LoRA, speaker inversion, quantization conversion, and older
architectures remain because the official inference modules import them. The custom
node exposes trained LoRA adapters and Speaker Inversion embeddings for inference,
but no training or quantization conversion. It resolves v4.1-Small and v4-Large checkpoints,
including their official torchao quantized variants for inference.

Local modifications:

- `length_check.py` and `inference_runtime.py`: forward the per-step callback
  during all length-check passes and collect per-token timing only when requested.

- `attention.py`, `model.py`: opt-in Comfy Kitchen INT8 attention dispatch with
  a masked PyTorch SDPA fallback.

- `lora.py`: optional PEFT configuration argument for standalone torchao Linear
  layers. The integration uses an unmerged LoRA forward and preserves packed weights.

- `rf.py`: optional sampling step callback for ComfyUI progress/cancellation.
- `inference_runtime.py`: forwards that callback through single-request and
  batch inference to the RF sampler. Only `rf_velocity` checkpoints are accepted;
  MeanFlow is retained as an internal import dependency, not exposed by the node.
- `inference_runtime.py`: accepts a PCM-content reference cache identity from
  ComfyUI so regenerated temporary WAV paths/headers do not invalidate the cache.
- `inference_runtime.py`: converts tensors to the requested precision while moving
  them, avoiding temporary full-FP32 GPU allocation for BF16 loads. Complex rotary
  buffers retain their original dtype. Uses PyTorch's module conversion machinery
  to move torchao wrapper subclasses together with their packed weights.
- `inference_runtime.py`: optional CPU staging for ComfyUI Dynamic VRAM, while
  retaining the requested execution device in the runtime.
- `model.py`: optional execution-device override, because CPU-staged parameters
  no longer indicate the sampler's device. `dynamic_vram.py` supplies ComfyUI
  casting operations and preserves Irodori/T5Gemma2 normalization formulas.

DACVAE is installed separately from
[facebookresearch/dacvae](https://github.com/facebookresearch/dacvae) commit
`414c20785fc3a28373073ea8ef7a1316eeeaca6e`. It is not copied into this repository.

Pinned model revisions:

- Aratako/Irodori-TTS-v4.1-Small: `2b28324dc263ed5e6638b3cf3dd94c82ead07b4b`
- Aratako/Irodori-TTS-v4-Large: `2e0c55428ce97268a507f1feeb2478f8d9148e8b`
  (Gemma model license; see its model card and bundled terms/NOTICE).
- Aratako/Irodori-TTS-v4.1-Small-Quantized: `ef04e6c3ba56138ae23e86a2eabc004f76990e37` (MIT).
- Aratako/Irodori-TTS-v4-Large-Quantized: `bdef9592db4426bd1c99ccdf0cfc3a213223fb61` (Gemma).
- Aratako/Semantic-DACVAE-Japanese-32dim: `47376ee24834d7a05a48ebabfe3cde29b3c5e214`

The Small/ModernBERT and Large/T5Gemma2 inference paths require Transformers >=5.3,<6. The upstream
application requirements also cover training and other backbones; they are not
installed wholesale by this node. The shared `requirements.txt` includes PEFT 0.19.x
(Apache-2.0) for LoRA inference and torchao 0.16.x
([pytorch/ao](https://github.com/pytorch/ao), BSD-3-Clause) for official quantized
checkpoints. Gradio is not required.

The 2026-10-22/25 changes include rare-token splitting (`82c9980`), reference latent
caching (`73584b4`), the cuDNN SDPA opt-out (`a37cd8d`), cross-request batching
(`87b06bc`), and per-sample sampler masks/noise (`d050899`). Their inference
dependency closure includes the upstream `attention.py`, `token_split.py`, and
`meanflow.py`. FlashAttention-3 remains optional; SDPA is used when it is absent
or unsuitable for the GPU. No training scripts or optimizers are bundled.

## Irodori-TTS v5 Small

The v5 inference modules in `src/modules/vendor/irodori_v5` are adapted from [Irodori-TTS](https://github.com/Aratako/Irodori-TTS/tree/2cb61fbec0594815809cb59ed01487b1c7157060), under the accompanying MIT license. The integration uses the shared ComfyUI attention and watermark backends and supports CPU staging for Dynamic VRAM. [Model license and use conditions](https://huggingface.co/Aratako/Irodori-TTS-v5-Small/blob/c3d7e80b0a139367c55c366b1b66106fed10ba06/README.md)

The English v5 palette entries are translations of the Japanese [Drama-3-Japanese tag list](https://huggingface.co/Aratako/Drama-3-Japanese/blob/e3762febfc794eaa1d08ee9931215365f92968a8/TAG_LIST.md). They are free-form prompts for Irodori v5.

The inline tag search uses the upstream [Irodori-TTS tag catalog](https://github.com/Aratako/Irodori-TTS/blob/2cb61fbec0594815809cb59ed01487b1c7157060/docs/tags.csv), bundled as `web/tags.csv` under the upstream MIT license.
