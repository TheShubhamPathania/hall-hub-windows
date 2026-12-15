# Hall Hub installer for Windows 10 (64-bit). In PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Safe to run again: it keeps your settings, passwords, songs and recordings.
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.
param(
    [string]$ForUser = '',            # set by the script itself when it asks for administrator rights
    [string]$ComputerName = 'hallhub' # '' keeps the laptop's current name
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Src = $PSScriptRoot
$Dir = 'C:\hall-hub'
$Me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$Warnings = New-Object System.Collections.ArrayList

# ---------- administrator rights ----------
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
    Write-Host 'Setup needs administrator rights. Click Yes in the window that appears.'
    $again = "-NoProfile -NoExit -ExecutionPolicy Bypass -File `"$PSCommandPath`" -ForUser `"$Me`" -ComputerName `"$ComputerName`""
    Start-Process powershell -Verb RunAs -ArgumentList $again
    exit
}
if ($ForUser -and $ForUser -ne $Me) {
    Write-Host "You are signed in as $ForUser, but the administrator is $Me." -ForegroundColor Red
    Write-Host 'Sign in to Windows with an administrator account, then run setup again.'
    exit 1
}
if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Build -lt 17763) {
    Write-Host 'This needs 64-bit Windows 10, version 1809 or newer. Run Windows Update first.' -ForegroundColor Red
    exit 1
}
if (-not [Environment]::Is64BitProcess) {
    Write-Host 'Open the normal "Windows PowerShell", not "Windows PowerShell (x86)", and run setup again.' -ForegroundColor Red
    exit 1
}

# ---------- helpers ----------
function Step($text) { Write-Host "`n== $text ==" -ForegroundColor Cyan }

function Run {    # run a program and stop if it fails
    $program, $arguments = $args
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed with code $LASTEXITCODE" }
}

function Optional($what, [scriptblock]$work) {    # a part the rest can live without
    try { & $work }
    catch {
        $null = $Warnings.Add("${what}: $($_.Exception.Message)")
        Write-Host "WARNING: $what didn't work: $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

function Download($url, $file, $sha256 = '') {
    Write-Host "Downloading $(Split-Path $file -Leaf)"
    $part = "$file.part"
    Run curl.exe --fail --location --retry 5 --retry-delay 3 --silent --show-error --output $part $url
    if ($sha256 -and (Get-FileHash $part -Algorithm SHA256).Hash -ne $sha256) {
        Remove-Item $part
        throw "The download of $url is damaged. Run setup again."
    }
    Move-Item $part $file -Force
}

function New-Password($length) {
    # no look-alikes such as l/1 and O/0; always has a capital, a small letter and a digit
    $letters = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    do {
        $bytes = New-Object byte[] $length
        $random.GetBytes($bytes)
        $password = -join ($bytes | ForEach-Object { $letters[$_ % $letters.Length] })
    } until ($password -cmatch '[a-z]' -and $password -cmatch '[A-Z]' -and $password -match '\d')
    $password
}

function Saved-Password($name, $length) {
    $file = "$Dir\data\$name-password.txt"
    if (-not (Test-Path $file)) { [IO.File]::WriteAllText($file, (New-Password $length)) }
    (Get-Content $file -Raw).Trim()
}

function Setting($name) {    # a value from config.py
    Push-Location $Dir
    try { $value = & "$Dir\python\python.exe" -X utf8 -c "import config; print(config.$name)" } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw 'config.py has a mistake in it (see the message above). Fix it, then run setup again.' }
    "$value".Trim()
}

# ---------- files ----------
Step 'Copying Hall Hub to C:\hall-hub'
if (Test-Path "$Dir\python\python.exe") {
    Start-Process "$Dir\python\python.exe" -ArgumentList "`"$Dir\run.py`"", '--stop' -WorkingDirectory $Dir -WindowStyle Hidden -Wait
    Start-Sleep 2
}
New-Item -ItemType Directory -Force $Dir, "$Dir\data", "$Dir\static" | Out-Null
if ($Src -ne $Dir) {
    foreach ($file in 'hub.py', 'hindi.py', 'winsys.py', 'camera.py', 'run.py', 'hotspot.ps1', 'setup.ps1', 'requirements.txt', 'restart.bat', 'stop.bat', 'README.md', 'static\index.html') {
        Copy-Item "$Src\$file" "$Dir\$file" -Force
    }
    if (-not (Test-Path "$Dir\config.py")) { Copy-Item "$Src\config.py" "$Dir\config.py" }
    elseif ((Get-FileHash "$Src\config.py").Hash -ne (Get-FileHash "$Dir\config.py").Hash) {
        Copy-Item "$Src\config.py" "$Dir\config-new.py" -Force
        Write-Host 'Kept your config.py. The newest default settings are in config-new.py, to compare.'
    }
}
# You can change everything in here; the passwords are only for you and administrators
Run icacls.exe $Dir /grant "${Me}:(OI)(CI)M" /Q
Run icacls.exe "$Dir\data" /inheritance:r /grant:r "${Me}:(OI)(CI)F" '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' /Q

# ---------- programs ----------
Step 'Installing Python and the music player (inside C:\hall-hub)'
$runtime = "$env:TEMP\vc_redist.x64.exe"
Download 'https://aka.ms/vs/17/release/vc_redist.x64.exe' $runtime
if ((Get-AuthenticodeSignature $runtime).Status -ne 'Valid') { throw 'The Visual C++ download is damaged. Run setup again.' }
$code = (Start-Process $runtime -ArgumentList '/install', '/quiet', '/norestart' -Wait -PassThru).ExitCode
if ($code -notin 0, 1638, 3010) { throw "Installing the Visual C++ runtime failed with code $code" }
Remove-Item $runtime -ErrorAction SilentlyContinue

if (-not (Test-Path "$Dir\python\python.exe")) {
    $zip = "$env:TEMP\hallhub-python.zip"
    Download 'https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg' $zip '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8'
    $unpacked = "$env:TEMP\hallhub-python"
    Remove-Item $unpacked -Recurse -Force -ErrorAction SilentlyContinue
    Expand-Archive $zip $unpacked
    Remove-Item "$Dir\python" -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item "$unpacked\tools" "$Dir\python" -Recurse
    Remove-Item $zip, $unpacked -Recurse -Force
}
if (-not (Test-Path "$Dir\mpv\mpv.exe")) {
    $zip = "$env:TEMP\hallhub-mpv.zip"
    Download 'https://github.com/mpv-player/mpv/releases/download/v0.42.0/mpv-v0.42.0-x86_64-w64-mingw32-full.zip' $zip 'c7d4ff6a67dd33659f71d81efa56335fea2213c7522fd67235f3abf0d9ea1dbd'
    Expand-Archive $zip "$Dir\mpv" -Force
    Remove-Item $zip
}

Step 'Installing Python packages'
$python = "$Dir\python\python.exe"
Run $python -m pip install --disable-pip-version-check --no-warn-script-location -r "$Dir\requirements.txt"
# openwakeword is only for a custom wake phrase model; its own list asks for packages that aren't needed
Run $python -m pip install --disable-pip-version-check --no-warn-script-location --no-deps openwakeword==0.6.0

# ---------- speech ----------
Step 'Downloading speech models'
foreach ($model in 'vosk-model-small-en-in-0.4', 'vosk-model-small-hi-0.22') {
    if (-not (Test-Path "$Dir\$model")) {
        $zip = "$env:TEMP\$model.zip"
        Download "https://alphacephei.com/vosk/models/$model.zip" $zip
        $unpacked = "$env:TEMP\hallhub-model"
        Remove-Item $unpacked -Recurse -Force -ErrorAction SilentlyContinue
        Expand-Archive $zip $unpacked
        Copy-Item "$unpacked\$model" "$Dir\$model" -Recurse
        Remove-Item $zip, $unpacked -Recurse -Force
    }
}
$voices = 'https://huggingface.co/rhasspy/piper-voices/resolve/main'
$hindi = Setting 'HINDI_VOICE'
$speaker = $hindi.Split('-')[1]
foreach ($ending in '', '.json') {
    if (-not (Test-Path "$Dir\en_US-lessac-medium.onnx$ending")) {
        Download "$voices/en/en_US/lessac/medium/en_US-lessac-medium.onnx$ending" "$Dir\en_US-lessac-medium.onnx$ending"
    }
    if (-not (Test-Path "$Dir\$hindi$ending")) {
        Download "$voices/hi/hi_IN/$speaker/medium/$hindi$ending" "$Dir\$hindi$ending"
    }
}

# ---------- laptop settings ----------
Step 'Camera and microphone'
$cameraPassword = Saved-Password 'camera' 12
$recordings = Setting 'RECORDINGS_DIR'
New-Item -ItemType Directory -Force $recordings | Out-Null
Optional 'Allowing the camera and microphone' {
    foreach ($device in 'microphone', 'webcam') {
        foreach ($key in "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\$device",
                         "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\$device",
                         "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\$device\NonPackaged") {
            if (-not (Test-Path $key)) { New-Item $key -Force | Out-Null }
            Set-ItemProperty $key Value 'Allow'
        }
    }
}

Step 'Keeping the laptop awake, also with the lid closed'
Optional 'Power settings' {
    foreach ($timeout in 'standby-timeout-ac', 'standby-timeout-dc', 'hibernate-timeout-ac', 'hibernate-timeout-dc', 'monitor-timeout-ac', 'monitor-timeout-dc') {
        & powercfg.exe /change $timeout 0
    }
    foreach ($when in '/setacvalueindex', '/setdcvalueindex') {
        & powercfg.exe $when SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
        & powercfg.exe $when SCHEME_CURRENT SUB_NONE CONSOLELOCK 0
    }
    & powercfg.exe /setactive SCHEME_CURRENT
    Set-ItemProperty 'HKCU:\Control Panel\Desktop' ScreenSaveActive '0'
}

# ---------- hotspot ----------
Step 'Wi-Fi hotspot'
$hotspotName = Setting 'HOTSPOT_NAME'
$hotspotPassword = Saved-Password 'hotspot' 10
if ($hotspotPassword.Length -lt 8) { throw 'The hotspot password in data\hotspot-password.txt needs 8 characters or more.' }
if ($hotspotName) {
    Optional 'Keeping the hotspot on when nobody is connected' {
        $key = 'HKLM:\SYSTEM\CurrentControlSet\Services\icssvc\Settings'
        if (-not (Test-Path $key)) { New-Item $key -Force | Out-Null }
        Set-ItemProperty $key PeerlessTimeoutEnabled 0 -Type DWord
    }
    if (-not (Get-NetAdapter -Physical | Where-Object { $_.NdisPhysicalMedium -in 1, 9 })) {
        $null = $Warnings.Add('No Wi-Fi card found, so the hotspot cannot start.')
    }
    # Windows only starts a hotspot when it has a network to share. With no internet there is
    # none, so add Microsoft's "loopback" adapter: a pretend network card that is always on.
    Optional 'Hotspot without internet (loopback adapter)' {
        $find = { Get-NetAdapter -IncludeHidden | Where-Object { $_.InterfaceDescription -like '*Loopback Adapter*' } | Select-Object -First 1 }
        $adapter = & $find
        if (-not $adapter) {
            Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
public static class HallHubDevice {
    [StructLayout(LayoutKind.Sequential)] struct DevInfo { public int Size; public Guid Class; public int Inst; public IntPtr Reserved; }
    [DllImport("setupapi.dll", SetLastError = true)] static extern IntPtr SetupDiCreateDeviceInfoList(ref Guid cls, IntPtr parent);
    [DllImport("setupapi.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool SetupDiCreateDeviceInfoW(IntPtr set, string name, ref Guid cls, string description, IntPtr parent, int flags, ref DevInfo info);
    [DllImport("setupapi.dll", SetLastError = true)] static extern bool SetupDiSetDeviceRegistryPropertyW(IntPtr set, ref DevInfo info, int property, byte[] data, int size);
    [DllImport("setupapi.dll", SetLastError = true)] static extern bool SetupDiCallClassInstaller(int function, IntPtr set, ref DevInfo info);
    [DllImport("setupapi.dll")] static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
    [DllImport("newdev.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool UpdateDriverForPlugAndPlayDevicesW(IntPtr parent, string id, string inf, int flags, out bool reboot);
    static void Check(bool ok) { if (!ok) throw new Win32Exception(Marshal.GetLastWin32Error()); }
    public static void Add(string id, string inf) {
        Guid net = new Guid("4d36e972-e325-11ce-bfc1-08002be10318");
        IntPtr set = SetupDiCreateDeviceInfoList(ref net, IntPtr.Zero);
        Check(set != new IntPtr(-1));
        try {
            DevInfo info = new DevInfo();
            info.Size = Marshal.SizeOf(typeof(DevInfo));
            Check(SetupDiCreateDeviceInfoW(set, "Net", ref net, null, IntPtr.Zero, 1, ref info));
            byte[] ids = Encoding.Unicode.GetBytes(id + "\0\0");
            Check(SetupDiSetDeviceRegistryPropertyW(set, ref info, 1, ids, ids.Length));
            Check(SetupDiCallClassInstaller(0x19, set, ref info));
            bool reboot;
            if (!UpdateDriverForPlugAndPlayDevicesW(IntPtr.Zero, id, inf, 1, out reboot)) {
                int error = Marshal.GetLastWin32Error();
                SetupDiCallClassInstaller(5, set, ref info);
                throw new Win32Exception(error);
            }
        } finally { SetupDiDestroyDeviceInfoList(set); }
    }
}
'@
            [HallHubDevice]::Add('*msloop', "$env:windir\INF\netloop.inf")
            for ($i = 0; $i -lt 20 -and -not $adapter; $i++) { Start-Sleep 1; $adapter = & $find }
            if (-not $adapter) { throw 'the adapter did not appear' }
        }
        if ($adapter.Name -ne 'Hall Hub loopback') { Rename-NetAdapter -InputObject $adapter -NewName 'Hall Hub loopback' }
        # a fixed address that leads nowhere, and last in line, so it never gets in the way of real internet
        if (-not (Get-NetIPAddress -InterfaceIndex $adapter.ifIndex -IPAddress 10.99.99.1 -ErrorAction SilentlyContinue)) {
            New-NetIPAddress -InterfaceIndex $adapter.ifIndex -IPAddress 10.99.99.1 -PrefixLength 24 | Out-Null
        }
        Set-NetIPInterface -InterfaceIndex $adapter.ifIndex -InterfaceMetric 9000
    }
}

# ---------- file sharing ----------
Step 'File sharing (Finder on a Mac, Files app on an iPhone)'
# A separate Windows account that can only open the shared folders. Your own sign-in (often a
# PIN or a Microsoft account, which don't work for file sharing) is never needed.
$shareUser = 'hallfiles'
$sharePassword = Saved-Password 'files' 10
Optional 'File sharing' {
    $secure = ConvertTo-SecureString $sharePassword -AsPlainText -Force
    if (Get-LocalUser $shareUser -ErrorAction SilentlyContinue) { Set-LocalUser $shareUser -Password $secure -PasswordNeverExpires $true }
    else { New-LocalUser $shareUser -Password $secure -PasswordNeverExpires -UserMayNotChangePassword -Description 'Hall Hub file sharing only' | Out-Null }
    $hide = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\SpecialAccounts\UserList'
    if (-not (Test-Path $hide)) { New-Item $hide -Force | Out-Null }
    Set-ItemProperty $hide $shareUser 0 -Type DWord     # not shown on the sign-in screen

    $shares = @(
        @{ Name = 'Music'; Path = (Setting 'MUSIC_DIR'); Write = $true },
        @{ Name = 'Pictures'; Path = (Setting 'GALLERY_DIR'); Write = $true },
        @{ Name = 'Camera recordings'; Path = $recordings; Write = $false })
    foreach ($share in $shares) {
        New-Item -ItemType Directory -Force $share.Path | Out-Null
        $old = Get-SmbShare $share.Name -ErrorAction SilentlyContinue
        if ($old -and $old.Description -ne 'Hall Hub') {
            $null = $Warnings.Add("You already share a folder called '$($share.Name)', so it was left as it is.")
            continue
        }
        if ($old) { Remove-SmbShare $share.Name -Force }
        $access = if ($share.Write) { 'FullAccess' } else { 'ReadAccess' }
        $options = @{ Name = $share.Name; Path = $share.Path; Description = 'Hall Hub'; $access = $shareUser }
        New-SmbShare @options | Out-Null
        $rights = if ($share.Write) { 'M' } else { 'RX' }
        Run icacls.exe $share.Path /grant "${shareUser}:(OI)(CI)$rights" /C /Q
    }
}

Step 'Terminal from your Mac or phone (SSH)'
Optional 'SSH' {
    if (-not (Get-Service sshd -ErrorAction SilentlyContinue)) {
        Add-WindowsCapability -Online -Name 'OpenSSH.Server~~~~0.0.1.0' | Out-Null
    }
    Set-Service sshd -StartupType Automatic
    Start-Service sshd
    $sshConfig = "$env:ProgramData\ssh\sshd_config"
    $lines = [IO.File]::ReadAllText($sshConfig)
    if ($lines -notmatch "(?m)^DenyUsers $shareUser") {
        [IO.File]::WriteAllText($sshConfig, "DenyUsers $shareUser`r`n$lines")
        Restart-Service sshd
    }
}

Step 'Firewall'
Optional 'Firewall' {
    Remove-NetFirewallRule -Group 'Hall Hub' -ErrorAction SilentlyContinue
    foreach ($rule in @(8000, 'dashboard'), @(8081, 'camera'), @(445, 'file sharing'), @(22, 'terminal')) {
        New-NetFirewallRule -DisplayName "Hall Hub $($rule[1])" -Group 'Hall Hub' -Direction Inbound -Action Allow `
            -Protocol TCP -LocalPort $rule[0] -RemoteAddress LocalSubnet -Profile Any | Out-Null
    }
}

# ---------- start with Windows ----------
Step 'Starting by itself after sign-in'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Startup'))\Hall Hub.lnk")
$link.TargetPath = "$Dir\python\pythonw.exe"
$link.Arguments = "`"$Dir\run.py`""
$link.WorkingDirectory = $Dir
$link.Save()
Optional 'Showing the sign-in checkbox in netplwiz' {
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\PasswordLess\Device'
    if (-not (Test-Path $key)) { New-Item $key -Force | Out-Null }
    Set-ItemProperty $key DevicePasswordLessBuildVersion 0 -Type DWord
}
$name = $env:COMPUTERNAME
if ($ComputerName -and $name -ne $ComputerName) {
    Optional 'Naming the laptop' {
        Rename-Computer -NewName $ComputerName -Force -WarningAction SilentlyContinue
        $script:name = $ComputerName
    }
}
$name = $name.ToLower()

$summary = @"
Wi-Fi hotspot:  $hotspotName    password: $hotspotPassword
Dashboard:      http://${name}.local:8000    (or http://192.168.137.1:8000)
Camera:         http://${name}.local:8081    user: hall    password: $cameraPassword
Files:          smb://${name}.local    user: $shareUser    password: $sharePassword
"@
[IO.File]::WriteAllText("$Dir\data\passwords.txt", $summary)
Write-Host "`nSetup finished. After the restart:`n" -ForegroundColor Green
Write-Host $summary
Write-Host "`nWrite these down. They are also saved in $Dir\data\passwords.txt"
if ($Warnings.Count) {
    Write-Host "`nThese parts need a look (see Troubleshooting in README.md):" -ForegroundColor Yellow
    $Warnings | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
}
Write-Host "`nNext: make Windows sign in by itself (README.md, step 4), then restart the laptop."
