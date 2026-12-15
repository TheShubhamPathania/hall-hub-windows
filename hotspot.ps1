# Keeps the laptop's own Wi-Fi (Windows "Mobile hotspot") switched on. Started by run.py.
# With no internet, Windows needs some other network to "share": the installer adds a pretend
# network card for that. When a phone brings internet, the hotspot moves over to share it.
param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string]$PasswordFile, [switch]$Once)
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Networking.Connectivity.NetworkInformation, Windows.Networking.Connectivity, ContentType = WindowsRuntime]
$null = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager, Windows.Networking.NetworkOperators, ContentType = WindowsRuntime]
$null = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult, Windows.Networking.NetworkOperators, ContentType = WindowsRuntime]
$Net = [Windows.Networking.Connectivity.NetworkInformation]
$Manager = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]
$ResultType = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$asTaskResult = $asTask | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$asTaskAction = $asTask | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1

function Wait-Result($operation) {
    $task = $asTaskResult.MakeGenericMethod($ResultType).Invoke($null, @($operation))
    if (-not $task.Wait(60000)) { throw 'Windows did not answer within a minute' }
    $task.Result
}
function Wait-Action($action) {
    if (-not $asTaskAction.Invoke($null, @($action)).Wait(60000)) { throw 'Windows did not answer within a minute' }
}
function Say($text) { Write-Output ("{0} {1}" -f (Get-Date -Format 's'), $text) }

function Start-Hotspot($network) {
    $hotspot = $Manager::CreateFromConnectionProfile($network)
    if ("$($hotspot.TetheringOperationalState)" -eq 'On') { $null = Wait-Result $hotspot.StopTetheringAsync() }
    $settings = $hotspot.GetCurrentAccessPointConfiguration()
    $settings.Ssid = $Name
    $settings.Passphrase = (Get-Content -LiteralPath $PasswordFile -Raw).Trim()
    try { $settings.Band = 'TwoPointFourGigahertz' } catch { }     # older Windows 10 has no such setting
    Wait-Action $hotspot.ConfigureAccessPointAsync($settings)
    $result = Wait-Result $hotspot.StartTetheringAsync()
    if ("$($result.Status)" -ne 'Success') { throw "$($result.Status) $($result.AdditionalErrorMessage)" }
    $hotspot
}

$hotspot = $null
$sharing = $null          # the internet connection last tried, so a failing one isn't retried non-stop
$lastError = ''
while ($true) {
    try {
        $internet = $Net::GetInternetConnectionProfile()
        $isOn = $hotspot -and "$($hotspot.TetheringOperationalState)" -eq 'On'
        $newInternet = $internet -and $internet.ProfileName -ne $sharing
        if (-not $isOn -or $newInternet) {
            $networks = @()
            if ($internet) { $networks += $internet }
            $networks += @($Net::GetConnectionProfiles() | Where-Object { $_.NetworkAdapter -and (-not $internet -or $_.ProfileName -ne $internet.ProfileName) })
            $sharing = if ($internet) { $internet.ProfileName } else { $null }
            $hotspot = $null
            $problems = @()
            foreach ($network in $networks) {
                try {
                    $hotspot = Start-Hotspot $network
                    Say "Hotspot '$Name' is on (through '$($network.ProfileName)')"
                    $lastError = ''
                    break
                } catch { $problems += "'$($network.ProfileName)': $($_.Exception.Message)" }
            }
            if (-not $hotspot) {
                if (-not $networks) { $problems = @('there is no network to share. Run HallHubSetup.exe again to add the loopback adapter') }
                throw ($problems -join '; ')
            }
        }
    } catch {
        if ($_.Exception.Message -ne $lastError) { Say "Hotspot isn't on: $($_.Exception.Message)" }
        $lastError = $_.Exception.Message
    }
    if ($Once) { break }
    Start-Sleep -Seconds 20
}
