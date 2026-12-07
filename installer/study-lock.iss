; Study Lock — Inno Setup installer
#define MyAppName "Study Lock"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Study Lock"
#define MyAppURL "https://github.com/MoeinSp/study-lock"
#define MyAppExeName "StudyLock.exe"
#define MyAppId "StudyLock-MoeinSp-8F3A2C1D"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\StudyLock
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=..\LICENSE
InfoBeforeFile=welcome-fa.txt
InfoAfterFile=finish-fa.txt
OutputDir=..\dist
OutputBaseFilename=StudyLock-Setup-{#MyAppVersion}
SetupIconFile=assets\studylock.ico
UninstallDisplayIcon={app}\studylock.ico
UninstallDisplayName={#MyAppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=120
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=no
DisableReadyPage=no
DisableDirPage=no
UsePreviousAppDir=yes
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
ShowLanguageDialog=no
DisableWelcomePage=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce
Name: "quicklaunchicon"; Description: "Create a &Start Menu pin shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked
Name: "autostart"; Description: "Start Study Lock when Windows starts (optional)"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
; Full portable build output
Source: "..\dist\StudyLock\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Marker so the app stores data in LocalAppData
Source: "installed.flag"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\studylock.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\studylock.ico"; Comment: "Focus lock for studying"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\studylock.ico"; Tasks: desktopicon; Comment: "Study Lock"
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Registry]
; Uninstall metadata extras
Root: HKCU; Subkey: "Software\StudyLock"; ValueType: string; ValueName: "InstallPath"; ValueData: "{app}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\StudyLock"; ValueType: string; ValueName: "Version"; ValueData: "{#MyAppVersion}"
; Optional autostart
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "StudyLock"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Study Lock now"; Flags: nowait postinstall skipifsilent shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
; Keep user study data in LocalAppData by default (do not wipe progress)
