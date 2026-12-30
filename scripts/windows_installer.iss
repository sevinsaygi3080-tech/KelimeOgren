; KelimeOgren Windows installer (Inno Setup)

#ifndef MyAppVersion
#define MyAppVersion "0.0.0"
#endif
#ifndef MyAppExe
#define MyAppExe "kelimeogren.exe"
#endif
#ifndef MyAppSourceDir
#define MyAppSourceDir "."
#endif
#ifndef MyOutputBase
#define MyOutputBase "KelimeOgren-setup"
#endif

[Setup]
AppId={{A9D8E9D4-8F2B-4F7E-9C1A-2D3E4F5A6B7C}}
AppName=KelimeOgren
AppVersion={#MyAppVersion}
AppPublisher=Kelime Ogren Gelistirme Ekibi
DefaultDirName={autopf}\KelimeOgren
DefaultGroupName=KelimeOgren
DisableProgramGroupPage=yes
OutputBaseFilename={#MyOutputBase}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExe}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#MyAppSourceDir}\{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\KelimeOgren"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\KelimeOgren"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,KelimeOgren}"; Flags: nowait postinstall skipifsilent
