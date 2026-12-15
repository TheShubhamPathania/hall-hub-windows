# Takes Hall Hub's changes to Windows away again. The uninstaller runs this before deleting the files.
$ErrorActionPreference = 'SilentlyContinue'
Get-SmbShare | Where-Object Description -eq 'Hall Hub' | Remove-SmbShare -Force
Remove-NetFirewallRule -Group 'Hall Hub'
$sid = (Get-LocalUser hallfiles).SID.Value
foreach ($folder in [Environment]::GetFolderPath('MyMusic'), [Environment]::GetFolderPath('MyPictures')) {
    if ($sid) { icacls.exe $folder /remove "*$sid" /C /Q | Out-Null }
}
Remove-LocalUser hallfiles
Remove-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\SpecialAccounts\UserList' hallfiles
Remove-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\icssvc\Settings' PeerlessTimeoutEnabled
Get-NetAdapter 'Hall Hub loopback' | ForEach-Object { pnputil.exe /remove-device $_.PnPDeviceID | Out-Null }
$sshConfig = "$env:ProgramData\ssh\sshd_config"
if (Test-Path $sshConfig) {
    [IO.File]::WriteAllText($sshConfig, ([IO.File]::ReadAllText($sshConfig) -replace "(?m)^DenyUsers hallfiles\r?\n", ''))
}
# sleep and lid settings go back to what Windows usually has
powercfg.exe /change standby-timeout-ac 30
powercfg.exe /change standby-timeout-dc 15
powercfg.exe /change monitor-timeout-ac 10
powercfg.exe /change monitor-timeout-dc 5
powercfg.exe /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 1
powercfg.exe /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 1
powercfg.exe /setacvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 1
powercfg.exe /setdcvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 1
powercfg.exe /setactive SCHEME_CURRENT
exit 0
