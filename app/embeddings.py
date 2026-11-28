"""Sentence embeddings (all-MiniLM-L6-v2 via ONNX, no torch) for the scope check.

Same model and pooling as the threshold experiment in history/semantic-cache-router:
mean pooling over token embeddings, then L2 normalisation, so a dot product
is cosine similarity. Model files (~90 MB) download once from the Hugging Face
Hub into the normal HF cache.

Train-ticket embeddings (24,184 x 384) take ~3 min on CPU to compute, so they
are cached in var/ next to the intent model.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

MODEL_REPO = "sentence-transformers/all-MiniLM-L6-v2"


def hub_file(repo: str, filename: str) -> str:
    """Path to a model file: from the local Hugging Face cache if it is there, else downloaded.

    A plain Hub download call asks the Hub for updates every time, even when the
    file is cached, so a slow or unreachable Hub could hang app startup for minutes.
    """
    from huggingface_hub import hf_hub_download
    try:
        return hf_hub_download(repo, filename, local_files_only=True)
    except Exception:  # not cached yet: download it once
        return hf_hub_download(repo, filename)


def lean_session(path: str):
    """An ONNX session that hands memory back after each run.

    By default ONNX Runtime keeps its largest working buffer for reuse: embedding the policies in one
    batch left the app at ~900 MB, over the 512 MB of a small cloud server (measured 28 Nov 2026)."""
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.enable_cpu_mem_arena = False
    # One worker thread per CPU core by default, and a cloud server reports the whole machine's cores.
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])


class Embedder:
    def __init__(self, repo: str = MODEL_REPO):
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        from tokenizers import Tokenizer

        self.repo = repo
        self.tokenizer = Tokenizer.from_file(hub_file(repo, "tokenizer.json"))
        self.tokenizer.enable_truncation(128)
        self.tokenizer.enable_padding()
        self.session = lean_session(hub_file(repo, "onnx/model.onnx"))
        self.input_names = {i.name for i in self.session.get_inputs()}

    def embed(self, texts: list[str], batch_size: int = 256) -> np.ndarray:
        out = []
        for i in range(0, len(texts), batch_size):
            enc = self.tokenizer.encode_batch(texts[i:i + batch_size])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.input_names:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = self.session.run(None, feed)[0]
            pooled = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True))
        return np.vstack(out).astype(np.float32)


def load_or_embed(embedder: Embedder, texts: list[str], key: str, cache_dir: Path) -> np.ndarray:
    """Embeddings of `texts`, cached as var/train_emb.npy + a key file."""
    npy, meta = cache_dir / "train_emb.npy", cache_dir / "train_emb.json"
    full_key = f"{key}-{embedder.repo}-n{len(texts)}"
    if npy.exists() and meta.exists() and json.loads(meta.read_text()).get("key") == full_key:
        return np.load(npy)
    vectors = embedder.embed(texts)
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = cache_dir / "train_emb.tmp.npy"
    np.save(tmp, vectors)
    os.replace(tmp, npy)
    meta.write_text(json.dumps({"key": full_key}))
    return vectors
