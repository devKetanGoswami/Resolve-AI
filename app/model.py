"""Run the Sentence Transformers MiniLM export without a PyTorch runtime."""

from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
ROOT = Path("models") / REVISION
BASE = (
    f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}"
)


def download():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name in ("tokenizer.json", "onnx/model_quint8_avx2.onnx"):
        target = ROOT / Path(name).name
        if not target.exists():
            temp = target.with_suffix(".part")
            urlretrieve(f"{BASE}/{name}", temp)
            temp.replace(target)


class Encoder:
    def __init__(self):
        self.tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(
            str(ROOT / "model_quint8_avx2.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )

    def encode(self, texts):
        tokens = self.tokenizer.encode_batch(texts)
        inputs = {
            name: np.array([getattr(t, attr) for t in tokens], dtype=np.int64)
            for name, attr in [
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            ]
        }
        hidden = self.session.run(None, inputs)[0]
        mask = inputs["attention_mask"][:, :, None].astype(np.float32)
        pooled = (hidden * mask).sum(1) / mask.sum(1)
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)


if __name__ == "__main__":
    download()
    print(Encoder().encode(["Support"]).shape)
