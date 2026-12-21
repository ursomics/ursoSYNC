<p align="center">
  <img src="docs/branding/ursoSYNC-mark-1024.png" alt="ursoSYNC™ U-bear mark" width="150">
</p>

<h1 align="center">urso<span>SYNC</span>™</h1>

<p align="center"><b>Back up and sync folders between computers and drives.</b><br>
macOS (Apple Silicon and Intel) · Windows · Linux · desktop window and web page</p>

# ursoSYNC™

![ursoSYNC window](docs/ursosync-window-preview.png)

**Back up and sync folders between computers and drives.** Works on **macOS, Linux and Windows**: copy a folder
to **another computer** over your network and/or to an **external drive**, from a
step-by-step **desktop window** (PySide6/Qt) or the same app as a **web page** in your browser: five numbered steps
(Folders & targets, Options, Schedule, Back up), each with a short "About this step" card and help under every option.
Light, Auto and Dark themes and three text sizes. No Terminal commands needed.

ursoSYNC is a friendly front end for `rsync` (built into macOS, available on Linux). Where rsync isn't
available, which includes Windows, it uses its own built-in copy engine instead. It keeps the same folder structure at
the destination, only copies what changed, and can run on a schedule. 

> AirDrop can't do this: it always saves to Downloads and can't be automated or scheduled. rsync over SSH can.

## Features

- **Guided steps** in the same layout as the other urso tools (ursoUMAP, ursoDATA): a numbered sidebar that turns
  green when a step is done, a "Back up now" button always at hand, Light / Auto / Dark theme, three text sizes,
  and a draggable sidebar. Everything is remembered between launches.
- **Tools**: **Terminal** (run shell commands such as `whoami`, `ls`, `ssh user@host true`, with Up/Down history),
  **Problems** (what is wrong with the current settings), **Ask Claude** and a **Guide**. The live, colored **Log**
  is on the Back up step.
- **Command palette** (Cmd/Ctrl+Shift+P) and keyboard shortcuts for everything.
- **One-way backup or two-way sync, per folder and per target**; a folder can go to several computers and drives.
- **Pick from dropdowns or type**: computers found on your network (Bonjour on Mac, Avahi on Linux),
  usernames, external drives. Type a Mac's name as System Settings shows it (`Jay's MacBook Pro 14`) and it
  becomes `Jays-MacBook-Pro-14.local`; IP addresses and other host names work too.
- **Guided secure login**: creates a dedicated SSH key and installs it on the other computer with one password
  entry. The password is never stored or written to disk.
- **Preview (dry run)**, live log, and an optional schedule (hourly, every 6 hours, daily, at login) using
  launchd (Mac), cron (Linux) or Task Scheduler (Windows).
- **Ask Claude** (a tool in the sidebar): type a change such as "make the sidebar wider" or "use a dark red theme" and
  [Claude Code](https://claude.com/claude-code) edits ursoSYNC itself. A restore point is saved first, only
  file tools are allowed (no shell commands), the result is checked, and **Undo last change** / **Restart app**
  buttons finish the job. Uses the Claude Code you already have installed and signed in.
- **Your own logo and banner** (Options step). PNG or GIF work out of the box; install Pillow (`pip install pillow`) for JPG/WebP.
- **Several folders at once**, each with its own list of targets (other computers, external drives) and a rule
  per target: **Backup** (files you delete stay in the backup), **Mirror** (the backup becomes an exact copy) or
  **Two-way** (both sides stay equal). For example, mirror a folder to the external drive and sync it two-way with
  the other computer. Drag folders onto the window or the web page, or press **Add folder…**.
- **Safety checks**: refuses shallow destinations such as `/` or `/Users`, asks before a Mirror folder deletes anything,
  and skips a target whose drive or computer is not available.

## Requirements

| | macOS 12+ | Linux | Windows 10/11 |
|---|---|---|---|
| This computer (runs ursoSYNC) | yes | yes | yes |
| Receiving computer (other side) | yes | yes | **no**, needs a POSIX shell: use a Mac or Linux machine |
| Copy engine | rsync | rsync | built-in engine |
| Network scan | Bonjour (`dns-sd`) | Avahi (`avahi-browse`, optional) | type the name or IP |
| Schedule | launchd | cron | Task Scheduler |
| External drives | `/Volumes` | `/media`, `/run/media`, `/mnt` | other drive letters |

- Needs `ssh` on this computer (built into macOS and Linux; on Windows enable *OpenSSH Client* in Optional Features, already on by default in recent Windows 10/11).
- **The other computer** needs its SSH server on: Mac → System Settings → General → Sharing → **Remote Login**;
  Linux → `sudo apt install openssh-server` (or your distribution's equivalent) and make sure it is running.
  The built-in engine also needs `tar` there, which every Mac and Linux has.
- Only for running from source: Python 3.10 or newer and `pip install PySide6` (done for you by `pip install .`). The downloads below need no Python.

## Install and run

### Downloads (no Python needed)

Get the file for your system from the **Releases** page:

| System | File |
|---|---|
| macOS, Apple Silicon (M1 and newer) | `ursoSYNC-<version>-macOS-AppleSilicon.dmg` |
| macOS, Intel | `ursoSYNC-<version>-macOS-Intel.dmg` |
| Windows 10/11 | `ursoSYNC-<version>-windows-setup.exe` (or the portable `…-windows-portable.zip`) |
| Linux (Debian, Ubuntu, Mint) | `ursoSYNC-<version>-linux-amd64.deb` |
| Linux (any distribution) | `ursoSYNC-<version>-linux-x86_64.AppImage`: right-click → Properties → allow executing (or run `chmod +x` on it), then double-click |
| Linux (any distribution, alternative) | `ursoSYNC-<version>-linux-x86_64.tar.gz`, then run `./ursoSYNC/install.sh` |

They are built automatically by GitHub (see [docs/RELEASING.md](docs/RELEASING.md)). The Mac installers are signed with an Apple Developer ID and notarized by Apple, so they open normally.
The Windows installer is not code-signed yet: click *More info → Run anyway* if SmartScreen appears.
See [docs/MANUAL.md](docs/MANUAL.md) for the full guide.

### From source

```bash
git clone https://github.com/ursomics/ursosync.git
cd ursosync
pip install .
ursosync            # the desktop window
ursosync --web      # the web page (opens your browser)
```

On Windows use `py -m ursosync`. `pip install .` also installs PySide6 (and paramiko on Windows).

### Web page

`ursosync --web` starts a small local server and opens `http://127.0.0.1:8765/?token=…` in your browser. The
private link is created fresh each time, so only you can use the page. To use it on another computer (for example
a server), start it there and tunnel the port: `ssh -L 8765:127.0.0.1:8765 you@server`, then open the link on your
own computer. Do not expose it to the open internet. Options: `--port`, `--host`, `--no-browser`.

## Quick start

1. On the **receiving computer** (Mac or Linux): turn on its SSH server (see Requirements).
2. Open ursoSYNC. In step **1 Folders & targets**, drag the folders to back up onto the window (or press
   **Add folder…**).
3. Under a folder press **+ Other computer**, click **Scan** (or type its name or IP address), enter its **user**
   (the short account name, e.g. the folder name under `/Users/` on a Mac) and the folder there (**to**), e.g.
   `/Users/name/Projects` or `/home/name/Projects`.
4. Click **Set up secure login…** and enter that computer's account password once.
5. For an external drive press **+ External drive**, choose it and name the folder on it.
6. Pick **Backup**, **Mirror** or **Two-way** for each target.
7. Go to step **4 Back up**: **Preview (dry run)**, read the Log, and **Back up now**.
8. Optional: step **3 Schedule**.

## One-way, two-way and deletions

Each target of a folder in step 1 has its own rule:

- **Backup** and **Mirror** are one-way: this computer is the master. **Backup** (the default) only adds and
  updates files. **Mirror** also **deletes** files that exist only in that folder's backup, so Preview first.
- **Two-way** (sync): new and edited files are copied in both directions, newest edit wins. **Deletions are never
  propagated**: a file deleted on one side comes back from the other. If both sides changed the same file, the
  newest version keeps the name and the older one is kept as `name.ext.conflict-YYYYMMDD-HHMMSS` on both sides.
  ursoSYNC remembers what was identical after the last successful sync to tell which side changed. Compared by
  size and modification time, so keep both computers' clocks correct.

## How it works

- Backups run `rsync -avh` to `user@host:/path/` over SSH and/or to the drive's folder; two-way
  mode lists both sides, plans the copies, and runs `rsync --files-from` in each direction.
- **Built-in engine** (automatic on Windows or when rsync is missing; force with *Settings* `"engine"` in
  `config.json` or the environment variable `URSOSYNC_ENGINE=python|rsync`): compares size and modification
  time, copies changed files (a tar stream over SSH for the other computer, plain file copies for drives)
  and optionally deletes extras.
- Secure login uses its own key `~/.ssh/id_ursosync` (no passphrase, so scheduled runs work unattended) and
  never edits your other keys or `~/.ssh/config`.
- Settings (`config.json`), layout (`layout.json`) and sync state (`state/`) live in
  `~/Library/Application Support/ursoSYNC` (Mac), `~/.config/ursosync` (Linux) or `%APPDATA%\ursoSYNC` (Windows).
  Log: `~/Library/Logs/ursoSYNC.log` (Mac), `ursosync.log` in the settings folder (Linux), `ursoSYNC.log` there (Windows).
- The schedule runs `python3 -m ursosync --run` through a launch agent (Mac,
  `~/Library/LaunchAgents/com.ursomics.ursosync.plist`), one line in your crontab marked `# ursoSYNC` (Linux; other
  cron lines are never touched) or a Task Scheduler task named `ursoSYNC` (Windows). **Off** removes it.

## Command line

```bash
python3 -m ursosync --run              # run the saved backup now (no window)
python3 -m ursosync --run --dry-run    # preview only
```

## Troubleshooting

- **Other computer not found**: its SSH server must be on and both computers on the same network. Linux scans
  need `avahi-utils` installed; Windows has no scan. You can always type the name or IP address.
- **"Permission denied"** while setting up secure login: wrong username or password. Check with `whoami` on
  that computer (the Terminal panel only runs commands on *this* computer).
- **Scheduled backup can't read a folder or drive**: grant access in System Settings → Privacy & Security
  (Full Disk Access / Removable Volumes) to the Python or ursoSYNC app that runs the job.
- **exFAT/FAT32 drive**: tick *External drive is exFAT/FAT32* in Settings.
- macOS ships an old `rsync` (2.6.9); everything here works with it. `brew install rsync` gives a newer one.
- **Windows**: the receiving side must be a Mac or Linux computer. If *Set up secure login* says `ssh-keygen` is
  missing, enable *OpenSSH Client* in Windows Optional Features.

## Roadmap

Cloud targets (OneDrive, Dropbox, AWS S3, Google Drive and more) through [rclone](https://rclone.org).

## Development

```bash
pip install pytest PySide6
QT_QPA_PLATFORM=offscreen python3 -m pytest
```

Ask Claude lives in `ursosync/assist.py`. Logic lives in `ursosync/core.py` (SSH, two-way sync, schedule), `ursosync/osdep.py` (per-OS paths, drives, discovery,
schedulers), `ursosync/engine.py` (built-in copy engine) and `ursosync/controller.py`
(window-independent app logic: run/stop, terminal, layout, palette). The desktop window is `ursosync/gui_qt.py` (PySide6); the web page is `ursosync/web.py` with `ursosync/webui/index.html`.

## Status

Version 0.4. The core, both copy engines, two-way sync and controller are unit-tested and were run end to end
over SSH on Linux (key setup with both the OpenSSH and the paramiko path); the desktop window and the web page have automated tests; the Linux installer was built and started on Linux. **Not yet tested on real hardware:** the macOS window, Bonjour scan and `launchd`; and on Windows the
window, drive detection, Task Scheduler and paramiko login. **Ask Claude** is tested against a stand-in for Claude Code (flags checked against `claude --help`), not yet against a real
session in the window. Please open an issue if something looks off.

## License

The **code** is MIT, © 2026 Ursus (@ursomics). See [LICENSE](LICENSE).
The **brand artwork** (U-bear marks, logos and icons in `docs/branding/` and `ursosync/assets/`) is © 2026 Ursus (@ursomics)
and is **not** covered by the MIT license; see [docs/branding/README.md](docs/branding/README.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/branding/ursomics-logo-on-dark.png">
    <img src="docs/branding/ursomics-logo-on-light.png" alt="Ursomics™" width="260">
  </picture>
</p>
