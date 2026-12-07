; Inno Setup recipe of mlb bureau: mlb-setup.exe from the folder dist\mlb made by PyInstaller.
; Build (from the root of the clone, after PyInstaller):
;   iscc /DAppVersion=0.3.0 desktop\windows\installer.iss      -> dist\mlb-setup.exe
;
; Installed for the current user only (no administrator rights needed), in
; %LOCALAPPDATA%\Programs\mlb, with an icon in the Start menu and an uninstaller.
; The data (%LOCALAPPDATA%\mlb: mlb.db, settings.json, packs.json, mlb.log) is kept at uninstall.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{43ABF2C6-DA6A-442C-A376-D77882597B4D}
AppName=MapleLeaf BMS (mlb)
AppVersion={#AppVersion}
AppVerName=MapleLeaf BMS {#AppVersion}
AppPublisher=qcda1
AppPublisherURL=https://github.com/qcda1/mlb
AppSupportURL=https://github.com/qcda1/mlb/issues
DefaultDirName={autopf}\mlb
DefaultGroupName=MapleLeaf BMS
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\..\dist
OutputBaseFilename=mlb-setup
SetupIconFile=..\mlb.ico
UninstallDisplayIcon={app}\mlb.exe
UninstallDisplayName=MapleLeaf BMS (mlb)
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; mlb must be closed before an update: Windows asks to close it
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\mlb\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; files of the previous version that a new one may not have
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\MapleLeaf BMS"; Filename: "{app}\mlb.exe"
Name: "{autodesktop}\MapleLeaf BMS"; Filename: "{app}\mlb.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\mlb.exe"; Description: "{cm:LaunchProgram,MapleLeaf BMS}"; Flags: nowait postinstall skipifsilent
