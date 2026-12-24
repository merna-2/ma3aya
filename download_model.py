"""Download the embedding model (BAAI/bge-m3) ONCE into models/bge-m3 inside the project.

After this, core/rag.py loads the model from that folder with the Hugging Face Hub switched
off, so the app needs no internet connection to start and a Hub or network problem can no
longer break retrieval.

Run once from the project root (about 2.3 GB, needs internet only this one time):
    python download_model.py

Run it again to check the folder (it re-downloads only missing or broken files):
    python download_model.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "models" / "bge-m3"
REPO = "BAAI/bge-m3"

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass


def download():
    from huggingface_hub import snapshot_download

    print(f"Downloading {REPO} into {TARGET} (about 2.3 GB, only once)...", flush=True)
    snapshot_download(
        repo_id=REPO,
        local_dir=str(TARGET),
        # Only what sentence-transformers needs: skip the ONNX export (another ~2 GB),
        # the README images and the extra ColBERT / sparse heads the app does not use.
        ignore_patterns=["onnx/*", "imgs/*", "*.onnx", "*.onnx_data",
                         "colbert_linear.pt", "sparse_linear.pt"],
    )


def self_test():
    """Load the local copy fully offline, exactly as the app will, and embed two texts."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sys.path.insert(0, str(ROOT))
    from core.rag import LOCAL_MODEL_DIR, SentenceTransformerEmbedder

    if LOCAL_MODEL_DIR.resolve() != TARGET.resolve():
        raise SystemExit(f"core/rag.py expects the model in {LOCAL_MODEL_DIR}, not {TARGET}")
    emb = SentenceTransformerEmbedder()
    if Path(emb.model_name).resolve() != TARGET.resolve():
        raise SystemExit("core/rag.py did not pick the local folder "
                         f"(it uses {emb.model_name!r}); is MA3AYA_EMBED_MODEL set?")
    vecs = emb.embed_queries(["How do I write a CV?", "أكتب الـ CV إزاي؟"])
    if len(vecs) != 2 or len(vecs[0]) != 1024:
        raise SystemExit(f"unexpected vectors: {len(vecs)} x {len(vecs[0]) if vecs else 0}")
    print(f"Self-test OK: offline load from {TARGET}, vector size {len(vecs[0])}, "
          f"floor {emb.default_min_score} (bge-m3 settings).")


if __name__ == "__main__":
    try:
        download()
    except Exception as e:  # noqa: BLE001 - show the reason and how to retry
        sys.exit(f"Download failed: {type(e).__name__}: {e}\n"
                 "Check the internet connection and run the script again; "
                 "it continues from the files already downloaded.")
    self_test()
    print("Done. The app now runs without internet access to Hugging Face.")
