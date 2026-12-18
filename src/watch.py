#!/usr/bin/env python3
"""Apply end4's palette from WE Manager's rendered wallpaper frames."""
import json
import sys
from collections import Counter
import os
import re
import signal
import shutil
import struct
import tempfile
from pathlib import Path
import subprocess
import time

home = Path.home()
cache = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache")) / "end4-live-wallpaper"
runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
kit = Path(__file__).resolve().parent
sys.path.insert(0, str(kit / "vendor"))
settings_file = kit / "settings.json"
shell = Path(json.loads(settings_file.read_text())["shell"])
colors = shell / "scripts/colors"
state = Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "quickshell/user/generated"
config = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "illogical-impulse/config.json"
cache.mkdir(parents=True, exist_ok=True)


def set_external_active():
    active = False
    try:
        entries = json.loads((runtime / "lwe-instances.json").read_text())
        for entry in entries:
            pid = int(entry["pid"])
            executable = Path(f"/proc/{pid}/exe").resolve(strict=True)
            if executable.name == "linux-wallpaperengine.bin":
                active = True
                break
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if not active:
        manifest = cache / "backdrop-path"
        try:
            if manifest.read_text():
                atomic_write(manifest, "")
        except FileNotFoundError:
            atomic_write(manifest, "")
    flag = cache / "external-active"
    value = "1" if active else "0"
    try:
        if flag.read_text() == value:
            return
    except OSError:
        pass
    flag.write_text(value)


def stop_service(*_):
    (cache / "external-active").write_text("0")
    atomic_write(cache / "backdrop-path", "")
    raise SystemExit


def current_frame():
    try:
        entries = json.loads((runtime / "lwe-instances.json").read_text())
    except (OSError, ValueError):
        return None
    # Prefer a shared desktop wallpaper when multiple outputs are in use.
    for entry in sorted(entries, key=lambda e: e.get("screen") != "*"):
        try:
            pid = int(entry["pid"])
            os.kill(pid, 0)
            wallpaper = entry["wallpaperPath"]
            frame = cache / f"frame-{pid}.bmp"
            try:
                stat = frame.stat()
                if stat.st_size > 100:
                    return (wallpaper, pid, "live"), frame, stat.st_mtime_ns
            except OSError:
                pass
            # Existing engines need one stop/start to enable frame capture.
            # Use the wallpaper's preview until a live frame is available.
            folder = Path(wallpaper)
            project = json.loads((folder / "project.json").read_text())
            preview = folder / project["preview"]
            stat = preview.stat()
            if preview.is_file():
                return (wallpaper, pid, "preview"), preview, stat.st_mtime_ns
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def prepare(frame):
    image = cache / "palette-next.png"
    # ImageMagick rejects incomplete frames, which are retried on the next poll.
    subprocess.run(["magick", str(frame) + "[0]", "-resize", "640x360>", str(image)],
                   check=True, timeout=15, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    signature = subprocess.check_output(
        ["magick", str(image), "-resize", "12x8!", "-depth", "8", "rgb:-"],
        timeout=10, stderr=subprocess.DEVNULL)
    if len(signature) != 12 * 8 * 3:
        raise ValueError("Invalid color sample")
    return image, signature


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as f:
        f.write(content)
        temporary = f.name
    os.replace(temporary, path)


def publish_backdrop(frame, stamp):
    # Keep a full-resolution, immutable image for Qt's glass texture cache.
    target = cache / f"backdrop-{stamp}.bmp"
    temporary = cache / "backdrop-copy.tmp"
    try:
        with frame.open("rb") as source:
            header = source.read(6)
            if len(header) != 6 or header[:2] != b"BM":
                return False
            expected = struct.unpack_from("<I", header, 2)[0]
            if frame.stat().st_size < expected:
                return False
            source.seek(0)
            with temporary.open("wb") as dest:
                shutil.copyfileobj(source, dest)
        if temporary.stat().st_size != expected or frame.stat().st_mtime_ns != stamp:
            temporary.unlink(missing_ok=True)
            return False
        os.replace(temporary, target)
        atomic_write(cache / "backdrop-path", str(target))
        old = sorted(cache.glob("backdrop-*.bmp"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for stale in old[3:]:
            stale.unlink(missing_ok=True)
        return True
    finally:
        temporary.unlink(missing_ok=True)


def sample_rgb(image):
    return subprocess.check_output(
        ["magick", str(image), "-resize", "128x72!", "-depth", "8", "rgb:-"],
        timeout=15, stderr=subprocess.DEVNULL)


def auto_scheme(image):
    raw = sample_rgb(image)
    chroma = sorted(max(raw[i:i+3]) - min(raw[i:i+3]) for i in range(0, len(raw), 3))
    return "scheme-tonal-spot" if chroma[int(len(chroma) * .75)] >= 18 else "scheme-neutral"


def sample_seed(image):
    from materialyoucolor.score.score import Score
    raw = sample_rgb(image)
    colors = Counter()
    for i in range(0, len(raw), 3):
        r, g, b = (v & 0xf8 for v in raw[i:i+3])
        colors[0xff000000 | r << 16 | g << 8 | b] += 1
    return "#{:06x}".format(Score.score(dict(colors))[0] & 0xffffff)


def apply_palette(image):
    # Generate the same Material roles that end4's switchwall uses, without
    # running wallpaper setters or repeatedly reloading unrelated applications.
    try:
        settings = json.loads(config.read_text()).get("appearance", {}).get("palette", {})
    except (OSError, ValueError):
        settings = {}
    if settings.get("namedScheme") or settings.get("accentColor"):
        print("A fixed end4 palette is selected; leaving it unchanged", flush=True)
        return False
    try:
        previous = (state / "material_colors.scss").read_text()
    except OSError:
        previous = ""
    mode = "light" if re.search(r"\$darkmode:\s*False", previous, re.I) else "dark"
    scheme = settings.get("type", "auto")
    if scheme == "auto":
        scheme = auto_scheme(image)
    seed = sample_seed(image)
    (cache / "color-seed.tmp").write_text(seed)
    scss = subprocess.check_output(
        [sys.executable, str(kit / "generate_colors.py"),
         "--color", seed, "--mode", mode, "--scheme", scheme],
        timeout=60, text=True)
    appearance = (shell / "modules/common/Appearance.qml").read_text()
    supported = set(re.findall(r"property\s+color\s+m3([A-Za-z0-9_]+)", appearance))
    roles = {}
    for key, value in re.findall(r"^\$([A-Za-z][A-Za-z0-9_]*):\s*(#[0-9A-Fa-f]{6});", scss, re.M):
        if key in supported:
            roles[key] = value
    if len(roles) < 20:
        raise ValueError("Incomplete Material palette")
    atomic_write(state / "color.txt", (cache / "color-seed.tmp").read_text())
    atomic_write(state / "material_colors.scss", scss)
    atomic_write(state / "colors.json", json.dumps(roles, indent=2))
    return True


def main():
    signal.signal(signal.SIGTERM, stop_service)
    signal.signal(signal.SIGINT, stop_service)
    last_key = last_stamp = last_signature = None
    last_update = 0.0
    backdrop_key = backdrop_signature = None
    backdrop_update = 0.0
    next_cleanup = 0.0
    while True:
        try:
            set_external_active()
            current = current_frame()
            if current:
                key, frame, stamp = current
                if stamp != last_stamp or key != last_key:
                    image, signature = prepare(frame)
                    last_stamp = stamp
                    difference = (sum(abs(a - b) for a, b in zip(signature, last_signature))
                                  / len(signature)) if last_signature else 255
                    now = time.monotonic()
                    if now >= next_cleanup:
                        for orphan in cache.glob("frame-*.bmp"):
                            try:
                                pid = int(orphan.stem.removeprefix("frame-"))
                                os.kill(pid, 0)
                            except ProcessLookupError:
                                orphan.unlink(missing_ok=True)
                            except (ValueError, PermissionError):
                                pass
                        next_cleanup = now + 60
                    if key[2] == "preview" and backdrop_key is not None:
                        atomic_write(cache / "backdrop-path", "")
                        backdrop_key = backdrop_signature = None
                    if key[2] == "live":
                        backdrop_difference = (sum(abs(a - b) for a, b in zip(signature, backdrop_signature))
                                               / len(signature)) if backdrop_signature else 255
                        if key != backdrop_key or (now - backdrop_update >= 30 and backdrop_difference >= 7):
                            if publish_backdrop(frame, stamp):
                                backdrop_key, backdrop_signature, backdrop_update = key, signature, now
                    if key != last_key or (now - last_update >= 90 and difference >= 12):
                        print(f"Updating end4 palette for {key[0]}", flush=True)
                        if apply_palette(image):
                            last_key, last_signature, last_update = key, signature, now
                        else:
                            last_key, last_signature, last_update = key, signature, now

        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"Waiting for wallpaper colors: {exc}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main()
