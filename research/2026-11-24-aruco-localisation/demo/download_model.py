"""Install the shared, hash-verified model for the standalone station or Alice."""
import argparse
import json
from pathlib import Path
from app_paths import DEMO
from desk.tabletop.weights import fetch_weights


def ensure_model(root=DEMO):
    folder = Path(root) / "models"
    manifest = folder / "model-source.json"
    return fetch_weights(folder, json.loads(manifest.read_text()) if manifest.exists() else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", type=Path, default=DEMO / "models")
    print(f"Model verified: {fetch_weights(parser.parse_args().models_dir)}")
