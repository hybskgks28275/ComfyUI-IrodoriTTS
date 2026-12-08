from contextlib import nullcontext

from .vendor.irodori_v5.inference_runtime import InferenceRuntime


class PersonalizedV5Runtime(InferenceRuntime):
    def _select_lora_adapter(self, req, **kwargs):
        # The node applies a fixed adapter before ComfyUI registers the model.
        return nullcontext()
