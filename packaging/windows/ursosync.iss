; Inno Setup script: builds ursoSYNC-<version>-windows-setup.exe from the PyInstaller folder dist\ursoSYNC
; Run:  iscc /DAppVersion=0.4.0 packaging\windows\ursosync.iss   (the release workflow does this)
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6B0F2D1C-5C0B-4D8E-9A52-0C5E3D0A7B11}
AppName=ursoSYNC
AppVersion={#AppVersion}
AppPublisher=Ursus (@ursomics)
DefaultDirName={autopf}\ursoSYNC
DefaultGroupName=ursoSYNC
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\ursoSYNC.exe
OutputDir=..\..\dist-installers
OutputBaseFilename=ursoSYNC-{#AppVersion}-windows-setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
LicenseFile=..\..\LICENSE
SetupIconFile=..\icons\ursosync.ico

[Files]
Source: "..\..\dist\ursoSYNC\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ursoSYNC"; Filename: "{app}\ursoSYNC.exe"
Name: "{autodesktop}\ursoSYNC"; Filename: "{app}\ursoSYNC.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\ursoSYNC.exe"; Description: "Start ursoSYNC"; Flags: nowait postinstall skipifsilent
