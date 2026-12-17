# Updates Hall Hub to the newest release. The command in README.md ("Updating") downloads and runs
# this, so it always comes from GitHub and never needs changing on the laptop.
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $dir = 'C:\hall-hub'
    $work = Join-Path $env:TEMP 'HallHubUpdate'
    $setup = Join-Path $work 'HallHubSetup.exe'

    Write-Host 'Looking for the newest Hall Hub...'
    try { $release = Invoke-RestMethod 'https://api.github.com/repos/TheShubhamPathania/hall-hub-windows/releases/latest' -UseBasicParsing }
    catch { throw "Couldn't reach GitHub. Updating needs internet. ($($_.Exception.Message))" }
    $file = $release.assets | Where-Object { $_.name -eq 'HallHubSetup.exe' } | Select-Object -First 1
    if (-not $file) { throw 'The newest release has no installer yet. Try again in a few minutes.' }
    $newest = [version]$release.tag_name.TrimStart('v')

    $key = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{6B0E0E0B-3B55-4A0C-9C0B-4B1B7C1C7A10}_is1'
    $current = [version]'0.0.0'
    if (Test-Path $key) { $current = [version](Get-ItemProperty $key).DisplayVersion }
    if ($current -ge $newest) { Write-Host "Hall Hub $current is already the newest version." -ForegroundColor Green; return }

    if (-not ("$($file.digest)" -match '^sha256:([0-9a-f]{64})$')) { throw 'GitHub gave no checksum for the installer, so it was not used.' }
    $checksum = $Matches[1]
    New-Item -ItemType Directory -Force $work | Out-Null
    $complete = { (Test-Path $setup) -and (Get-Item $setup).Length -eq $file.size -and (Get-FileHash $setup -Algorithm SHA256).Hash -eq $checksum }
    if (-not (& $complete)) {
        Remove-Item $setup -ErrorAction SilentlyContinue
        Write-Host ("Downloading Hall Hub {0} ({1:N1} GB). Hall Hub keeps working meanwhile..." -f $newest, ($file.size / 1GB))
        & "$env:SystemRoot\System32\curl.exe" --location --fail --retry 5 --retry-delay 5 --progress-bar --output $setup $file.browser_download_url
        if ($LASTEXITCODE) { throw "The download failed (curl code $LASTEXITCODE). Check the internet and the free disk space, then run the command again." }
        if (-not (& $complete)) { Remove-Item $setup; throw 'The download was damaged. Run the command again.' }
    }

    Write-Host 'Installing. Click Yes if Windows asks. This takes 5 to 10 minutes...'
    $done = Start-Process $setup '/SILENT /SUPPRESSMSGBOXES /NORESTART' -Verb RunAs -Wait -PassThru
    if ($done.ExitCode) { throw "The installer stopped with code $($done.ExitCode). Sign in with an administrator account and run the command again." }
    if (-not (Select-String '^Finished' "$dir\data\setup.log" -Quiet)) { throw "Setting up Windows failed. The details are in $dir\data\setup.log" }
    Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue

    # through Explorer, so that it doesn't run as administrator when this window does
    Start-Process explorer.exe "`"$([Environment]::GetFolderPath('CommonDesktopDirectory'))\Hall Hub.lnk`""
    Write-Host "Hall Hub $newest is installed. The dashboard opens in a minute." -ForegroundColor Green
}
