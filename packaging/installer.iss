#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define ProjectRoot SourcePath + "\.."

[Setup]
AppId={{8748EF5D-6B73-49EB-A00D-0F2386EBB706}
AppName=幻灯模具 SlideMold
AppVersion={#AppVersion}
AppPublisher=SlideMold
DefaultDirName={localappdata}\Programs\SlideMold
DefaultGroupName=幻灯模具
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#ProjectRoot}\release
OutputBaseFilename=SlideMold-{#AppVersion}-Setup-x64
SetupIconFile={#ProjectRoot}\assets\slidemold.ico
UninstallDisplayIcon={app}\SlideMold.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
SetupLogging=no

[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
chinesesimp.DesktopShortcut=创建桌面快捷方式
chinesesimp.Shortcuts=快捷方式：
chinesesimp.LaunchProgram=启动幻灯模具
english.DesktopShortcut=Create a desktop shortcut
english.Shortcuts=Shortcuts:
english.LaunchProgram=Launch SlideMold

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; GroupDescription: "{cm:Shortcuts}"; Flags: unchecked

[Files]
Source: "{#ProjectRoot}\dist\SlideMold\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#ProjectRoot}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ProjectRoot}\PRIVACY.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\幻灯模具"; Filename: "{app}\SlideMold.exe"
Name: "{autodesktop}\幻灯模具"; Filename: "{app}\SlideMold.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SlideMold.exe"; Description: "{cm:LaunchProgram}"; Flags: nowait postinstall skipifsilent

; The template library lives outside {app}. Uninstall removes the program and
; shortcuts while retaining the user's templates in the local application data.
