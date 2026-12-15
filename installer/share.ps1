# Shares the Music, Videos, Pictures and recordings folders with the "hallfiles" account.
# The installer runs this, and run.py does after another folder is picked in Hall Hub Settings
# (Windows then asks for permission). Keep this file plain ASCII.
$ErrorActionPreference = 'Stop'
$Dir = 'C:\hall-hub'
$shareUser = 'hallfiles'

# As JSON with \u codes, so folder names in Hindi and other scripts come through
Push-Location $Dir
try { $json = & "$Dir\python\python.exe" -X utf8 -c "import json, config, settings; print(json.dumps([config.MUSIC_DIR, config.VIDEO_DIR, config.GALLERY_DIR, config.RECORDINGS_DIR]))" } finally { Pop-Location }
if ($LASTEXITCODE -ne 0) { throw 'could not read the folders from the settings' }
$folders = $json | ConvertFrom-Json

$password = ConvertTo-SecureString (Get-Content "$Dir\data\files-password.txt" -Raw).Trim() -AsPlainText -Force
if (Get-LocalUser $shareUser -ErrorAction SilentlyContinue) { Set-LocalUser $shareUser -Password $password -PasswordNeverExpires $true }
else { New-LocalUser $shareUser -Password $password -PasswordNeverExpires -UserMayNotChangePassword -Description 'Hall Hub file sharing only' | Out-Null }
$hide = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\SpecialAccounts\UserList'
if (-not (Test-Path $hide)) { New-Item $hide -Force | Out-Null }
Set-ItemProperty $hide $shareUser 0 -Type DWord     # not shown on the sign-in screen

# Folders that stop being shared lose the extra access too
Get-SmbShare | Where-Object { $_.Description -eq 'Hall Hub' -and $_.Path -notin $folders } | ForEach-Object {
    if (Test-Path -LiteralPath $_.Path) { & icacls.exe $_.Path /remove $shareUser /C /Q | Out-Null }
}

$problems = @()
$shares = @(
    @{ Name = 'Music'; Path = $folders[0]; Rights = 'M' },
    @{ Name = 'Videos'; Path = $folders[1]; Rights = 'M' },
    @{ Name = 'Pictures'; Path = $folders[2]; Rights = 'M' },
    @{ Name = 'Camera recordings'; Path = $folders[3]; Rights = 'RX' })
foreach ($share in $shares) {
    try {
        if (-not (Test-Path -LiteralPath $share.Path)) { New-Item -ItemType Directory -Force $share.Path | Out-Null }
        $old = Get-SmbShare $share.Name -ErrorAction SilentlyContinue
        if ($old -and $old.Description -ne 'Hall Hub') { throw 'you already share another folder with this name, so it was left as it is' }
        if ($old) { Remove-SmbShare $share.Name -Force }
        $access = if ($share.Rights -eq 'M') { 'FullAccess' } else { 'ReadAccess' }
        $options = @{ Name = $share.Name; Path = $share.Path; Description = 'Hall Hub'; $access = $shareUser }
        New-SmbShare @options | Out-Null
        # USB sticks are often FAT or exFAT, which have no permissions to set
        $root = [IO.Path]::GetPathRoot($share.Path)
        if ((New-Object IO.DriveInfo $root).DriveFormat -in 'NTFS', 'ReFS') {
            & icacls.exe $share.Path /grant "${shareUser}:(OI)(CI)$($share.Rights)" /C /Q | Out-Null
        }
    } catch { $problems += "$($share.Name): $($_.Exception.Message)" }
}
if ($problems) { throw ($problems -join '; ') }
