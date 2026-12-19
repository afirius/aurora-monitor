; АВРОРА — установщик Windows
; Сборка: build-installer.ps1 (Inno Setup 6)

#define MyAppName "АВРОРА"
#define MyAppVersion "0.5.22"
#define MyAppPublisher "Aurora Monitor"
#define MyAppURL "https://github.com/afirius/aurora-monitor"
#define MyAppExeName "AuroraMonitor.exe"

[Setup]
AppId={{44A7D075-5BA3-4E16-BB2F-191CC792EB85}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright=GPL-3.0-or-later
DefaultDirName={autopf}\Aurora Monitor
UsePreviousAppDir=no
DisableDirPage=no
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=dist
OutputBaseFilename=AuroraMonitor-Setup-{#MyAppVersion}
SetupIconFile=assets\aurora-icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
CloseApplicationsFilter=AuroraMonitor.exe
RestartApplications=no
SetupLogging=yes
LicenseFile=LICENSE
VersionInfoVersion=0.5.22.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} — установщик
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce
Name: "autostart"; Description: "Запускать АВРОРУ при входе в Windows"; GroupDescription: "Автозапуск:"; Flags: checkedonce

[Files]
Source: "dist\AuroraMonitor.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "vendor\LibreHardwareMonitor-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "vendor\PawnIO-LICENSE.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "vendor\PawnIO_setup.exe"; Flags: dontcopy

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\Удалить {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--disable-autostart"; Flags: runhidden waituntilterminated; RunOnceId: "DisableAutostart"
Filename: "schtasks.exe"; Parameters: "/Delete /TN ""AuroraMonitor"" /F"; Flags: runhidden; RunOnceId: "DeleteAuroraTask"

[Code]
function PawnIOInstalled(): Boolean;
begin
  Result := FileExists(ExpandConstant('{commonpf}\PawnIO\PawnIOLib.dll')) or
            FileExists(ExpandConstant('{commonpf32}\PawnIO\PawnIOLib.dll'));
end;

procedure StopOldMonitors();
var
  ResultCode: Integer;
begin
  if FileExists(ExpandConstant('{app}\{#MyAppExeName}')) then
    Exec(ExpandConstant('{app}\{#MyAppExeName}'), '--shutdown', '',
         SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopOldMonitors();
  Result := '';
end;

procedure InstallPawnIO();
var
  ResultCode: Integer;
begin
  if PawnIOInstalled() then
  begin
    Log('PawnIO уже установлен.');
    Exit;
  end;
  ExtractTemporaryFile('PawnIO_setup.exe');
  if Exec(ExpandConstant('{tmp}\PawnIO_setup.exe'), '-install -silent', '',
          SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0) then
    Log('PawnIO установлен.')
  else
  begin
    Log('PawnIO не установлен, код ' + IntToStr(ResultCode) + '.');
    if not WizardSilent() then
      MsgBox('Не удалось установить PawnIO. Датчики CPU и ОЗУ могут быть недоступны. ' +
             'Установите PawnIO вручную и запустите АВРОРУ от имени администратора.',
             mbInformation, MB_OK);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurStep = ssPostInstall then
  begin
    InstallPawnIO();
    if WizardIsTaskSelected('autostart') then
      Params := '--install-autostart'
    else
      Params := '--disable-autostart';
    if not Exec(ExpandConstant('{app}\{#MyAppExeName}'), Params,
                ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated,
                ResultCode) or (ResultCode <> 0) then
      if not WizardSilent() then
        MsgBox('Не удалось настроить автозапуск. Включите или выключите его в настройках АВРОРЫ.',
               mbInformation, MB_OK);
  end;
end;
