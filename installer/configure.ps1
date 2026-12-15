# Sets Windows up for Hall Hub. HallHubSetup.exe runs this as administrator, hidden, after copying
# the files; what it did is in data\setup.log. Running the installer again is safe.
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.
param([switch]$Ssh)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Dir = 'C:\hall-hub'
$Me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$Warnings = New-Object System.Collections.ArrayList
New-Item -ItemType Directory -Force "$Dir\data" | Out-Null
Start-Transcript "$Dir\data\setup.log" | Out-Null
trap { Write-Host "FAILED: $_ $($_.InvocationInfo.PositionMessage)"; Stop-Transcript | Out-Null; exit 1 }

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
    try { $value = & "$Dir\python\python.exe" -X utf8 -c "import config, settings; print(config.$name)" } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw 'config.py has a mistake in it (see the message above). Fix it, then run the installer again.' }
    "$value".Trim()
}

# ---------- files ----------
Step 'Files'
# You can change everything in here; the passwords are only for you and administrators
Run icacls.exe $Dir /grant "${Me}:(OI)(CI)M" /Q
Run icacls.exe "$Dir\data" /inheritance:r /grant:r "${Me}:(OI)(CI)F" '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' /Q
$runtime = "$Dir\vc_redist.x64.exe"
$code = (Start-Process $runtime -ArgumentList '/install', '/quiet', '/norestart' -Wait -PassThru).ExitCode
if ($code -notin 0, 1638, 3010) { throw "Installing the Visual C++ runtime failed with code $code" }
Remove-Item $runtime -ErrorAction SilentlyContinue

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

if ($Ssh) {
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
}

Step 'Firewall'
Optional 'Firewall' {
    Remove-NetFirewallRule -Group 'Hall Hub' -ErrorAction SilentlyContinue
    foreach ($rule in @(8000, 'dashboard'), @(8081, 'camera'), @(445, 'file sharing'), @(22, 'terminal')) {
        if ($rule[0] -eq 22 -and -not $Ssh) { continue }
        New-NetFirewallRule -DisplayName "Hall Hub $($rule[1])" -Group 'Hall Hub' -Direction Inbound -Action Allow `
            -Protocol TCP -LocalPort $rule[0] -RemoteAddress LocalSubnet -Profile Any | Out-Null
    }
}

# ---------- start with Windows ----------
Step 'Sign-in and name'
Optional 'Showing the sign-in checkbox in netplwiz' {
    $key = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\PasswordLess\Device'
    if (-not (Test-Path $key)) { New-Item $key -Force | Out-Null }
    Set-ItemProperty $key DevicePasswordLessBuildVersion 0 -Type DWord
}
$name = $env:COMPUTERNAME
if ($name -ne 'hallhub') {
    Optional 'Naming the laptop' {
        Rename-Computer -NewName 'hallhub' -Force -WarningAction SilentlyContinue
        $script:name = 'hallhub'
    }
}
$name = $name.ToLower()

$summary = @"
Wi-Fi hotspot:  $hotspotName
     password:  $hotspotPassword

Files:          smb://${name}.local
         user:  $shareUser
     password:  $sharePassword

Live camera:    http://${name}.local:8081
         user:  hall
     password:  $cameraPassword

Dashboard:      http://${name}.local:8000
"@
if ($Warnings.Count) { $summary += "`r`n`r`nThese parts didn't work:`r`n" + (($Warnings | ForEach-Object { "- $_" }) -join "`r`n") }
[IO.File]::WriteAllText("$Dir\data\summary.txt", ($summary -replace "`r?`n", "`r`n"))
Remove-Item "$Dir\data\passwords.txt" -ErrorAction SilentlyContinue
Write-Host 'Finished.'
Stop-Transcript | Out-Null
exit 0
