import argparse
import json
from pathlib import Path

from src.exporter import export
from src.pipeline import ROOT, SAMPLE, replay

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Replay Kelvin inbox locally. No delivery."
    )
    parser.add_argument("--input", type=Path, default=SAMPLE)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    try:
        print(json.dumps(export(replay(args.input), args.output), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(
            f"Check input schema, encoding and file access ({type(exc).__name__})"
        )
