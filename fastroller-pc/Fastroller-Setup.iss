; Fastroller Windows Installer (Inno Setup 6)
; Bundles: Fastroller.exe + modern ADB + ViGEmBusSetup_x64.msi + Fastroller.apk

#define MyAppName "Fastroller"
#define MyAppVersion "5.4.0"
#define MyAppPublisher "Fastroller (based on DroidPad by William Shackleton)"
#define MyAppExeName "Fastroller.exe"
#define RootDir "c:\Users\hirth\Downloads\DroidPad"
#define PcDir "c:\Users\hirth\Downloads\DroidPad\Fastroller\fastroller-pc"
#define ViGEmMsi "C:\Users\hirth\AppData\Roaming\Python\Python315\site-packages\vgamepad\win\vigem\install\x64\ViGEmBusSetup_x64.msi"

[Setup]
AppId={{8D6E4A72-6A2D-4C8E-9C1B-FASTROLLER300}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir={#RootDir}
OutputBaseFilename=Fastroller-Setup
SetupIconFile={#PcDir}\fastroller.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "installvigem"; Description: "Install ViGEmBus virtual Xbox 360 controller driver (required for gaming)"; GroupDescription: "Controller Driver:"; Flags: checkedonce

[Files]
Source: "{#RootDir}\Fastroller.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PcDir}\fastroller.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PcDir}\websockets-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PcDir}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PcDir}\adb\*"; DestDir: "{app}\adb"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PcDir}\unitycapture\*"; DestDir: "{app}\unitycapture"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#RootDir}\Fastroller.apk"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ViGEmMsi}"; DestDir: "{tmp}"; Flags: deleteafterinstall; Tasks: installvigem

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\fastroller.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\fastroller.ico"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName} - Android APK Folder"; Filename: "{app}"

[Run]
; Install ViGEmBus driver on interactive double-click installs (skipped when silent so WinGet installs ViGEm.ViGEmBus cleanly without UAC hang)
Filename: "msiexec.exe"; Parameters: "/i ""{tmp}\ViGEmBusSetup_x64.msi"" /passive /norestart"; StatusMsg: "Installing ViGEmBus virtual Xbox 360 controller driver..."; Flags: waituntilterminated runascurrentuser shellexec skipifdoesntexist skipifsilent; Tasks: installvigem; Check: ShouldInstallViGEm
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
function ShouldInstallViGEm(): Boolean;
begin
  { Check standard ViGEmBus uninstall key / service; install if missing }
  Result := not RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  { Gracefully stop ADB daemon so silent upgrades via WinGet never hit Exit Code 5 }
  if FileExists(ExpandConstant('{app}\adb\adb.exe')) then
    Exec(ExpandConstant('{app}\adb\adb.exe'), 'kill-server', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /IM Fastroller.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /IM adb.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(400);
end;
