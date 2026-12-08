"""Resolve model files under the active ComfyUI models directory."""

from pathlib import Path

from huggingface_hub import hf_hub_download


def model_file(subdir, repo, revision, filename):
    import folder_paths

    relative = Path(filename)
    if not relative.parts or relative.anchor or ".." in relative.parts:
        raise ValueError(f"Expected a relative model path, got {filename!r}")
    directory = Path(folder_paths.models_dir) / subdir
    path = directory / filename
    if not path.is_file():
        hf_hub_download(repo, filename, revision=revision, local_dir=str(directory))
    return path
