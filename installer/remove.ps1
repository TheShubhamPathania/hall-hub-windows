# Takes Hall Hub's changes to Windows away again. The uninstaller runs this before deleting the files.
$ErrorActionPreference = 'SilentlyContinue'
foreach ($share in Get-SmbShare | Where-Object Description -eq 'Hall Hub') {
    icacls.exe $share.Path /remove hallfiles /C /Q | Out-Null
    Remove-SmbShare $share.Name -Force
}
Remove-NetFirewallRule -Group 'Hall Hub'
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
