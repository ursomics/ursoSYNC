# Releasing ursoSYNC (macOS Apple Silicon and Intel, Windows, Linux)

The installers are built automatically on GitHub by `.github/workflows/release.yml`.
You do not need a Mac or a Windows PC for this.

## Icons

The app icons (from the Ursomics U-bear kit) are already in the repo: `packaging/icons/ursosync.icns` (Mac), `packaging/icons/ursosync.ico`
(Windows) and `ursosync.png` (1024 px source art). The brand artwork is not MIT-licensed (see docs/branding/README.md). The window icon is `ursosync/assets/app_icon.png` / `.ico`.
To change the artwork, replace those files. If only the PNG is replaced and the `.ico` / `.icns` are deleted,
`python packaging/make_icons.py` rebuilds them.

## Publish a version

1. Change the version number in `ursosync/__init__.py` and in `pyproject.toml`, and commit.
2. On GitHub open **Releases → Draft a new release**.
3. In **Choose a tag** type a new tag such as `v0.4.0` and pick *Create new tag*. Click **Publish release**.
4. Open the **Actions** tab: the *release* workflow runs for about 5 to 10 minutes.
5. When it is green, the release page has:
   - `ursoSYNC-<version>-macOS-AppleSilicon.dmg` and `ursoSYNC-<version>-macOS-Intel.dmg`
   - `ursoSYNC-<version>-linux-amd64.deb`, `ursoSYNC-<version>-linux-x86_64.AppImage` and `ursoSYNC-<version>-linux-x86_64.tar.gz`
   - `ursoSYNC-<version>-windows-setup.exe` (Windows installer)
   - `ursoSYNC-<version>-windows-portable.zip` (no installation; unzip and run `ursoSYNC.exe`)
   - `SHA256SUMS.txt`

To try the build without publishing, open **Actions → release → Run workflow**. The files appear at the bottom
of the run page as *mac-AppleSilicon*, *mac-Intel*, *windows* and *linux* downloads.

If a run fails, open it, click the red step and copy the error text; that is all that is needed to fix it.

## Signed and notarized Mac installers (Apple Developer account)

With five GitHub secrets the workflow signs both Mac apps with your **Developer ID Application** certificate, notarizes the
`.dmg` files with Apple and staples the ticket, so they open on any Mac with no warning. Without the secrets it still
builds, but the Mac installers are only ad-hoc signed (users must right-click → Open once).

One-time setup (all on your Mac):

1. **Certificate.** Xcode → Settings → Apple Accounts → your Apple ID → Manage Certificates → **+** → *Developer ID Application*.
2. **Export it.** Keychain Access → *login* → *My Certificates* → right-click *Developer ID Application: …* → **Export…** →
   save `ursosoft-cert.p12` on the Desktop with a password you choose. Put that password in your password manager.
3. **Make it one line of text.** In Terminal paste:
   `base64 -i ~/Desktop/ursosoft-cert.p12 | pbcopy`
   (the text is now on your clipboard; do not share it). Afterwards delete the `.p12` from the Desktop.
4. **App-specific password.** https://appleid.apple.com → Sign-In and Security → App-Specific Passwords → make one called `notarytool`.
5. **Team ID.** https://developer.apple.com/account → Membership details → *Team ID* (10 characters).
6. On GitHub open the repository → **Settings → Secrets and variables → Actions → New repository secret** and add these five
   (name exactly as shown):

   | Secret name | Value |
   |---|---|
   | `MACOS_CERT_P12_BASE64` | the clipboard text from step 3 |
   | `MACOS_CERT_PASSWORD` | the password you chose in step 2 |
   | `APPLE_ID` | your Apple ID email |
   | `APPLE_TEAM_ID` | the Team ID from step 5 |
   | `APPLE_APP_PASSWORD` | the app-specific password from step 4 |

Never put these in the code or in a chat. Check a finished dmg on a Mac with
`spctl -a -t open --context context:primary-signature -v ursoSYNC-*.dmg`; it should say *accepted, source=Notarized Developer ID*.

## What your users will see

- **Mac** (signed and notarized): open the `.dmg`, drag ursoSYNC to Applications, done. If you released without the secrets: right-click ursoSYNC → **Open** → **Open**
  once (or run `xattr -dr com.apple.quarantine /Applications/ursoSYNC.app`).
- **Windows:** the installer is not code-signed, so SmartScreen shows "Windows protected your PC": click **More info → Run anyway**.
  A Windows code-signing certificate removes this warning.

## Good to know

- The Intel Mac build runs on a GitHub Intel runner (`macos-15-intel`). If GitHub retires that runner name, change it in `release.yml`.
- The Linux build is made on Ubuntu 22.04 so it also runs on newer distributions.
- The installed apps also contain the web page version: `ursoSYNC --web` (Linux/Mac Terminal) or `ursosync --web` after installing the `.deb`.
- The installed apps include their own Python; users do not install anything else.
- *Ask Claude* only works when running from source, so it is switched off in the installed apps.
- A Windows installed app still cannot be the *receiving* computer (see the README).
- Secure login on Windows needs `paramiko`; it is included in the Windows build.
