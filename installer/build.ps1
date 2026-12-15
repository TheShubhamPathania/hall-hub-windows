# Collects everything Hall Hub needs into build\files, so the installer needs no internet.
# Runs on the build machine (see .github/workflows/windows.yml), not on the laptop.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path $PSScriptRoot
$Dir = "$Root\build\files"
New-Item -ItemType Directory -Force $Dir, "$Dir\static" | Out-Null

function Step($text) { Write-Host "`n== $text ==" -ForegroundColor Cyan }

function Run {    # run a program and stop if it fails
    $program, $arguments = $args
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed with code $LASTEXITCODE" }
}

function Download($url, $file, $sha256 = '') {
    Write-Host "Downloading $(Split-Path $file -Leaf)"
    $part = "$file.part"
    Run curl.exe --fail --location --retry 5 --retry-delay 3 --silent --show-error --output $part $url
    if ($sha256 -and (Get-FileHash $part -Algorithm SHA256).Hash -ne $sha256) {
        Remove-Item $part
        throw "The download of $url is damaged. Build again."
    }
    Move-Item $part $file -Force
}

Step 'Hall Hub'
foreach ($file in 'hub.py', 'hindi.py', 'winsys.py', 'settings.py', 'video.py', 'camera.py', 'run.py', 'config.py', 'hotspot.ps1', 'restart.bat', 'stop.bat', 'README.md', 'static\index.html', 'static\settings.html') {
    Copy-Item "$Root\$file" "$Dir\$file" -Force
}
Copy-Item "$PSScriptRoot\configure.ps1", "$PSScriptRoot\share.ps1", "$PSScriptRoot\remove.ps1", "$PSScriptRoot\hallhub.ico" $Dir -Force

Step 'Installing Python and the music player'
$runtime = "$Dir\vc_redist.x64.exe"
Download 'https://aka.ms/vs/17/release/vc_redist.x64.exe' $runtime
if ((Get-AuthenticodeSignature $runtime).Status -ne 'Valid') { throw 'The Visual C++ download is damaged. Build again.' }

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
Run $python -m pip install --disable-pip-version-check --no-warn-script-location -r "$Root\requirements.txt"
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
$wanted = @{ 'en_US-lessac-medium' = 'en/en_US/lessac'; 'hi_IN-priyamvada-medium' = 'hi/hi_IN/priyamvada'; 'hi_IN-rohan-medium' = 'hi/hi_IN/rohan' }
foreach ($voice in $wanted.Keys) {
    foreach ($ending in '.onnx', '.onnx.json') {
        if (-not (Test-Path "$Dir\$voice$ending")) { Download "$voices/$($wanted[$voice])/medium/$voice$ending" "$Dir\$voice$ending" }
    }
}
