"""Smoke-test the installed CAD kernel and record, but do not pin, versions."""

import importlib.metadata
import json
import os
import platform
from pathlib import Path

from build123d import Box, export_step, import_step

ROOT = Path(__file__).resolve().parents[3]
BUILD = Path(os.environ.get("CAD_DATA_DIR", ROOT / ".data" / "cad"))


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    box = Box(10, 20, 30)
    assert box.is_valid and abs(box.volume - 6000) < 1e-6
    export_step(box, BUILD / "environment-smoke.step")
    reread = import_step(BUILD / "environment-smoke.step")
    assert reread.is_valid and abs(reread.volume - 6000) < 1e-6
    versions = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("build123d", "cadquery-ocp-novtk", "trimesh", "matplotlib")
        },
        "policy": "latest compatible stable releases; this report is not an install lock",
        "smoke": "valid 6000 mm3 solid; STEP export/import preserved volume",
    }
    (BUILD / "environment.json").write_text(json.dumps(versions, indent=2) + "\n")
    print(json.dumps(versions, indent=2))


if __name__ == "__main__":
    main()
