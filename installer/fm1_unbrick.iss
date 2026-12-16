; Inno Setup script for FM-1 Unbrick. Built by build.ps1.
#define AppName "FM-1 Unbrick"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6E1F3C2A-9B7D-4E55-A1C3-0F1B5A000001}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Swamp82
AppPublisherURL=https://github.com/Swamp82/FM1_BSR
DefaultDirName={localappdata}\Programs\FM-1 Unbrick
DefaultGroupName=FM-1 Unbrick
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=FM1-Unbrick-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\FM-1 Unbrick.exe
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\FM-1 Unbrick\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\FM-1 Unbrick"; Filename: "{app}\FM-1 Unbrick.exe"
Name: "{group}\Uninstall FM-1 Unbrick"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FM-1 Unbrick"; Filename: "{app}\FM-1 Unbrick.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FM-1 Unbrick.exe"; Description: "Start FM-1 Unbrick"; Flags: nowait postinstall skipifsilent
