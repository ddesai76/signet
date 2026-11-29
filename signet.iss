; signet.iss:     WINDOWS INSTALLER FOR SIGNET (INNO SETUP 6 OR 7)
; AUTHOR:         DANIEL DESAI
; UPDATED:        2026-11-29
; VERSION:        26.b.0.1.8.3
;
; Built by build.ps1 -Installer from the standalone build. Installs signet.exe and its libraries for this user
; (or, if chosen, all users) and puts the folder on PATH; uninstalling takes it off again.
; iscc /DVersion=<VERSION> /DNumVersion=<a.b.c.d> /DSource=<dist\...\signet> signet.iss

#ifndef Source
  #error Source (the standalone build's signet folder) is not defined
#endif

[Setup]
AppId={{0CD32227-1EB3-421C-B32E-671F1C0E9CEF}
AppName=Signet
AppVersion={#Version}
AppVerName=Signet {#Version}
VersionInfoVersion={#NumVersion}
AppPublisher=Daniel Desai
AppPublisherURL=https://github.com/ddesai76/signet
DefaultDirName={autopf}\Signet
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
ChangesEnvironment=yes
LicenseFile={#Source}\..\LICENSE
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=signet-{#Version}-windows-x86_64-setup
UninstallDisplayIcon={app}\signet.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Registry]
Root: HKA; Subkey: "{code:EnvKey}"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NotOnPath

[Code]
function EnvKey(Param: String): String;
begin
  if IsAdminInstallMode then
    Result := 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
  else
    Result := 'Environment';
end;

function NotOnPath: Boolean;
var
  P: String;
begin
  if not RegQueryStringValue(HKA, EnvKey(''), 'Path', P) then
    Result := True
  else
    Result := Pos(';' + Uppercase(ExpandConstant('{app}')) + ';', ';' + Uppercase(P) + ';') = 0;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  P: String;
begin
  if (CurUninstallStep = usPostUninstall) and RegQueryStringValue(HKA, EnvKey(''), 'Path', P) then
  begin
    P := ';' + P + ';';
    StringChangeEx(P, ';' + ExpandConstant('{app}') + ';', ';', True);
    while (Length(P) > 0) and (P[1] = ';') do Delete(P, 1, 1);
    while (Length(P) > 0) and (P[Length(P)] = ';') do Delete(P, Length(P), 1);
    RegWriteExpandStringValue(HKA, EnvKey(''), 'Path', P);
  end;
end;
