# Changelog

## Unreleased
- Back up several folders at once, each with its **own list of targets**: any number of other computers and
  external drives (**+ Other computer**, **+ External drive**, ✕ to remove). Each target has its own rule,
  **Backup** (one-way, deleted files stay in the backup), **Mirror** (one-way, an exact copy) or **Two-way**, its
  own folder there ("to"), and its own secure login / connection test. A new folder starts with no target; you add them after choosing the folder.
- Steps 1 Folders and 2 Targets are one step now, **Folders & targets**; the separate target cards, the Mode boxes
  and the "Mirror deletions" switch are gone. The app has four steps. Older settings are converted to the same
  targets and behaviour.
- Folders that cannot be read ("Permission denied", on either side) no longer stop a two-way sync: they are skipped
  with a warning and nothing in them is copied or deleted. The built-in copy engine no longer mirrors away backup
  copies of a folder it could not read.
- Drag-and-drop folder picking as in ursoTYPE: a large dashed drop area in step 1, and folders dropped anywhere in the
  window (or on the web page) are added. Settings from 0.4 are kept: the one folder still goes straight into the
  target folder.

## 0.4.0
- New desktop window in PySide6 (Qt) with the same step-by-step layout as ursoUMAP: numbered steps, "About this step"
  cards, help under every option, a "Back up now" button, Light / Auto / Dark and three text sizes. Brand blue kept.
- The web page uses the same layout and settings.
- Installers for macOS (Apple Silicon and Intel, signed and notarized), Windows and Linux (.deb, .AppImage, .tar.gz), built by GitHub Actions.
- Ursomics UBear brand kit; blue ursoSYNC mark.
- Ask Claude panel (edit with a restore point), built-in copy engine for Windows, schedules for launchd, cron and Task Scheduler.

## 0.3.x and earlier
- Tkinter edition, one-way and two-way sync, secure-login helper, terminal and problems panels.
