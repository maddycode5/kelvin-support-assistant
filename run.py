"""Bootstrap an isolated dashboard environment."""

import os
import subprocess
import venv
from pathlib import Path
from sys import version_info

if __name__ == "__main__":
    if version_info < (3, 11):
        raise SystemExit("Python 3.11+ required")
    root = Path(__file__).resolve().parent
    env = root / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        venv.create(env, with_pip=True)
    requirements = root / "requirements.txt"
    marker = env / "kelvin-requirements.txt"
    if not marker.exists() or marker.read_bytes() != requirements.read_bytes():
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", str(requirements)], check=True
        )
        marker.write_bytes(requirements.read_bytes())
    subprocess.run(
        [
            str(python),
            "-m",
            "streamlit",
            "run",
            "app.py",
            "--server.address",
            "127.0.0.1",
        ],
        cwd=root,
        check=True,
    )
