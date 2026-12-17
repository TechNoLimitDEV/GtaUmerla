[Setup]
AppId=GtaUmerla.MiamiStudio
AppName=GtaUmerla
AppVersion={#StudioVersion}
AppPublisher=TechNoLimitDEV
AppPublisherURL=https://github.com/TechNoLimitDEV/GtaUmerla
DefaultDirName={localappdata}\Programs\GtaUmerla
DisableDirPage=no
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
OutputDir=dist
OutputBaseFilename=GtaUmerla
SetupIconFile=assets\GtaUmerla.ico
UninstallDisplayIcon={app}\GtaUmerla.exe
Compression=lzma2/fast
SolidCompression=no
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
[Files]
Source: "dist\GtaUmerla\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\GtaUmerla"; Filename: "{app}\GtaUmerla.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\GtaUmerla"; Filename: "{app}\GtaUmerla.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\GtaUmerla.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,GtaUmerla}"; Flags: nowait postinstall skipifsilent
