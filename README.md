# Wallpaper Engine Linux Setup

A user-local graphical installer for WE Manager, its Scene renderer, and optional end4-pC live colors and glass. It detects local Steam Workshop libraries, enables muted playback, system tray behavior, and login startup by default, and includes a setup guide.

## Install

Download this repository, extract it, and run from its directory

```bash
chmod +x setup.sh
./setup.sh
```

The setup program downloads the pinned upstream releases and checks their SHA-256 hashes. It requires x86_64 Linux with glibc 2.35+, Python 3 with Tk, and tar. Optional end4 integration also requires ImageMagick 7 and a systemd user session. Your desktop needs a system tray host to keep the manager visible in the tray. Do not run as root.

Use `./setup.sh --cli` for terminal setup. See [the guide](src/GUIDE.html) for Steam library selection, playback, settings and troubleshooting. Existing settings and replaced files are backed up.

## Wallpaper categories and controls

The library includes a Genre filter using [Wallpaper Engine's Steam Workshop tags](https://steamcommunity.com/app/431960/workshop/?l=english).
Selecting a wallpaper opens its preview sidebar with the wallpaper's own
properties near the top. Supported controls include switches, sliders,
choices, colors, text inputs, file paths, and shortcuts. Changes are saved
per wallpaper and passed to the renderer. Linux playback options remain
available further down the sidebar.

The installer retains the original AppImage and patches a separately
extracted copy of the pinned WE Manager release. Controls depend on the
wallpaper exposing a property and the Linux renderer supporting it.
Some Windows-only features and scripts may still differ.

## Distribution compatibility

Arch Linux is the only environment tested end to end so far. The other
entries meet the **glibc version requirement** based on their package
repositories. They still need a real installation and playback test.

| Distribution | Evidence | Status |
| --- | --- | --- |
| Arch Linux x86_64 | [Arch glibc package](https://archlinux.org/packages/core/x86_64/glibc/) | Tested |
| Ubuntu 22.04 LTS x86_64 | [glibc 2.35](https://packages.ubuntu.com/jammy/libc6) | Expected |
| Ubuntu 24.04 LTS x86_64 | [glibc 2.39](https://packages.ubuntu.com/en/noble/amd64/libc-bin) | Expected |
| Debian 12 x86_64 | [glibc 2.36](https://packages.debian.org/bookworm/libc6) | Expected |
| Fedora 42 x86_64 | [glibc 2.41](https://packages.fedoraproject.org/pkgs/glibc/sysroot-x86_64-fc42-glibc/) | Expected |
| Alpine / musl or ARM | This release targets x86_64 glibc | Unsupported |

A matching glibc version alone does not establish full compatibility.
The renderer also needs its runtime libraries and a supported desktop
surface. end4 integration requires a compatible end4-pC version,
ImageMagick 7, and a systemd user session. The desktop must provide a
system tray and run XDG autostart entries. Some standalone compositors
need a startup command. See the [setup guide](src/GUIDE.html).

## Start on login

The installer enables WE Manager's login startup and starts it minimized
when tray support is enabled. You can change this in Settings → System.
If your compositor does not process XDG autostart, follow the guide's
compositor instructions. The manager restores saved wallpaper state when
available.

## Attribution and licenses

This project supplies installer glue and end4 integration patches. The upstream applications remain the work of their respective authors.

- [WE Manager](https://github.com/WallpaperEngineLover/we_manager) is MIT licensed. [License](https://github.com/WallpaperEngineLover/we_manager/blob/v0.9.13/LICENSE).
- [linux-wallpaperengine-kde](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde) is GPL-3.0 licensed. [Corresponding upstream source](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde/tree/v0.9.13) and [license](https://github.com/WallpaperEngineLover/linux-wallpaperengine-kde/blob/v0.9.13/LICENSE).
- [end4-pC](https://github.com/pctrade/end4-pC) is GPL-3.0 licensed. Its color generator and the QML patch context are included under the same license.
- [materialyoucolor](https://github.com/T-Dynamos/materialyoucolor-python) is MIT licensed. Its license is in [src/vendor/MATERIAL-LICENSE](src/vendor/MATERIAL-LICENSE).

The installer code and integration are provided under GPL-3.0-only. The downloaded applications retain their upstream licenses and bundled notices. This repository does not include Steam accounts, Workshop wallpapers, proprietary Wallpaper Engine assets, or upstream application binaries. Wallpaper Engine and Steam are trademarks of their respective owners. This project is unofficial and is not endorsed by Valve or Wallpaper Engine's developers.
