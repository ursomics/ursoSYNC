<p align="center">
  <img src="branding/ursoSYNC-mark-1024.png" alt="ursoSYNC™" width="130">
</p>

# ursoSYNC™ User Manual

**Back up and sync your folders to another computer or an external drive. No Terminal skills needed.**

This manual is written for people who have never used a backup tool before. Every screen and every option is explained, with pictures. If you only want the short version, jump to [Quick start in 10 steps](#3-quick-start-in-10-steps).

> **About the pictures.** The screenshots use made-up example names (a folder called *ThesisData*, a computer called *studio-mac.local*, a drive called *BACKUP-DRIVE*). They were taken on Linux, so keyboard shortcuts in the pictures say **Ctrl**. On a Mac, use **Cmd** instead. Fonts and window frames look slightly different on your computer, but the app is the same.

## Contents

1. [What ursoSYNC does](#1-what-ursosync-does)
2. [Install it](#2-install-it)
3. [Quick start in 10 steps](#3-quick-start-in-10-steps)
4. [Prepare the other computer](#4-prepare-the-other-computer-only-for-the-other-computer-target)
5. [A tour of the window](#5-a-tour-of-the-window)
6. [Step 1: Folders & targets](#6-step-1-folders--targets)
7. [Step 2: Options](#7-step-2-options)
8. [Step 3: Schedule](#8-step-3-schedule)
9. [Step 4: Back up](#9-step-4-back-up)
10. [Tools: Terminal, Problems, Ask Claude, Guide](#10-tools)
11. [Command palette and keyboard shortcuts](#11-command-palette-and-keyboard-shortcuts)
12. [Light, dark and text size](#12-light-dark-and-text-size)
13. [The web page version](#13-the-web-page-version)
14. [Where ursoSYNC keeps its files](#14-where-ursosync-keeps-its-files)
15. [Safety: what ursoSYNC will and will not do](#15-safety-what-ursosync-will-and-will-not-do)
16. [Troubleshooting](#16-troubleshooting)
17. [Frequently asked questions](#17-frequently-asked-questions)
18. [Uninstall and turn things off](#18-uninstall-and-turn-things-off)
19. [Credits and license](#19-credits-and-license)

---

## 1. What ursoSYNC does

ursoSYNC copies one folder (and everything inside it) to **another computer**, to an **external drive**, or to **both at once**. It uses `rsync`, a trusted copy tool that is already on Macs and Linux and is bundled with the Windows version. Only files that changed are copied, so the second backup is much faster than the first.

There are two ways to copy, and you choose one for each target:

| Mode | What it means | Good for |
|---|---|---|
| **One-way** | A backup. *This* computer is the master. The target becomes a copy of your folder. Your original is never changed. | Backups, archives, "my files are safe somewhere else". |
| **Two-way** | Both sides are kept equal. A new or changed file on either side is copied to the other. Deleted files are **never** deleted on the other side (a deleted file simply comes back). If both sides changed the same file, the older one is kept next to it as `name.ext.conflict-<date-time>`. | Two computers you work on, for example a laptop and a desktop. |

Two examples:

- **One-way to an external drive.** Your thesis folder is copied to the drive *BACKUP-DRIVE* every night. If your laptop dies, the copy is on the drive.
- **Two-way between two Macs.** You edit a document on your laptop at work; at home your desktop has the new version after the next sync.

You choose this in [Step 1](#6-step-1-folders--targets), separately for each folder and each target, and one-way comes in two kinds: **Backup** (the default) only *adds and updates* files, so nothing is ever lost by accident; **Mirror** makes the backup an exact copy, so a file you delete is also deleted from the backup. So one folder can be mirrored to the external drive and synced two-way with your other computer, while another folder is only backed up.

---

## 2. Install it

Download the file for your computer from the **Releases** page: <https://github.com/ursomics/ursoSYNC/releases/latest>

| Your computer | Download this | How to install |
|---|---|---|
| **Mac with Apple chip** (M1, M2, M3, M4 or newer) | `ursoSYNC-<version>-macOS-AppleSilicon.dmg` | Open the file, drag **ursoSYNC** onto **Applications**. |
| **Mac with Intel chip** (older Macs) | `ursoSYNC-<version>-macOS-Intel.dmg` | Same as above. |
| **Windows 10 or 11** | `ursoSYNC-<version>-windows-setup.exe` | Double-click it and follow the installer. A portable `.zip` is also available: unzip it and run `ursoSYNC.exe`. |
| **Linux (Ubuntu, Debian, Mint)** | `ursoSYNC-<version>-linux-amd64.deb` | Double-click it, or run `sudo apt install ./ursoSYNC-<version>-linux-amd64.deb`. |
| **Linux (any distribution)** | `ursoSYNC-<version>-linux-x86_64.AppImage` | Right-click the file → Properties → Permissions → **Allow executing**, then double-click it. Or run `chmod +x ursoSYNC-*.AppImage` and then `./ursoSYNC-*.AppImage`. |
| **Linux (any distribution)** | `ursoSYNC-<version>-linux-x86_64.tar.gz` | Unpack it and run `./ursoSYNC/install.sh`. |

**Not sure which Mac you have?** Click the Apple menu → **About This Mac**. If it says *Chip: Apple M…* choose Apple Silicon. If it says *Processor: Intel…* choose Intel.

**Mac:** the installers are signed by the developer and checked (notarized) by Apple, so you can open the app normally. You do not need to right-click.

**Windows:** the installer is not signed yet. If a blue "Windows protected your PC" box appears, click **More info**, then **Run anyway**.

**Run from source (for developers and tinkerers).** You need Python 3.10 or newer. In the downloaded source folder run:

```bash
pip install .                 # also installs PySide6
ursosync                      # opens the desktop app
ursosync --web                # opens the web page version instead
```

---

## 3. Quick start in 10 steps

1. Open **ursoSYNC**.
2. **Step 1 Folders & targets:** drag the folders you want to back up onto the window (or click **Add folder…**). Leave each on **Backup**.
3. Under a folder, press **+ External drive**, pick your drive, and check the folder name for the copy (**to**).
4. (Optional) Press **+ Other computer**, then scan or type its name and your username there, click **Browse…** to choose the folder, click **Set up secure login…** once, and click **Test connection**.
5. Leave each folder on **Backup** unless you really want Mirror or Two-way.
6. **Step 2 Options:** leave everything as it is for the first time.
7. Click **Preview (dry run)** on **Step 4 Back up**. Read the log. Nothing is copied yet.
8. Happy with the list? Click **Back up now**.
9. Look for **finished OK** at the end of the log.
10. (Optional) **Step 3 Schedule:** choose how often the backup should run by itself and click **Apply schedule**.

---

## 4. Prepare the other computer (only for the "other computer" target)

Skip this section if you only back up to an external drive.

The other computer must accept secure (SSH) connections. This is a one-time job on that computer.

**If the other computer is a Mac**

1. Open **System Settings → General → Sharing**.
2. Turn on **Remote Login**.
3. Write down the short account name. Open the **Terminal** app on that Mac and type `whoami`, then press Return. The answer (for example `ursus`) is the **username** you will type in ursoSYNC. It is *not* the long "full name" shown on the login screen.

**If the other computer is Linux**

1. Install the SSH server: `sudo apt install openssh-server` (Ubuntu and Debian).
2. Start it: `sudo systemctl enable --now ssh`.
3. Find your username with `whoami`.

**If the other computer runs Windows**

Windows can be the computer you back up *from*, but it cannot be the receiving computer in this version.

Both computers must be on the **same network** (the same Wi-Fi or cable), unless you know its internet address and the router allows connections to it.

---

## 5. A tour of the window

![The Folder step with the sidebar, steps and tools](screenshots/01-folder.png)

The window has two parts: a **sidebar** on the left and one **page** on the right.

| Part | What it does |
|---|---|
| **Brand header** (top left) | The ursoSYNC mark, name and tagline. |
| **STEPS** | Four numbered steps: **Folders & targets, Options, Schedule, Back up**. The circle is **green** with a check mark when the step is complete, **red** when something needs attention, **blue** for the step you are looking at, and a plain number when you have not been there yet. |
| **Back up now** (blue button) | Starts the backup from any page. |
| **TOOLS** | **Terminal**, **Problems**, **Ask Claude** and **Guide**. |
| **TEXT SIZE** | Three sizes: small **A**, normal **A**, large **A**. |
| **APPEARANCE** | **Light**, **Auto** (follows your computer) or **Dark**. |
| **Version line** | Shows the version, the license and the copyright. |
| **Page** | Each page has a title, a blue **About this step** card (click **Hide** to fold it away), one or more **settings cards**, and **Previous / Next** buttons at the bottom. |
| **Status bar** (bottom) | Left to right: the number of folders, whether the other computer and the drive are on, the schedule, the number of problems (click it to open Problems), and the newest message on the right. |
| **Divider** | The thin dotted line between the sidebar and the page. Drag it to make the sidebar wider or narrower. **Options → Reset layout** puts it back. |
| **Menu bar** | **File, View, Run, Help**. On a Mac this is the normal menu bar at the top of the screen. On Windows and Linux it is inside the window. Every menu item is also in the command palette. |

Your settings are saved automatically when you change pages, run a backup or close the window. You can also save at any time with **Cmd+S** (Ctrl+S).

---

## 6. Step 1: Folders & targets

Each folder you back up has its own list of **targets**: the places its copies go. A target is another computer or an external drive, and a folder can have as many as you like (for example two computers and a drive).

### 6.1 Folders to back up

![Step 1 Folders & targets](screenshots/01-folder.png)

**Folders to back up.** Drag one or more folders from Finder or File Explorer anywhere onto the ursoSYNC window (the big dashed area lights up), or click the dashed area or **Add folder…** to pick one. Add as many folders as you like. Everything inside each folder, including all sub-folders, is copied. Your original folders are only read, never changed (except in two-way mode, where new files from the other side are added to them). If you drop a single file, ursoSYNC skips it and tells you: it backs up folders, so drop the folder that holds the file.

A new folder starts with no target. Under it, press **+ Other computer** and/or **+ External drive** to choose where it goes. The computer and drive you used last are filled in, with a **to** folder of the folder's own name; check it before the first run.

| Setting | What it does |
|---|---|
| **+ Other computer** / **+ External drive** | Adds a target to this folder. |
| **Backup** | One-way, the safe default. New and changed files are copied. A file you delete here **stays** in the backup. |
| **Mirror** | One-way. The backup becomes an **exact copy** of this folder: a file you delete here is also **deleted from the backup**. **Back up now** asks you to confirm first; run a **Preview** before the first real run. |
| **Two-way** | Both sides stay equal: new and changed files go both ways, deleted files are never deleted on the other side, and if both sides changed a file the older one is kept as a `.conflict-` copy. |
| **to** | The folder this folder is copied to on that target: a full path on the other computer (for example `/Users/name/Backups/Projects`), or a folder on the drive (for example `Backups/Projects`). It is created if it is missing. Press **Browse…** to pick one. Two copies can never go to the same place on one computer or drive, or one inside the other. |
| **✕** next to a target | Removes that target. Nothing is deleted, here or there. |
| **✕** next to the folder name | Removes the folder from the list. Nothing is deleted, here or in the backup. |

Settings saved by older versions keep working: each folder gets the targets it had, with the same mode and the same folder there (One-way becomes Backup, or Mirror if "Mirror deletions" was on).

**In the web page** (`ursosync --web`) you can drag folders onto the page too. A browser only tells the page a dropped folder's *name*, not where it is, so ursoSYNC looks for a folder with that name in your home folder. If it finds exactly one, it is added; if it finds several (or none), it asks you to pick.

Good choices: *Documents*, *Projects*, *Photos*, a research data folder.

ursoSYNC will refuse these, to protect you from huge or dangerous copies:

- your whole disk (for example `/` or `C:\`),
- your home folder itself (pick a folder *inside* it).

### 6.2 The targets of a folder

#### Other computer

![An other-computer target](screenshots/03-targets-connected.png)

| Field | What to enter or do |
|---|---|
| **computer** | The name of the other computer. Click **Scan** to look for computers on your network (Mac and Linux), then pick one from the list. Or type it. A Mac's friendly name such as `Alex's MacBook Pro` is converted for you to `Alexs-MacBook-Pro.local`. An internet address such as `192.168.1.20` or a name such as `nas.example.com` works as you type it. |
| **Scan** | Looks for computers on your network. It uses Bonjour on a Mac and Avahi on Linux (install `avahi-utils` if nothing is found). Windows has no scan, so type the name. |
| **user** | The short account name on the other computer (see [section 4](#4-prepare-the-other-computer-only-for-the-other-computer-target)). The drop-down remembers names you used before. |
| **to** | Where the copy is stored over there. It must be a full path starting with `/`, for example `/Users/ursus/Backups/Projects`. Paths that are too short (like `/` or `/Users`) are refused for safety. |
| **Browse…** | Opens a folder tree of that computer (see below). Works after the secure login is set up. |
| **Set up secure login…** | One-time setup per computer so ursoSYNC can connect without asking for a password each time (see below). |
| **Test connection** | Checks that the computer can be reached without a password. The line next to the button says **Connected.** |

##### Set up secure login (one time)

![The secure login box](screenshots/05-secure-login.png)

1. Click **Set up secure login…**.
2. Type the account's **password** on the other computer and click **OK**.
3. ursoSYNC makes a private key for itself (`~/.ssh/id_ursosync`) and installs the matching public key on the other computer.

The password is used once and is **never stored**. After this, backups run without any password. If you type the wrong username or password you will see *Permission denied*; try again.

##### Browse folders on the other computer

![The remote folder tree](screenshots/04-remote-folder-tree.png)

Click **Browse…** next to the folder box. Click the little arrows to open folders and click a folder to select it. If the secure login is missing, the window offers **Set up secure login…**, and **Try again** reconnects. You can also click **New folder…** to make one on the other computer. This saves you from typing long paths.

#### External drive

![An external-drive target](screenshots/03b-targets-drive.png)

| Field | What to enter or do |
|---|---|
| **drive** | Pick the drive from the list, or type its path. Click the **↻** button to look again after you plug a drive in. Only external drives are listed (never your main disk). |
| **to** | The folder on the drive for this folder's copy, for example `Backups/Projects`. Click **Browse…** to pick an existing folder in a window. It can **not** be the same as the source folder. |

If a drive is unplugged when a backup runs, the targets on that drive are skipped and the log says **external drive … is not connected. Skipped.** The other targets still run.

---

## 7. Step 2: Options

![Step 2 Options](screenshots/06-options.png)

The defaults are safe. Change something only if you know why.

| Option | What it does |
|---|---|
| **External drive is exFAT/FAT32** | Tick this if your drive is formatted as exFAT or FAT32 (common for drives shared between Windows and Mac). These formats cannot store file permissions or owners, and the copy would otherwise report errors. Not sure? Open the drive in Finder → **Get Info**, or File Explorer → **Properties** and look at "Format" / "File system". |
| **Choose logo…** | Puts your own picture in the sidebar in place of the ursoSYNC mark. PNG, JPG, GIF or WebP. |
| **Choose banner…** | Shows your own wide picture on the Back up page. |
| **Remove both** | Goes back to the default ursoSYNC art. |
| **Reset layout** | Puts the sidebar width back to normal. |

---

## 8. Step 3: Schedule

![Step 3 Schedule](screenshots/07-schedule.png)

Let your computer run the saved backup by itself, even when the ursoSYNC window is closed.

| Choice | When it runs |
|---|---|
| **Off** | Never (and removes an old schedule). |
| **Every hour** | At the start of every hour. |
| **Every 6 hours** | Four times a day. |
| **Daily at 2:00 AM** | Once a night. |
| **At login** | Each time you log in to your computer. |

Choose one and click **Apply schedule**. Choose **Off** and click **Apply schedule** to remove it. Behind the scenes ursoSYNC uses launchd on a Mac, cron on Linux and Task Scheduler on Windows.

Tips:

- **Preview once** before you turn the schedule on.
- The computer must be awake and logged in at that time. If it is asleep, the run happens later.
- A scheduled run uses the **saved** settings. If you change settings, they are saved when you leave the page; apply the schedule again only if you want to change *when* it runs.
- On a Mac, if a scheduled run cannot read a folder or drive, open **System Settings → Privacy & Security → Full Disk Access** (and **Files and Folders → Removable Volumes**) and allow ursoSYNC.

---

## 9. Step 4: Back up

![Step 4 Back up, ready to run](screenshots/08-backup-ready.png)

The page shows a summary of what will happen (source, targets, modes, schedule) and the buttons:

| Button | What it does |
|---|---|
| **Back up now** | Copies the files. (Also the blue button in the sidebar, or **Cmd+R**.) |
| **Preview (dry run)** | Shows what *would* be copied or deleted and changes **nothing**. (**Cmd+Shift+R**.) Use it every time you change settings. |
| **Stop** | Stops a running backup. (**Cmd+.**) A stopped backup is safe; run it again to continue. |

### Preview first

![A preview (dry run) in the log](screenshots/09-backup-preview.png)

The log lists each file that would be copied. Nothing is changed. If something looks wrong, stop here and fix the settings.

### Read the log

![A finished backup](screenshots/10-backup-done.png)

| Colour | Meaning |
|---|---|
| **Blue** | A section heading (for example which target is running). |
| **Green** | Success. |
| **Yellow** | A file that is deleted (mirror mode) or a conflict (two-way mode). Look at these. |
| **Red** | An error. |
| **Grey** | Details such as the exact `rsync` command. |

At the end the log says **finished OK** or **finished WITH PROBLEMS**. If there were problems, scroll up to the red lines, or see [Troubleshooting](#16-troubleshooting).

The command ursoSYNC runs is `rsync -avh` plus a few exclusions. It skips macOS junk files (`.DS_Store`, `.Trashes`, `.Spotlight-V100`, `.fseventsd`), so they never clutter your backup.

---

## 10. Tools

### 10.1 Terminal

![The Terminal tool](screenshots/11-terminal.png)

A small command line inside the app. Type a command and press **Enter**.

- **Up / Down** arrows bring back earlier commands.
- `clear` clears the screen, `help` lists the built-in commands.
- **Ctrl+C** stops the running command.
- Programs that take over the whole screen (such as `vim`) do not work here.

You never *need* the Terminal to use ursoSYNC. It is there if you want to check something quickly, for example `ls /Volumes`.

### 10.2 Problems

When everything is fine, the page says so:

![Problems: all good](screenshots/12-problems-ok.png)

When something is missing or wrong, it is listed in plain words, and the matching step turns **red**:

![Problems: a list of things to fix](screenshots/13-problems.png)

What each message means and how to fix it:

| Message | Fix |
|---|---|
| Choose at least one folder to back up. | Go to Step 1 and add a folder. |
| … would be copied inside the copy of … | One folder's **to** is inside another folder's copy on the same computer or drive. In Step 1, give it a **to** folder side by side with the other, not inside it. |
| … go to the same folder … | Give each copy its own **to** folder in Step 1. |
| … has no target yet | Press **+ Other computer** or **+ External drive** under that folder. |
| This folder is in the list twice | Remove one of them with **✕**. |
| The source folder does not exist | The folder was moved or deleted. Choose it again. |
| Pick a specific folder, not your whole disk or home folder root. | Choose a folder *inside* your home folder. |
| Turn on at least one backup target. | Tick the other computer, the drive, or both. |
| Enter the username on the other computer. | Fill in **Username**. |
| Choose or enter the other computer. | Fill in **Computer**. |
| Enter the folder on the other computer. | Fill in **Folder on that computer**. |
| The folder on the other computer must be a full path starting with /. | Use a path like `/Users/ursus/Backups`. |
| The folder on the other computer is too shallow (for safety). | Pick a folder at least one level deeper than `/Users`. |
| Choose the external drive. | Plug the drive in, click **↻**, pick it. |
| Enter a folder name on the external drive. | Fill in **Folder on drive**. |
| The backup folder cannot be the same as the source folder. | Use a different folder name or place. |

### 10.3 Ask Claude (change the app by asking)

![The Ask Claude tool](screenshots/14-ask-claude.png)

An optional helper for people who like to adapt the app: describe a change in plain English (for example *make the sidebar wider*, *use a dark red theme*, *change the wording on the Back up button*) and Claude Code edits the app for you.

**You need:** the **source version** of ursoSYNC (a downloaded source folder, not the installed app) and the free-to-install **Claude Code** program, signed in once (run `claude` in a terminal and follow the instructions).

**Safe by design:**

- A **restore point** of the code is saved before every request (the last 10 are kept).
- Claude Code may only read, search and edit files in the app's own folder. It cannot run commands.
- Afterwards every Python file is checked. If something is broken, the log tells you and points to **Undo last change**.
- Your backup settings, keys and data are never touched.

**Buttons:**

| Button | What it does |
|---|---|
| **Send** | Sends your request (or press Enter). |
| **Stop** | Stops the request. |
| **Undo last change** | Goes back to the previous restore point. Click again to go back further. |
| **Restart app** | Reopens the window so you see the change. |
| **follow up on the last change** | Tick this to continue the previous conversation instead of starting a new one. |

You do not need this tool for normal backups.

### 10.4 Guide

![The Guide page](screenshots/15-guide.png)

A built-in quick start and a shortcut list, always one click away.

---

## 11. Command palette and keyboard shortcuts

![The command palette](screenshots/16-command-palette.png)

Press **Cmd+Shift+P** (Ctrl+Shift+P on Windows and Linux), type a few letters of what you want, and press **Enter**. The palette lists every action in the app, for example:

- Run: Back up now / Preview backup (dry run) / Stop
- Other computer: Set up secure login / Test connection / Scan network for computers / Browse folders on it
- Add a folder to back up
- Save settings
- Go to any step or tool

| Shortcut (Mac) | Windows / Linux | Action |
|---|---|---|
| Cmd+Shift+P | Ctrl+Shift+P | Command palette |
| Cmd+R | Ctrl+R | Back up now |
| Cmd+Shift+R | Ctrl+Shift+R | Preview (dry run) |
| Cmd+. | Ctrl+. | Stop |
| Cmd+S | Ctrl+S | Save settings |
| Cmd+B | Ctrl+B | Show or hide the sidebar |
| Ctrl+` | Ctrl+` | Open the Terminal |

---

## 12. Light, dark and text size

![Targets in the light theme](screenshots/17-targets-light.png)

At the bottom of the sidebar, choose **Light**, **Auto** or **Dark**, and one of three text sizes. Both are remembered.

![Back up page in the light theme](screenshots/18-backup-light.png)

---

## 13. The web page version

Run `ursosync --web` (from the source version) to get the same app in your web browser. The link it prints (and usually opens by itself) looks like `http://127.0.0.1:8765`.

![The web version, Folder step](screenshots/19-web-folder.png)

![The web version, the targets cards of step 1](screenshots/20-web-targets.png)

![The web version, Back up step](screenshots/21-web-backup.png)

![The web version in the light theme](screenshots/22-web-light.png)

It has the same five steps, the same Light / Auto / Dark theme and text sizes, and the same Problems, Ask Claude and Guide tools. Extra shortcuts: **Ctrl+Enter** backs up, **Ctrl+Shift+Enter** previews.

Good to know:

- The **Choose** button opens a folder picker for the computer where ursoSYNC is *running*. That makes the web version handy for a computer you reach remotely (for example a lab server): run it there, and open the page through an SSH tunnel (see the README).
- Keep the link private. Anyone who can open the page can start backups from that computer. By default it only answers on the same computer (`127.0.0.1`).
- Use `--port 9000` to pick another port and `--no-browser` to stop it from opening a window.

---

## 14. Where ursoSYNC keeps its files

| What | Where |
|---|---|
| Settings, layout, two-way memory | **Mac:** `~/Library/Application Support/ursoSYNC/` · **Linux:** `~/.config/ursosync/` · **Windows:** `%APPDATA%\ursoSYNC\` (files `config.json`, `layout.json` and the folder `state/`) |
| Log file | **Mac:** `~/Library/Logs/ursoSYNC.log` · **Linux and Windows:** inside the settings folder |
| Secure-login key | `~/.ssh/id_ursosync` and `id_ursosync.pub` |
| Schedule | **Mac:** `~/Library/LaunchAgents/com.ursomics.ursosync.plist` · **Linux:** one line in your crontab ending with `# ursoSYNC` · **Windows:** a Task Scheduler task named `ursoSYNC` |

`~` means your home folder.

The setting **Engine** in `config.json` can be `auto` (default), `rsync` or `python`. `auto` uses rsync when it is installed and a built-in Python copier otherwise. Most people never change it.

---

## 15. Safety: what ursoSYNC will and will not do

- It **never changes or deletes your source folder** in one-way mode.
- It **never deletes on the other side in two-way mode.** Deleted files come back; conflicts are kept as `.conflict-` copies.
- Every folder starts as **Backup**; **Mirror** only applies to the folders you set to it, and ursoSYNC asks you to confirm before every run that could delete.
- It refuses to back up your whole disk or home folder, and refuses very shallow target paths.
- It **never stores your password.** Only a key file in `~/.ssh` is created.
- It sends **nothing over the internet** to the developers: no tracking, no accounts. Everything is free and open source (MIT).
- A **Preview** is always available and changes nothing.

A backup is only a backup if you can get the files back. Once in a while, open the backup folder and check that your files are there.

---

## 16. Troubleshooting

| What you see | Why, and what to do |
|---|---|
| **No computers found** when you click Scan | The other computer's Remote Login / SSH server is off, or it is on a different network. On Linux install `avahi-utils`. Windows has no scan. Type the name or the IP address instead. |
| **Permission denied** while setting up secure login | The username or password is wrong. The username is the short account name from `whoami`, not the full name. |
| **Cannot reach the other computer** or **Connection timed out** | It is asleep, switched off, or on another network. The external drive target still runs. Wake the other computer and try **Test connection**. |
| **Host key verification failed** | The other computer was reinstalled and has a new identity. On this computer remove its old line from `~/.ssh/known_hosts`, then run **Set up secure login…** again. |
| **Browse…** shows nothing | Set up the secure login first and make sure **Test connection** says Connected. |
| **external drive is not connected. Skipped.** | The drive is unplugged or sleeping. Plug it in, click **↻**, and run again. |
| Errors about permissions on the drive | Tick **External drive is exFAT/FAT32** in Step 2. |
| Scheduled run did nothing | The computer was off or asleep. On a Mac, allow Full Disk Access for ursoSYNC. Check the log file (section 15). |
| **Ask Claude says Claude Code was not found** | Install Claude Code and run `claude` once in a terminal to sign in. |
| **Windows: "ssh-keygen not found"** | Turn on **OpenSSH Client**: Settings → Apps → Optional features → Add a feature. |
| **WARNING: no permission to read …; skipped** | ursoSYNC may not open that folder (on this computer or the other one), for example because it belongs to another user or macOS protects it. It is left out: nothing in it is copied, changed or deleted, and the rest of the folder is synced. To include it, fix its permissions (`ls -ld` shows the owner) or give ursoSYNC / Remote Login Full Disk Access on that Mac. |
| The two-way sync left `.conflict-` files | Both sides changed the same file. Open both, keep the one you want, and delete the other. |
| The app does not open on Linux AppImage | Make sure the file is executable (section 2). On very new systems, install `libfuse2`, or run it with `--appimage-extract-and-run`. |

Still stuck? Open an issue at <https://github.com/ursomics/ursoSYNC/issues> and include the text from the log (remove any private names first).

---

## 17. Frequently asked questions

**Is my first backup slow?** Yes, the first copy moves everything. Later ones only move what changed.

**Can I back up several folders?** Yes. Drag them all into Step 1. Each one has its own list of targets (computers and drives), each with its own Backup, Mirror or Two-way rule and its own folder there. **Back up now** and the schedule run all of them, one after the other.

**Does it compress or encrypt the files?** No. The copy is an ordinary folder you can open anywhere. Data sent to another computer travels through an encrypted SSH connection.

**Does it keep old versions of a file?** No. One-way keeps the *latest* copy; it is not a version history. (Two-way keeps an older conflicting version as a `.conflict-` file.)

**What if I rename a folder?** It is treated as a new folder. The old name stays on the backup (Mirror only deletes inside that folder's own target folder).

**Can I use it with a NAS?** Yes, if it offers SSH and rsync, and you have its username. Use its name or IP in **Computer**.

**Can two people share one backup folder?** Not recommended. Use a different folder name per person.

**Is it free?** Yes. The code is free and open source under the MIT license.

---

## 18. Uninstall and turn things off

- **Stop automatic backups:** Step 3 Schedule → **Off** → **Apply schedule**.
- **Remove the secure login:** delete `~/.ssh/id_ursosync` and `~/.ssh/id_ursosync.pub` on this computer, and delete the line ending in `ursosync@…` from `~/.ssh/authorized_keys` on the other computer.
- **Remove your settings:** delete the settings folder listed in section 15.
- **Remove the app:**
  - **Mac:** drag ursoSYNC from **Applications** to the Trash.
  - **Windows:** Settings → Apps → ursoSYNC → Uninstall.
  - **Linux:** `sudo apt remove ursosync` (.deb), delete the file (AppImage), or run `rm -rf ~/.local/opt/ursoSYNC ~/.local/bin/ursosync ~/.local/share/applications/ursosync.desktop` (.tar.gz).

Your backed-up files are **never** removed by uninstalling.

---

## 19. Credits and license

ursoSYNC™ is part of the **ursoSOFT** family from **Ursomics** (<https://github.com/ursomics>).

**© 2026 Ursus (@ursomics)**

The **code** is released under the **MIT license** (see `LICENSE`). The **brand artwork** (the ursoSYNC logo, mascot and banner art) is **not** covered by the MIT license; please do not reuse it without permission.
