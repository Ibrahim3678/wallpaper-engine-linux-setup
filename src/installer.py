#!/usr/bin/env python3
"""User-local installer for WE Manager and optional end4 integration."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
KIT = HOME / ".local/lib/end4-wallpaper-kit"
ENGINE = DATA / "linux-wallpaperengine-kde"
APP = DATA / "we-manager-scene"
DEFAULT_SHELL = CONFIG / "quickshell-end4/end4-pC"
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def steam_folders():
    roots = [DATA / "Steam", HOME / ".steam/steam", HOME / ".local/share/Steam",
             HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]
    for root in list(roots):
        try:
            text = (root / "steamapps/libraryfolders.vdf").read_text(errors="replace")
            roots.extend(Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s*"([^"]+)"', text))
        except OSError:
            pass
    found = {}
    for root in roots:
        p = root / "steamapps/workshop/content/431960"
        if p.is_dir():
            found[str(p.resolve())] = p
    def count(p):
        try:
            return sum(x.is_dir() and x.name.isdigit() for x in p.iterdir())
        except OSError:
            return 0
    return sorted(found.values(), key=count, reverse=True)


def backup(path, log):
    if path.exists() or path.is_symlink():
        dest = path.with_name(path.name + ".backup-" + STAMP)
        path.rename(dest)
        log("Previous copy kept at " + str(dest))
        return dest
    return None


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(content)
        name = f.name
    os.replace(name, path)


def patch_plan(shell):
    patches = json.loads((ROOT / "qml-patches.json").read_text())
    plan = {}
    for relative, hunks in patches.items():
        p = shell / relative
        if not p.is_file():
            raise ValueError("This end4 version is missing " + relative)
        original = p.read_text()
        result = original
        for before, after in hunks:
            if after in result:
                continue
            if result.count(before) != 1:
                raise ValueError("This end4 version differs at " + relative +
                                 ". Choose installation without end4, or use a compatible end4 version.")
            result = result.replace(before, after, 1)
        if result != original:
            plan[p] = result
    return plan


def prerequisites(integrate):
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise ValueError("This package requires x86_64 Linux.")
    try:
        libc = os.confstr("CS_GNU_LIBC_VERSION").split()[-1]
        if tuple(map(int, libc.split(".")[:2])) < (2, 35):
            raise ValueError("The renderer requires glibc 2.35 or newer.")
    except (OSError, TypeError, AttributeError):
        raise ValueError("A glibc-based Linux system is required.")
    for command in (["magick", "systemctl"] if integrate else []):
        if not shutil.which(command):
            raise ValueError("Install " + command + " first, or turn off end4 integration.")


def install(workshop, shell, integrate, log, activate=True, mute=True, tray=True, startup=True):
    prerequisites(integrate)
    if workshop and not Path(workshop).expanduser().is_dir():
        raise ValueError("The selected Workshop folder does not exist.")
    shell = Path(shell).expanduser().resolve()
    plan = patch_plan(shell) if integrate else {}
    # Check before changing files. Existing applications should be closed.
    for proc in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            cmd = proc.read_bytes().replace(b"\0", b" ").decode(errors="replace")
            if (str(ENGINE / "linux-wallpaperengine.bin") in cmd
                    or str(APP / "WE-Manager-0.9.13.AppImage") in cmd
                    or str(APP / "app/we-manager") in cmd):
                raise ValueError("Close the installed WE Manager and wallpaper renderer, then retry.")
        except (OSError, PermissionError):
            pass
    if integrate and activate:
        subprocess.run(["systemctl", "--user", "stop", "end4-live-wallpaper-theme.service"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log("Preparing the wallpaper renderer…")
    ENGINE.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".we-renderer-", dir=ENGINE.parent))
    try:
        shutil.copytree(ROOT / "engine", stage, dirs_exist_ok=True, symlinks=True)
        check = subprocess.run([str(stage / "linux-wallpaperengine"), "--check-libraries"],
                               capture_output=True, text=True, timeout=30)
        if check.returncode or "not found" in (check.stdout + check.stderr).lower():
            raise ValueError("Renderer libraries are missing on this system. See the guide.\n" +
                             "\n".join(x for x in (check.stdout + check.stderr).splitlines() if "not found" in x)[:1200])
        old = backup(ENGINE, log)
        try:
            stage.rename(ENGINE)
        except OSError:
            if old and not ENGINE.exists():
                old.rename(ENGINE)
            raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    log("Installing WE Manager…")
    APP.mkdir(parents=True, exist_ok=True)
    image = APP / "WE-Manager-0.9.13.AppImage"
    backup(image, log)
    shutil.copy2(ROOT / image.name, image)
    image.chmod(0o755)
    # The original AppImage is retained. Patch a separately extracted copy.
    log("Preparing native wallpaper controls…")
    app_dir = APP / "app"
    with tempfile.TemporaryDirectory(prefix=".we-manager-", dir=APP) as tmp:
        subprocess.run([str(image), "--appimage-extract"], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180)
        extracted = Path(tmp) / "squashfs-root"
        subprocess.run([sys.executable, str(ROOT / "patch_manager.py"),
                        str(extracted / "resources/app.asar")], check=True)
        old_app = backup(app_dir, log)
        try:
            extracted.rename(app_dir)
        except OSError:
            if old_app and not app_dir.exists():
                old_app.rename(app_dir)
            raise
    launcher = APP / "launch-we-manager-scene.sh"
    write(launcher, '#!/bin/sh\nroot=$(dirname "$0")\nexport APPDIR="$root/app" APPIMAGE="$root/app/AppRun"\nexec "$root/app/AppRun" "$@"\n')
    launcher.chmod(0o755)
    desktop = DATA / "applications/we-manager-scene-kit.desktop"
    quoted = str(launcher).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    write(desktop, '[Desktop Entry]\nType=Application\nName=WE Manager (Scene support)\n'
          'Comment=Wallpaper Engine for Linux\nExec="' + quoted +
          '" %U\nIcon=preferences-desktop-wallpaper\nCategories=Utility;Graphics;\nTerminal=false\n')
    cfg = CONFIG / "we-manager/config.json"
    settings = json.loads(cfg.read_text()) if cfg.exists() else {}
    if workshop:
        settings["workshopPath"] = str(Path(workshop).expanduser().resolve())
        log("Steam Workshop folder selected.")
    else:
        log("No Workshop folder selected. Set it in WE Manager after installing.")
    if mute:
        settings["defaultWallpaperVolume"] = 0
        settings["ambientVolume"] = 0
        settings["engineFlags"] = {**(settings.get("engineFlags") or {}), "silent": True}
    if tray:
        settings["trayEnabled"] = True
    if startup:
        settings["autostartEnabled"] = True
        settings["autostartMinimized"] = bool(tray or settings.get("trayEnabled"))
    if cfg.exists():
        shutil.copy2(cfg, cfg.with_name(cfg.name + ".backup-" + STAMP))
    write(cfg, json.dumps(settings, indent=2) + "\n")
    if mute:
        # Existing video overrides take precedence over the global defaults.
        library = cfg.parent / "library.json"
        if library.exists():
            data = json.loads(library.read_text())
            changed = False
            for entry in data.get("wallpapers", {}).values():
                if entry.get("type") != "video":
                    continue
                flags = {**(entry.get("engineFlags") or {}), "silent": True}
                if entry.get("volumeOverride") != 0 or entry.get("engineFlags") != flags:
                    entry["volumeOverride"] = 0
                    entry["engineFlags"] = flags
                    changed = True
            if changed:
                shutil.copy2(library, library.with_name(library.name + ".backup-" + STAMP))
                write(library, json.dumps(data, indent=2) + "\n")
        log("Wallpaper audio muted by default, including saved video overrides.")
    if tray:
        log("System tray enabled. Closing the window will hide it when a tray host is available.")
    if startup:
        # Use the same entry as WE Manager's own System settings.
        autostart = HOME / ".config/autostart/we-manager.desktop"
        if autostart.exists():
            shutil.copy2(autostart, autostart.with_name(autostart.name + ".backup-" + STAMP))
        minimized = " --minimized" if settings["autostartMinimized"] else ""
        write(autostart, '[Desktop Entry]\nType=Application\nName=WE Manager\nExec="' +
              quoted + '"' + minimized +
              '\nTerminal=false\nX-GNOME-Autostart-enabled=true\n')
        log("Start on login enabled. Your desktop must run XDG autostart entries.")
    if integrate:
        log("Installing end4 live color and glass integration…")
        for p, content in plan.items():
            shutil.copy2(p, p.with_name(p.name + ".backup-" + STAMP))
            write(p, content)
        singleton = shell / "services/LiveWallpaperBackdrop.qml"
        if singleton.exists() and singleton.read_text() != (ROOT / singleton.name).read_text():
            shutil.copy2(singleton, singleton.with_name(singleton.name + ".backup-" + STAMP))
        write(singleton, (ROOT / singleton.name).read_text())
        if KIT.exists():
            backup(KIT, log)
        KIT.mkdir(parents=True, exist_ok=True)
        for name in ("watch.py", "generate_colors.py", "END4-LICENSE"):
            shutil.copy2(ROOT / name, KIT / name)
        shutil.copytree(ROOT / "vendor", KIT / "vendor")
        write(KIT / "settings.json", json.dumps({"shell": str(shell)}))
        unit = CONFIG / "systemd/user/end4-live-wallpaper-theme.service"
        if unit.exists():
            shutil.copy2(unit, unit.with_name(unit.name + ".backup-" + STAMP))
        source = (ROOT / unit.name).read_text().replace(
            "%h/.local/lib/end4-wallpaper-kit/watch.py",
            '"' + str(KIT / "watch.py").replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"')
        write(unit, source)
        if activate:
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
            subprocess.run(["systemctl", "--user", "enable", "--now", unit.name], check=True)
            # Touching the root asks a running Quickshell to reload its configuration.
            os.utime(shell / "shell.qml", None)
        log("end4 integration installed.")
    guide = DATA / "we-manager-scene/GUIDE.html"
    shutil.copy2(ROOT / "GUIDE.html", guide)
    log("Finished. Open WE Manager from your application menu.")
    log("Guide: " + str(guide))


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import queue
    import threading
    import webbrowser
    root = tk.Tk()
    root.title("Wallpaper Engine · Linux Setup")
    root.geometry("740x570")
    root.minsize(640, 500)
    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True, padx=14, pady=14)
    setup, guide, progress = (ttk.Frame(tabs, padding=18) for _ in range(3))
    for page, title in ((setup, "Setup"), (guide, "Setup guide"), (progress, "Installation log")):
        tabs.add(page, text=title)
    ttk.Label(setup, text="Wallpaper Engine for Linux", font=("TkDefaultFont", 19, "bold")).pack(anchor="w")
    ttk.Label(setup, text="Install WE Manager, Scene playback and optional end4 live glass.",
              wraplength=650).pack(anchor="w", pady=(5, 18))
    ttk.Label(setup, text="Steam Workshop folder").pack(anchor="w")
    found = steam_folders()
    workshop = tk.StringVar(value=str(found[0]) if found else "")
    row = ttk.Frame(setup)
    row.pack(fill="x", pady=5)
    ttk.Entry(row, textvariable=workshop).pack(side="left", fill="x", expand=True)
    def browse(var):
        p = filedialog.askdirectory(initialdir=var.get() if Path(var.get()).is_dir() else str(HOME))
        if p:
            var.set(p)
    ttk.Button(row, text="Browse", command=lambda: browse(workshop)).pack(side="left", padx=(8, 0))
    if len(found) > 1:
        choices = ttk.Combobox(setup, values=[str(p) for p in found], state="readonly")
        choices.pack(fill="x", pady=4)
        choices.bind("<<ComboboxSelected>>", lambda _: workshop.set(choices.get()))
    enabled = tk.BooleanVar(value=DEFAULT_SHELL.is_dir())
    ttk.Checkbutton(setup, text="Enable end4-pC live colors and glass", variable=enabled).pack(anchor="w", pady=(16, 5))
    shell = tk.StringVar(value=str(DEFAULT_SHELL))
    row2 = ttk.Frame(setup)
    row2.pack(fill="x", pady=5)
    ttk.Entry(row2, textvariable=shell).pack(side="left", fill="x", expand=True)
    ttk.Button(row2, text="Browse", command=lambda: browse(shell)).pack(side="left", padx=(8, 0))
    mute = tk.BooleanVar(value=True)
    tray = tk.BooleanVar(value=True)
    startup = tk.BooleanVar(value=True)
    ttk.Checkbutton(setup, text="Mute wallpaper audio by default", variable=mute).pack(anchor="w", pady=(8, 0))
    ttk.Checkbutton(setup, text="Keep WE Manager in the system tray when closed", variable=tray).pack(anchor="w")
    ttk.Checkbutton(setup, text="Start WE Manager when I log in", variable=startup).pack(anchor="w")
    ttk.Label(setup, text="Close WE Manager and its wallpaper renderer before installing. Existing files are backed up.",
              wraplength=630).pack(anchor="w", pady=12)
    guide_text = tk.Text(guide, wrap="word", height=18, padx=10, pady=10)
    guide_text.pack(fill="both", expand=True)
    guide_text.insert("1.0", (ROOT / "GUIDE.txt").read_text())
    guide_text.configure(state="disabled")
    logbox = tk.Text(progress, wrap="word", state="disabled")
    logbox.pack(fill="both", expand=True)
    messages = queue.Queue()
    def poll():
        try:
            while True:
                kind, msg = messages.get_nowait()
                logbox.configure(state="normal")
                logbox.insert("end", msg + "\n")
                logbox.see("end")
                logbox.configure(state="disabled")
                if kind in ("done", "error"):
                    button.configure(state="normal")
                    if kind == "error":
                        messagebox.showerror("Setup stopped", msg)
        except queue.Empty:
            pass
        root.after(150, poll)
    def start():
        w, sh, en = workshop.get().strip(), shell.get().strip(), enabled.get()
        mu, tr, st = mute.get(), tray.get(), startup.get()
        if not w and not messagebox.askyesno("Workshop folder", "Continue without a Workshop folder? You can set it later."):
            return
        button.configure(state="disabled")
        tabs.select(progress)
        def run():
            try:
                install(w, sh, en, lambda msg: messages.put(("log", msg)), mute=mu, tray=tr, startup=st)
                messages.put(("done", "Installation complete."))
            except Exception as exc:
                messages.put(("error", "Setup stopped: " + str(exc)))
        threading.Thread(target=run, daemon=False).start()
    button = ttk.Button(root, text="Install", command=start)
    button.pack(pady=(0, 14))
    poll()
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", action="store_true")
    parser.add_argument("--workshop", default=None)
    parser.add_argument("--shell", default=str(DEFAULT_SHELL))
    parser.add_argument("--no-end4", action="store_true")
    parser.add_argument("--allow-audio", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    parser.add_argument("--no-startup", action="store_true")
    args = parser.parse_args()
    if args.cli:
        folders = steam_folders()
        workshop = args.workshop if args.workshop is not None else (str(folders[0]) if folders else "")
        install(workshop, args.shell, not args.no_end4 and Path(args.shell).is_dir(), print,
                mute=not args.allow_audio, tray=not args.no_tray, startup=not args.no_startup)
    else:
        try:
            gui()
        except ImportError:
            raise SystemExit("Python Tk support is missing. Install your distribution's python-tk package or use --cli.")
