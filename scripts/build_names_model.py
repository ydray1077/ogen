"""Make the file the agent finds names with: GolemPII-v2-small (MIT, by CordwainerSmith), packed to run without PyTorch.
Needed only to change the model; everyone else downloads the result (services/agent/get_names_model.py).

    uv run --no-project --python 3.12 --with torch,transformers,onnx,onnxruntime scripts/build_names_model.py OUT_DIR
"""
import shutil
import sys
import tarfile
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModelForTokenClassification

REPO, REVISION = "CordwainerSmith/GolemPII-v2-small", "0875236e36d03279dbd19ab07f4b906e68d73977"
FILES = ["config.json", "tokenizer.json", "model.safetensors", "LICENSE"]


class Logits(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids, attention_mask):
        return self.model(input_ids=input_ids, attention_mask=attention_mask).logits


out = Path(sys.argv[1]) / "names_model"
out.mkdir(parents=True, exist_ok=True)
source = Path(snapshot_download(REPO, revision=REVISION, allow_patterns=FILES))
model = AutoModelForTokenClassification.from_pretrained(source, attn_implementation="eager").eval()
ids = torch.randint(5, 1000, (1, 12))
axes = {"input_ids": {1: "tokens"}, "attention_mask": {1: "tokens"}}
torch.onnx.export(Logits(model), (ids, torch.ones_like(ids)), out / "full.onnx", dynamo=False, opset_version=17,
                  input_names=list(axes), output_names=["logits"], dynamic_axes=axes)
# Unsigned weights: signed ones overflow on processors without VNNI (some t3 servers) and names are missed.
quantize_dynamic(out / "full.onnx", out / "model.onnx", weight_type=QuantType.QUInt8)
(out / "full.onnx").unlink()
for name in ("config.json", "tokenizer.json", "LICENSE"):
    shutil.copy(source / name, out / name)
with tarfile.open(out.with_suffix(".tar.gz"), "w:gz") as tar:
    tar.add(out, arcname="names_model")
