#!/usr/bin/env python3
"""Fetch pinned upstream releases, then run the local setup window."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
BASE = "https://github.com/WallpaperEngineLover"
ASSETS = [
    ("WE-Manager-0.9.13.AppImage",
     BASE + "/we_manager/releases/download/v0.9.13/WE-Manager-0.9.13.AppImage",
     "e4ef3c1652dfdcfd16e0b31b40ed2efea52df646ada8d25afe431886b535b56a"),
    ("renderer.tar.gz",
     BASE + "/linux-wallpaperengine-kde/releases/download/v0.9.13/linux-wallpaperengine-generic-portable-x86_64.tar.gz",
     "d83156190fcc5e805e59d4c7266f16c83c1424b5486799ec9df2bbe10975bab6"),
]


def main():
    with tempfile.TemporaryDirectory(prefix="wallpaper-setup-") as directory:
        stage = Path(directory)
        shutil.copytree(ROOT / "src", stage, dirs_exist_ok=True)
        for name, url, expected in ASSETS:
            print("Downloading " + name + " from the upstream release…", flush=True)
            digest = hashlib.sha256()
            with urllib.request.urlopen(url, timeout=120) as response, (stage / name).open("wb") as out:
                while chunk := response.read(1024 * 1024):
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest() != expected:
                raise ValueError("Checksum mismatch for " + name)
        engine = stage / "engine"
        engine.mkdir()
        subprocess.run(["tar", "-xzf", str(stage / "renderer.tar.gz"), "-C", str(engine),
                        "--strip-components=1"], check=True)
        launcher = engine / "linux-wallpaperengine"
        content = launcher.read_text()
        anchor = 'exec "$program" "$@"'
        if content.count(anchor) != 1:
            raise ValueError("Unexpected upstream renderer launcher")
        launcher.write_text(content.replace(anchor, (stage / "renderer-hook.sh").read_text() + anchor))
        subprocess.run([sys.executable, str(stage / "installer.py"), *sys.argv[1:]], check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit("Setup failed: " + str(exc))
