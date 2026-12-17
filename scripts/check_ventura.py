"""Audit a locally built, trusted Freefall.app on Apple silicon (Python 3.11+).

Check the app's minimum OS, every Mach-O arm64 slice, wheel hashes and pins,
and imports from the bundled runtime. No screen, audio or model access.
"""

import json
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

import dmg_brain as dmg

TARGET = (13, 5, 0)
MODULES = {
    "pillow": "PIL.Image",
    "protobuf": "google.protobuf",
    "pyjwt": "jwt",
    "pyobjc-core": "objc",
    "pyobjc-framework-applicationservices": "ApplicationServices",
    "pyobjc-framework-avfoundation": "AVFoundation",
    "pyobjc-framework-cocoa": "AppKit",
    "pyobjc-framework-coreaudio": "CoreAudio",
    "pyobjc-framework-coremedia": "CoreMedia",
    "pyobjc-framework-coretext": "CoreText",
    "pyobjc-framework-quartz": "Quartz",
    "pyobjc-framework-screencapturekit": "ScreenCaptureKit",
    "python-dotenv": "dotenv",
    "rpds-py": "rpds",
}


def version(value):
    parts = tuple(int(part) for part in value.split("."))
    return parts + (0,) * (3 - len(parts))


def audit(app: Path):
    subprocess.run(["codesign", "--verify", "--strict", "--deep", app], check=True)
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if version(info["LSMinimumSystemVersion"]) != TARGET:
        raise SystemExit("Unexpected deployment target")
    libraries, binaries = dmg.macho_files(app)
    files = libraries + binaries
    # One arm64 load command per file. Reject missing slices or platform mismatches.
    result = subprocess.run(["otool", "-arch", "arm64", "-l", *files], capture_output=True, text=True, check=True)
    versions = re.findall(
        r"cmd LC_BUILD_VERSION\s+cmdsize \d+\s+platform (?:1|macos|MACOS)\s+minos ([\d.]+)", result.stdout
    )
    if len(versions) != len(files) or any(version(v) > TARGET for v in versions):
        raise SystemExit(f"Check arm64 deployment targets: {len(versions)} of {len(files)} found, {set(versions)}")
    print(f"Verified signature and {len(files)} arm64 Mach-O targets, highest macOS {max(versions, key=version)}")
    brain = app / dmg.BRAIN_DIR
    manifest = json.loads((brain / "manifest.json").read_text())
    pins = dmg.pinned(dmg.ROOT / "pyproject.toml")
    lock = dmg.parse_lock(dmg.LOCK.read_text())
    dmg.check_lock(lock, pins | dmg.pinned(dmg.ROOT / "pyproject.toml", build=True))
    rows = manifest["dependencies"]
    if manifest["runtime"]["sha256"] != dmg.RUNTIME["sha256"] or len(rows) != len(pins):
        raise SystemExit("Unexpected runtime or dependency count")
    if {row["name"]: row["version"] for row in rows} != pins:
        raise SystemExit("Dependencies differ from pyproject.toml")
    for row in rows:
        if row["sha256"] not in lock[row["name"]][1]:
            raise SystemExit(f"Unknown wheel hash: {row['name']}")
    imports = [(name, ver, MODULES.get(name, name.replace("-", "_"))) for name, ver in sorted(pins.items())]
    probe = """
import sys, json, importlib, importlib.metadata as metadata
from pathlib import Path
for name, ver, module in json.loads(sys.argv[1]):
    loaded = importlib.import_module(module)
    if metadata.version(name) != ver or not Path(loaded.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
        raise SystemExit("Wrong version or external module: " + name)
    print(name, ver, module, "OK")
import freefall.cli, freefall.server, freefall.capture.ventura
from freefall.capture.backends import make_backend
print("Capture backends:", make_backend().name, make_backend("auto", ["com.example.private"]).name)
"""
    subprocess.run(
        [brain / dmg.PY_REL, "-I", "-B", "-c", probe, json.dumps(imports)],
        env={"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/")},
        cwd="/",
        check=True,
    )
    print(f"PASS: {len(rows)} pinned dependencies and bundled brain")


if __name__ == "__main__":
    audit(Path(sys.argv[1]).resolve())
