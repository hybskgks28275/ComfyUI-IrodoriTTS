"""Fast decoder loader adapted from Irodori-TTS 883a3ae for both runtimes."""
from pathlib import Path

import torch


def load_codec_model(dacvae_cls, location, device, dtype):
    if Path(location).parent.name.endswith("-Fast-Decoder"):
        payload = torch.load(location, map_location="cpu", weights_only=True, mmap=True)
        if payload.get("format") != "semantic-dacvae-fast-decoder":
            raise ValueError("Invalid fast decoder checkpoint.")
        model = _build_fast_decoder_model(dacvae_cls, payload)
        if dtype is not None:
            model.encoder.to(dtype=dtype)
            model.quantizer.to(dtype=dtype)
    else:
        model = dacvae_cls.load(location)
        if dtype is not None:
            model.to(dtype=dtype)
    return model.eval().to(device)


def _build_fast_decoder_model(dacvae_cls: type, payload: dict) -> torch.nn.Module:
    """A DACVAE with the encoder of ``payload`` and its LFM decoder in place of the DACVAE
    decoder, so that ``model.encode`` and ``model.decode`` work as for a DACVAE."""
    from .lfm_decoder import LFMDecoder

    version, kind = payload.get("version"), payload["decoder"].get("type")
    if version != 1 or kind != "lfm":
        raise ValueError(
            f"Unsupported fast-decoder codec file (version={version!r}, decoder type={kind!r}); "
            "update Irodori-TTS."
        )
    model = dacvae_cls(**payload["encoder"]["kwargs"])
    # The file has no weights for the DACVAE decoder and its input projection.
    missing, unexpected = model.load_state_dict(payload["encoder"]["state_dict"], strict=False)
    not_replaced = [k for k in missing if not k.startswith(("decoder.", "quantizer.out_proj."))]
    if unexpected or not_replaced:
        raise ValueError(
            "Fast-decoder codec file does not match its encoder: "
            f"unexpected={list(unexpected)[:5]} missing={not_replaced[:5]}"
        )
    decoder = LFMDecoder(**payload["decoder"]["config"])
    decoder.load_state_dict(payload["decoder"]["state_dict"])
    frame_rate = model.sample_rate / model.hop_length
    if decoder.sample_rate / decoder.samples_per_frame != frame_rate:
        raise ValueError(
            "Fast-decoder codec file: the decoder's frame rate differs from the encoder's."
        )
    # The LFM decoder reads the latent itself.
    model.quantizer.out_proj = torch.nn.Identity()
    model.decoder = decoder
    return model
