# Wallpaper Engine Linux Setup

A user-local graphical installer for WE Manager, its Scene renderer, and optional end4-pC live colors and glass. It detects local Steam Workshop libraries, enables muted playback and system tray behavior by default, and includes a setup guide.

## Install

Download this repository, extract it, and run from its directory

```bash
chmod +x setup.sh
./setup.sh
```

The setup program downloads the pinned upstream releases and checks their SHA-256 hashes. It requires x86_64 Linux with glibc 2.35+, Python 3 with Tk, and tar. Optional end4 integration also requires ImageMagick 7 and a systemd user session. Your desktop needs a system tray host to keep the manager visible in the tray. Do not run as root.

Use `./setup.sh --cli` for terminal setup. See [the guide](src/GUIDE.html) for Steam library selection, playback, settings and troubleshooting. Existing settings and replaced files are backed up.

## Attribution and licenses

This project supplies installer glue and end4 integration patches. The upstream applications remain the work of their respective authors.

- [WE Manager](https://github.com/WallpaperEngineLover/we_manager) is MIT licensed. [License](https://github.com/WallpaperEngineLover/we_manager/blob/v0.9.13/LICENSE).
- [linux-wallpaperengine-kde](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde) is GPL-3.0 licensed. [Corresponding upstream source](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde/tree/v0.9.13) and [license](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde/blob/v0.9.13/LICENSE).
- [end4-pC](https://github.com/pctrade/end4-pC) is GPL-3.0 licensed. Its color generator and the QML patch context are included under the same license.
- [materialyoucolor](https://github.com/T-Dynamos/materialyoucolor-python) is MIT licensed. Its license is in [src/vendor/MATERIAL-LICENSE](src/vendor/MATERIAL-LICENSE).

The installer code and integration are provided under GPL-3.0-only. The downloaded applications retain their upstream licenses and bundled notices. This repository does not include Steam accounts, Workshop wallpapers, proprietary Wallpaper Engine assets, or upstream application binaries. Wallpaper Engine and Steam are trademarks of their respective owners. This project is unofficial and is not endorsed by Valve or Wallpaper Engine's developers.
