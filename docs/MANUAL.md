<p align="center">
  <img src="branding/ursoSYNC-mark-1024.png" alt="ursoSYNC™" width="130">
</p>

# ursoSYNC™ User Manual

![ursoSYNC window](ursosync-window-preview.png)

*Example values and placeholder header art. The preview was rendered on Linux; fonts differ slightly on other systems.*

## 1. Before you start

On the **receiving computer** (a Mac or Linux machine; Windows can be *this* computer but not the receiving one):
turn on its SSH server and note the account's short username (`whoami` in a terminal).
Mac: System Settings → General → Sharing → **Remote Login**. Linux: install and start `openssh-server`.
You only need this for the *Other computer* target. On Windows also run `pip install paramiko` once.

## 2. Open the app

```bash
python3 -m ursosync
```

## 3. The window

The window has the same layout as the other urso tools. On the left is the **sidebar**; on the right is one **page** at a time.

| Part | What it does |
|---|---|
| **Brand header** | The ursoSYNC mark and name (your own logo replaces the mark if you chose one). |
| **STEPS** | Five numbered steps: **1 Folder**, **2 Targets**, **3 Options**, **4 Schedule**, **5 Back up**. The circle is blue for the open step, green when the step is done and red when it needs attention. |
| **Back up now** | The blue button under the steps runs a backup from any page. |
| **TOOLS** | **Terminal**, **Problems**, **Ask Claude** and **Guide**. |
| **Text size / Appearance** | Three text sizes (small, normal, big) and **Light / Auto / Dark** (Auto follows your computer). Remembered. |
| **Pages** | Each page has a title, an **About this step** card (click Hide to fold it), **Settings** cards with help text under every option, and **Previous / Next** buttons. |
| **Status bar** | Targets and modes, schedule, number of problems (click to open Problems), and the latest message. |
| **Divider** | Drag the dotted line between the sidebar and the page to resize the sidebar. Hide it with Cmd+B. |

### Step 1 Folder

Choose the **folder to back up**. Everything inside it, including sub-folders, is copied; the original is never changed.

### Step 2 Targets

Tick **Back up to another computer** and/or **Back up to an external drive**, and pick **One-way** or **Two-way** for each.

| Field | What to enter |
|---|---|
| Computer | Click **Scan** (Mac, Linux), or type the name. A Mac's friendly name (`Jay's MacBook Pro 14`) is converted to `Jays-MacBook-Pro-14.local`; IP addresses and host names work as typed. |
| Username | The short account name on the other computer, e.g. `Ursus`. The dropdown remembers earlier ones. |
| Folder on that computer | Full path starting with `/`, e.g. `/Users/Ursus/Projects` or `/home/ursus/Projects` (created if missing). |
| Set up secure login… | One-time: asks for that account's password, installs a dedicated key, never stores the password. |
| Test connection | Checks that the other computer can be reached without a password. |
| Drive / Folder on drive | Choose the external drive (↻ refreshes) and the folder name to create on it. |

### Step 3 Options

- **Mirror deletions** (one-way targets only): backups become an exact mirror; files deleted from the source are
  also deleted from the backups. Off by default.
- **External drive is exFAT/FAT32**: skip file permissions.
- **Appearance**: choose a logo and banner. The logo replaces the mark in the sidebar; the banner shows on the Back up page. PNG or GIF work out of the box; install Pillow (`pip install pillow`) for JPG/WebP.
- **Reset layout** restores the default sidebar width.

### Step 4 Schedule

Pick how often the saved backup runs by itself (hourly, every 6 hours, daily, at login) and click **Apply schedule**.
Choose **Off** and apply to remove it.

### Step 5 Back up

A summary of your settings, then **Back up now**, **Preview (dry run)** (shows what would happen and changes nothing)
and **Stop**. The **Log** below shows the live output with colors (blue sections, green OK, red errors, yellow
deletions/conflicts).

### Tools

- **Terminal**: type any shell command and press Enter. Up/Down recall earlier commands, `clear` clears, `help`
  lists built-ins, Ctrl+C stops the running command. Full-screen programs such as `vim` are not supported.
- **Problems**: what is wrong with the current settings (empty = all good).
- **Guide**: the quick start and shortcuts.

### Ask Claude (change the app with Claude Code)

Open **TOOLS → Ask Claude** (or the palette: *Ask Claude*). Type what you want, e.g. *make the sidebar
wider*, *use a dark red theme*, *change the button wording to…*, and press Enter. You see what Claude says
and which files it edits.

- **Needs**: the source version (`ursosync` or `python3 -m ursosync` from the downloaded source folder, not the installed app) and the Claude Code program
  installed and signed in (run `claude` once in a terminal). It finds the `claude` command, or the copy that
  the VS Code extension carries.
- **Safe by design**: a restore point of the code is saved before every request (last 10 kept); Claude Code may
  only read, search and edit files in the app's folder, never run commands; afterwards every Python file is
  checked and a broken result is reported with a pointer to **Undo last change**.
- **Buttons**: *Send*, *Stop*, *Undo last change* (restores the previous restore point; repeat to go back
  further), *Restart app* (reopens the window with the change), *follow up* (continue the previous conversation).
- Your backup settings, keys and data are not touched. Edits change the files on disk, so with a git clone you
  can also review them with `git diff`.

### Command palette and shortcuts

Press **Cmd+Shift+P** (Ctrl+Shift+P outside macOS), type a few words, and press Enter.

| Shortcut | Action |
|---|---|
| Cmd+Shift+P | Command palette |
| Cmd+R / Cmd+Shift+R | Back up now / Preview |
| Cmd+. | Stop |
| Cmd+B | Show/hide sidebar |
| Cmd+S | Save settings |
| Ctrl+` | Open the terminal |

## 4. One-way and two-way

**One-way**: this computer is the master. **Two-way**: changes on either side are copied to the other; the newest edit
wins; **deletions are never propagated** (a deleted file comes back from the other side); if both sides changed a file,
the older version is kept as `name.ext.conflict-<timestamp>` on both sides. Always **Preview** first; the log lists
every file that would move and every conflict.

## 5. First-time walkthrough

1. Sidebar → Backup: choose the folder.
2. Sidebar → Targets: scan/type the other computer, username, folder; click **Set up secure login…** and enter the password;
   click **Test connection** (Log shows "Connected.").
3. Choose the external drive and folder name.
4. Back in Backup: tick the targets and choose the modes.
5. **Preview (dry run)**, read the Log, then **Back up now**.
6. Optional: Sidebar → Schedule → choose a frequency → **Apply schedule**.

## 6. Where things are stored

| What | Where |
|---|---|
| Settings, layout, two-way state | Mac: `~/Library/Application Support/ursoSYNC/` · Linux: `~/.config/ursosync/` · Windows: `%APPDATA%\ursoSYNC\` (`config.json`, `layout.json`, `state/`) |
| Log file | Mac: `~/Library/Logs/ursoSYNC.log` · Linux/Windows: in the settings folder |
| Secure-login key | `~/.ssh/id_ursosync` (and `.pub`) |
| Schedule | Mac: `~/Library/LaunchAgents/com.ursomics.ursosync.plist` · Linux: a crontab line ending in `# ursoSYNC` · Windows: Task Scheduler task `ursoSYNC` |

## 7. Common problems

- **No computers found**: SSH server on? Same network? On Linux install `avahi-utils`; Windows has no scan. Type the name or IP instead.
- **Permission denied** while setting up secure login: wrong username or password.
- **Cannot reach the other computer**: it is asleep or off; the external drive part still runs.
- **Ask Claude says Claude Code was not found**: install it and sign in once by running `claude` in a terminal.
- **Windows: "ssh-keygen not found"**: enable *OpenSSH Client* in Settings → Apps → Optional features.
- **External drive skipped**: the drive isn't connected.
- **Scheduled run can't read a folder or drive**: grant Full Disk Access / Removable Volumes to Python (or ursoSYNC).

## 8. Turning things off

- Stop scheduled backups: Schedule → Off → Apply schedule.
- Remove secure login: delete `~/.ssh/id_ursosync*` here and remove the line ending in `ursosync@…` from
  `~/.ssh/authorized_keys` on the other computer.


## The web page version

Run `ursosync --web` (from source) to get the same app in your browser. Open the link it prints, or the one
your browser opens by itself. The page has the same five steps (Folder, Targets, Options, Schedule, Back up), the same
Light / Auto / Dark theme and text sizes, the Problems, Ask Claude and Guide tools, and shortcuts Ctrl+Enter (back up) and Ctrl+Shift+Enter (preview).
*Choose* opens a folder picker that browses the computer where ursoSYNC is running. For a remote computer,
tunnel the port with SSH (see the README) and keep the link private: anyone who has it can start backups.

## Installing the downloads

- **macOS**: open the `.dmg` for your Mac (Apple Silicon = M1 or newer, Intel = older Macs; in doubt, Apple menu →
  About This Mac), drag ursoSYNC into Applications, then right-click it → Open the first time.
- **Windows**: run `ursoSYNC-Setup-<version>.exe`. If SmartScreen warns, click *More info → Run anyway*.
- **Linux**: double-click the `.deb` (or `sudo apt install ./ursoSYNC-<version>-linux-amd64.deb`), or unpack the
  `.tar.gz` and run `./ursoSYNC/install.sh`. Start ursoSYNC from the applications menu or with `ursosync`.
