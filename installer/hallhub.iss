; Builds HallHubSetup.exe with Inno Setup 6. First run installer\build.ps1, then: iscc installer\hallhub.iss
#ifndef Version
  #define Version "1.0.0"
#endif
; iscc /DBits32 builds HallHubSetup-32bit.exe from build\files made by build.ps1 -Bits 32

[Setup]
AppId={{6B0E0E0B-3B55-4A0C-9C0B-4B1B7C1C7A10}
AppName=Hall Hub
AppVersion={#Version}
AppPublisher=Hall Hub
AppPublisherURL=https://github.com/TheShubhamPathania/hall-hub-windows
DefaultDirName=C:\hall-hub
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=no
DefaultGroupName=Hall Hub
PrivilegesRequired=admin
MinVersion=10.0.17763
#ifndef Bits32
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif
OutputDir=..\build
#ifdef Bits32
OutputBaseFilename=HallHubSetup-32bit
#else
OutputBaseFilename=HallHubSetup
#endif
SetupIconFile=hallhub.ico
UninstallDisplayIcon={app}\hallhub.ico
WizardStyle=modern
Compression=lzma2/normal
SolidCompression=no
CloseApplications=no
SetupLogging=yes
AlwaysRestart=yes
UsedUserAreasWarning=no

[Messages]
WelcomeLabel2=This sets up the voice assistant, music, security camera, dashboard and Wi-Fi hotspot on this laptop. No internet is needed.%n%nIt also changes a few Windows settings: the laptop stays awake with the lid closed, is renamed to "hallhub", shares your Music, Videos and Pictures folders with a password, and starts Hall Hub when you sign in.%n%nUse a laptop that's just for this. You can remove it later in Windows' "Apps" settings.

[Tasks]
Name: ssh; Description: "Terminal access from a Mac or phone (SSH). Needs internet; most people don't need it"; Flags: unchecked

[InstallDelete]
Type: filesandordirs; Name: "{app}\python"
; from the first version, which was set up with a command
Type: files; Name: "{userstartup}\Hall Hub.lnk"
Type: files; Name: "{app}\setup.ps1"

[Files]
Source: "..\build\files\*"; DestDir: "{app}"; Excludes: "\config.py,*.gguf"; Flags: recursesubdirs createallsubdirs ignoreversion
; the AI model is already as small as it gets
Source: "..\build\files\models\*.gguf"; DestDir: "{app}\models"; Flags: ignoreversion nocompression skipifsourcedoesntexist
Source: "..\build\files\config.py"; DestDir: "{app}"; Flags: onlyifdoesntexist

[Icons]
Name: "{commonstartup}\Hall Hub"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\run.py"""; WorkingDir: "{app}"; IconFilename: "{app}\hallhub.ico"
Name: "{commondesktop}\Hall Hub"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\run.py"" --open"; WorkingDir: "{app}"; IconFilename: "{app}\hallhub.ico"
Name: "{commondesktop}\Hall Hub Settings"; Filename: "{win}\explorer.exe"; Parameters: """http://127.0.0.1:8000/settings"""; IconFilename: "{app}\hallhub.ico"
Name: "{group}\Hall Hub"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\run.py"" --open"; WorkingDir: "{app}"; IconFilename: "{app}\hallhub.ico"
Name: "{group}\Hall Hub Settings"; Filename: "{win}\explorer.exe"; Parameters: """http://127.0.0.1:8000/settings"""; IconFilename: "{app}\hallhub.ico"
Name: "{group}\Stop Hall Hub"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\run.py"" --stop"; WorkingDir: "{app}"; IconFilename: "{app}\hallhub.ico"
Name: "{group}\Camera recordings"; Filename: "{app}\recordings"

[UninstallRun]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\run.py"" --stop"; WorkingDir: "{app}"; RunOnceId: "StopHub"; Flags: runhidden
#ifdef Bits32
; the 64-bit PowerShell when the 32-bit version is tried on 64-bit Windows (as GitHub does)
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove.ps1"""; RunOnceId: "Undo"; Flags: runhidden 64bit; Check: IsWin64
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove.ps1"""; RunOnceId: "Undo32"; Flags: runhidden; Check: not IsWin64
#else
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove.ps1"""; RunOnceId: "Undo"; Flags: runhidden
#endif

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\config.py"

[Code]
var
  Passwords: TOutputMsgMemoWizardPage;
  SignIn: TWizardPage;
  Configured: Boolean;

function PowerShell(const Arguments: String; var Code: Integer): Boolean;
#ifdef Bits32
var
  Redirected: Boolean;
begin
  { the 64-bit PowerShell when the 32-bit version is tried on 64-bit Windows (as GitHub does), the
    same way the 64-bit installer gets it: through System32 with the 32-bit redirection off }
  if IsWin64 then Redirected := EnableFsRedirection(False);
  try
    Result := Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass ' + Arguments, '', SW_HIDE, ewWaitUntilTerminated, Code);
  finally
    if IsWin64 then EnableFsRedirection(Redirected);
  end;
end;
#else
begin
  Result := Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass ' + Arguments, '', SW_HIDE, ewWaitUntilTerminated, Code);
end;
#endif

function InitializeSetup: Boolean;
var
  Code: Integer;
begin
  Result := True;
  { "Run as administrator" with someone else's account would set up the wrong person's folders }
  if PowerShell('-Command "$u = (Get-CimInstance Win32_ComputerSystem).UserName; if ($u -and $u -ne [Security.Principal.WindowsIdentity]::GetCurrent().Name) { exit 3 }"', Code) and (Code = 3) then
  begin
    SuppressibleMsgBox('Sign in to Windows with an administrator account, then open this installer again.', mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

procedure StopHub;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\python\pythonw.exe')) and FileExists(ExpandConstant('{app}\run.py')) then
  begin
    Exec(ExpandConstant('{app}\python\pythonw.exe'), ExpandConstant('"{app}\run.py" --stop'), ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(2000);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopHub;
  Result := '';
end;

procedure OpenSignIn(Sender: TObject);
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\netplwiz.exe'), '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

procedure InitializeWizard;
var
  Words: TNewStaticText;
  Button: TNewButton;
begin
  Passwords := CreateOutputMsgMemoPage(wpInstalling, 'Your passwords', 'Take a photo of this, or write it down.',
    'You need these on your phone and Mac. They are also in "Hall Hub Settings" on the desktop.', '');
  Passwords.RichEditViewer.Font.Name := 'Consolas';

  SignIn := CreateCustomPage(Passwords.ID, 'Start by itself', 'Let Windows sign in without asking for a password.');
  Words := TNewStaticText.Create(SignIn);
  Words.Parent := SignIn.Surface;
  Words.AutoSize := False;
  Words.WordWrap := True;
  Words.Width := SignIn.SurfaceWidth;
  Words.Height := ScaleY(150);
  Words.Caption := 'After a power cut, Hall Hub can only start once Windows has signed in.' + #13#10#13#10 +
    '1.  Click the button below.' + #13#10 +
    '2.  Click your name, then untick "Users must enter a user name and password".' + #13#10 +
    '3.  Click OK and type your Windows password twice (not the PIN).' + #13#10#13#10 +
    'Anyone who opens this laptop can then use it. If your account has no password, skip this.';
  Button := TNewButton.Create(SignIn);
  Button.Parent := SignIn.Surface;
  Button.Top := Words.Top + Words.Height + ScaleY(8);
  Button.Width := ScaleX(220);
  Button.Height := ScaleY(30);
  Button.Caption := 'Open sign-in settings';
  Button.OnClick := @OpenSignIn;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
  Arguments: String;
  Summary: AnsiString;
begin
  if CurStep <> ssPostInstall then Exit;
  WizardForm.StatusLabel.Caption := 'Setting up Windows: camera, hotspot, sharing. This can take a few minutes...';
  WizardForm.FilenameLabel.Caption := '';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  Arguments := '-File "' + ExpandConstant('{app}\configure.ps1') + '"';
  if WizardIsTaskSelected('ssh') then Arguments := Arguments + ' -Ssh';
  Configured := PowerShell(Arguments, Code) and (Code = 0);
  WizardForm.ProgressGauge.Style := npbstNormal;
  if Configured and LoadStringFromFile(ExpandConstant('{app}\data\summary.txt'), Summary) then
    Passwords.RichEditViewer.Lines.Text := String(Summary)
  else
  begin
    Passwords.RichEditViewer.Lines.Text := 'Something went wrong while setting up Windows.' + #13#10 + 'Details: ' + ExpandConstant('{app}\data\setup.log');
    SuppressibleMsgBox('Hall Hub was copied, but setting up Windows failed. Run this installer again. If it keeps failing, the details are in ' +
      ExpandConstant('{app}\data\setup.log'), mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and DirExists(ExpandConstant('{app}')) then
    if SuppressibleMsgBox('Also delete the camera recordings, to-do list and Hall Hub settings? Your songs and photos are kept either way.',
         mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(ExpandConstant('{app}'), True, True, True);
end;
