# Collects everything Hall Hub needs into build\files, so the installer needs no internet.
# Runs on the build machine (see .github/workflows/windows.yml), not on the laptop.
# -Bits 32 builds for 32-bit Windows: no AI, Windows' own voices instead of Piper, and OpenCV and
# the music player instead of PyAV, because those programs aren't made for 32-bit Windows.
param([ValidateSet(64, 32)][int]$Bits = 64)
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
foreach ($file in 'hub.py', 'hindi.py', 'library.py', 'ai.py', 'moods.py', 'winsys.py', 'settings.py', 'video.py', 'camera.py', 'run.py', 'config.py', 'hotspot.ps1', 'restart.bat', 'stop.bat', 'README.md', 'static\index.html', 'static\settings.html', 'static\songs.html') {
    Copy-Item "$Root\$file" "$Dir\$file" -Force
}
Copy-Item "$PSScriptRoot\configure.ps1", "$PSScriptRoot\share.ps1", "$PSScriptRoot\remove.ps1", "$PSScriptRoot\hallhub.ico" $Dir -Force

Step 'Installing Python and the music player'
$runtime = "$Dir\vc_redist.exe"
Download "https://aka.ms/vs/17/release/vc_redist.$(if ($Bits -eq 32) { 'x86' } else { 'x64' }).exe" $runtime
if ((Get-AuthenticodeSignature $runtime).Status -ne 'Valid') { throw 'The Visual C++ download is damaged. Build again.' }

if (-not (Test-Path "$Dir\python\python.exe")) {
    $zip = "$env:TEMP\hallhub-python.zip"
    if ($Bits -eq 32) { Download 'https://api.nuget.org/v3-flatcontainer/pythonx86/3.12.10/pythonx86.3.12.10.nupkg' $zip '49abd1c405addfd41cf955c2a2a7abcc3c3ee06e8b8013c70a71f61680aed208' }
    else { Download 'https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg' $zip '0eb85c2dfccccf1b17352de4c397f69194035b7d37149eacc16f1147d93de3b8' }
    $unpacked = "$env:TEMP\hallhub-python"
    Remove-Item $unpacked -Recurse -Force -ErrorAction SilentlyContinue
    Expand-Archive $zip $unpacked
    Remove-Item "$Dir\python" -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item "$unpacked\tools" "$Dir\python" -Recurse
    Remove-Item $zip, $unpacked -Recurse -Force
}
if (-not (Test-Path "$Dir\mpv\mpv.exe")) {
    $zip = "$env:TEMP\hallhub-mpv.zip"
    if ($Bits -eq 32) { Download 'https://github.com/mpv-player/mpv/releases/download/v0.42.0/mpv-v0.42.0-i686-w64-mingw32.zip' $zip 'af2e344e617f6af3ac7d9e03c55251b22e9797c354ad9ebc6d3b6c13bd39b2d9' }
    else { Download 'https://github.com/mpv-player/mpv/releases/download/v0.42.0/mpv-v0.42.0-x86_64-w64-mingw32-full.zip' $zip 'c7d4ff6a67dd33659f71d81efa56335fea2213c7522fd67235f3abf0d9ea1dbd' }
    Expand-Archive $zip "$Dir\mpv" -Force
    Remove-Item $zip
}

Step 'Installing Python packages'
$python = "$Dir\python\python.exe"
if ($Bits -eq 32) {
    Run $python -m pip install --disable-pip-version-check --no-warn-script-location -r "$Root\requirements-32bit.txt"
} else {
    Run $python -m pip install --disable-pip-version-check --no-warn-script-location -r "$Root\requirements.txt"
    # openwakeword is only for a custom wake phrase model; its own list asks for packages that aren't needed
    Run $python -m pip install --disable-pip-version-check --no-warn-script-location --no-deps openwakeword==0.6.0
}

# ---------- the AI model for commands in your own words ----------
Step 'Downloading the AI model'
if ($Bits -eq 32) { Write-Host 'Not for 32-bit Windows: llama.cpp is only made for 64-bit' }
elseif (-not (Test-Path "$Dir\llama\llama-server.exe")) {
    $zip = "$env:TEMP\hallhub-llama.zip"
    Download 'https://github.com/ggml-org/llama.cpp/releases/download/b13304/llama-b13304-bin-win-cpu-x64.zip' $zip '8faafd3b3c02daf102bfcfba21714a6299b1d71511fea34f28cf6c262e90dead'
    Expand-Archive $zip "$Dir\llama" -Force
    Remove-Item $zip
    # only the server is used; its DLLs include one for each kind of processor
    Get-ChildItem "$Dir\llama\*.exe" -Exclude 'llama-server.exe' | Remove-Item
}
$model = "$Dir\models\qwen3-1.7b-q4_k_m.gguf"
if ($Bits -eq 64 -and -not (Test-Path $model)) {
    New-Item -ItemType Directory -Force "$Dir\models" | Out-Null
    Download 'https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf' $model 'b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897'
}

# ---------- models that hear a song's mood (CC BY-NC-SA 4.0: for use at home, not for selling) ----------
New-Item -ItemType Directory -Force "$Dir\models\mood" | Out-Null
$wanted = @{
    'feature-extractors/discogs-effnet/discogs-effnet-bsdynamic-1' = 'a280825b334797cf677939db8cd5762c0392aedd0ca6415dbc1cd083f045e43c'
    'classification-heads/mtg_jamendo_moodtheme/mtg_jamendo_moodtheme-discogs-effnet-1' = '7d6270acaa5f4bba4b115a0d6849aca05ed6bd153dcb6d9da4f6ab9f99ef10ff'
    'classification-heads/mood_party/mood_party-discogs-effnet-1' = 'c50ac2106ec2f209dd04ad48756582df0e3f3512235310d1a4a3fcc453745f04'
    'classification-heads/mood_relaxed/mood_relaxed-discogs-effnet-1' = '8ba6515a1e5943a72b3b475e3a25fc7a2ff04142c3eaa6aa0716fca371efdfff'
}
foreach ($name in $wanted.Keys) {
    $file = "$Dir\models\mood\$(Split-Path $name -Leaf).onnx"
    if (-not (Test-Path $file)) { Download "https://essentia.upf.edu/models/$name.onnx" $file $wanted[$name] }
}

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
$wanted = if ($Bits -eq 32) { @{} } else { @{ 'en_US-lessac-medium' = 'en/en_US/lessac'; 'hi_IN-priyamvada-medium' = 'hi/hi_IN/priyamvada'; 'hi_IN-rohan-medium' = 'hi/hi_IN/rohan' } }    # 32-bit: Windows' own voices
foreach ($voice in $wanted.Keys) {
    foreach ($ending in '.onnx', '.onnx.json') {
        if (-not (Test-Path "$Dir\$voice$ending")) { Download "$voices/$($wanted[$voice])/medium/$voice$ending" "$Dir\$voice$ending" }
    }
}
