"""Optional, local Qwen3-VL solver. No Bank access, training, or implicit downloads.

Only task inputs are sent to the model. Correctness is decided by a separate
evaluator after the raw predictions have been sealed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MODEL_ID = "Qwen/Qwen3-VL-2B-Instruct"
REVISION = "89644892e4d85e24eaac8bacfd4f463576704203"
SYSTEM = "Solve the supplied visual or grid task. Return only the requested JSON object. Do not claim verification, training exclusion, or developmental stages."


def parse_answer(text: str, kind: str) -> Any:
    """Parse a JSON answer without executing model output or accepting pass flags."""
    decoder = json.JSONDecoder()
    for position, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[position:])
        except (ValueError, TypeError):
            continue
        if not isinstance(value, dict):
            continue
        if kind == "grid":
            grid = value.get("grid")
            if (isinstance(grid, list) and 1 <= len(grid) <= 30
                    and all(isinstance(row, list) and 1 <= len(row) <= 30 for row in grid)
                    and len({len(row) for row in grid}) == 1
                    and all(type(cell) is int and 0 <= cell <= 9 for row in grid for cell in row)):
                return grid
        elif kind == "physics" and isinstance(value.get("answer"), str) and value["answer"] in {"conserved", "violated"}:
            return value["answer"]
        elif kind == "probe" and isinstance(value.get("answer"), str) and value["answer"] in {"possible", "impossible"}:
            return value["answer"]
    return None


class LocalQwenSolver:
    def __init__(self, model_directory: Path, *, device: str = "cuda"):
        import torch
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
        self.torch = torch
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable; choose an explicit supported device")
        self.device = device
        if device == "cuda":
            # Fail within a bounded allocation rather than spilling into WDDM
            # shared memory on an 8 GB desktop GPU.
            torch.cuda.set_per_process_memory_fraction(.8)
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            model_directory, local_files_only=True, trust_remote_code=False,
            dtype=torch.bfloat16 if device == "cuda" else torch.float32,
            attn_implementation="sdpa",
        ).to(device).eval()
        self.processor = AutoProcessor.from_pretrained(
            model_directory, local_files_only=True, trust_remote_code=False,
            min_pixels=128 * 128, max_pixels=256 * 256,
        )

    def solve(self, request: dict[str, Any]) -> dict[str, Any]:
        from PIL import Image
        allowed = {"id", "question", "images", "answer_kind", "max_new_tokens"}
        if set(request) - allowed or not request.get("id") or not request.get("question"):
            raise ValueError("input-only solver request required")
        content = [{"type": "text", "text": request["question"]}]
        for index, path in enumerate(request.get("images") or []):
            with Image.open(path) as image:
                pixels = image.convert("RGB").copy()
            content.extend([{"type": "text", "text": f"Frame {index}, chronological order:"},
                            {"type": "image", "image": pixels}])
        messages = [{"role": "system", "content": [{"type": "text", "text": SYSTEM}]},
                    {"role": "user", "content": content}]
        inputs = self.processor.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt")
        if inputs["input_ids"].shape[-1] > 4096:
            raise ValueError("input_token_budget_exceeded:4096")
        inputs = inputs.to(self.device)
        budget = int(request.get("max_new_tokens", 128))
        if not 1 <= budget <= 1024:
            raise ValueError("generation budget outside 1..1024")
        with self.torch.inference_mode():
            outputs = self.model.generate(**inputs, max_new_tokens=budget, do_sample=False, max_time=180)
        tail = outputs[0, inputs["input_ids"].shape[-1]:]
        text = self.processor.decode(tail, skip_special_tokens=True)
        return {"id": request["id"], "raw_output": text,
                "prediction": parse_answer(text, request["answer_kind"]),
                "input_tokens": int(inputs["input_ids"].shape[-1]), "output_tokens": len(tail),
                "provider": "local-transformers", "model": MODEL_ID, "revision": REVISION,
                "confidence": None, "inferred": True}
