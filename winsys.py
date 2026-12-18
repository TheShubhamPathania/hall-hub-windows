"""The Windows side of Hall Hub: sound, volume, screen, battery, the Bluetooth soundbar and
the pipe to the music player. hub.py calls these and has no Windows code of its own."""
import ctypes
import functools
import importlib.util
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
MPV = BASE / "mpv" / "mpv.exe"
MPV_PIPE = r"\\.\pipe\hallhub-mpv"
NO_WINDOW = 0x08000000               # CREATE_NO_WINDOW: no black console windows popping up
# Windows' own PowerShell: Sysnative is how a 32-bit program reaches the 64-bit one on 64-bit Windows
POWERSHELL = next((str(p) for p in (Path(os.environ.get("SystemRoot", r"C:\Windows"), folder, r"WindowsPowerShell\v1.0\powershell.exe")
                                    for folder in ("Sysnative", "System32")) if p.is_file()), "powershell")
PIPER = importlib.util.find_spec("piper") is not None     # not on 32-bit Windows, which uses Windows' own voices


def user_folder(name):
    """The real path of "Music", "Videos" or "Pictures", also when Windows has moved it (to OneDrive, say)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return os.path.expandvars(winreg.QueryValueEx(key, {"Pictures": "My Pictures", "Music": "My Music", "Videos": "My Video"}[name])[0])
    except (ImportError, OSError, KeyError):
        return os.path.join(os.path.expanduser("~"), name)


def local_path(text):
    """A typed folder as a Path, or None for a network path. Checking a network path would make
    Windows sign in to whatever computer it names, so those are refused before being touched."""
    path = os.path.abspath(os.path.expanduser(os.path.expandvars(text.strip().strip('"'))))
    return Path(path) if re.match(r"^[A-Za-z]:[\\/]", path) else None


def can_share(path):
    """False for folders that must never be opened to the network: Windows itself, installed
    programs, Hall Hub's own folder with the passwords, and whole user folders."""
    home = Path.home()
    system = Path(os.environ.get("SystemDrive", "C:") + "\\")
    closed = [Path(os.environ[name]) for name in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA",
                                                  "LOCALAPPDATA") if os.environ.get(name)] + [BASE, home / "AppData"]
    path = Path(os.path.realpath(path))      # a link to a closed folder is closed too
    return path not in (system, home, home.parent) and not any(path == c or c in path.parents or path in c.parents for c in closed)


def list_folder(text):
    """What the folder picker shows: (path, folder above, [(name, path)]). "" gives the places to start from."""
    if not text:
        places = [(name, Path(user_folder(name))) for name in ("Music", "Videos")] + \
                 [(f"Drive {drive[:2]}", Path(drive)) for drive in os.listdrives()]
        return "", "", [(name, str(path)) for name, path in places if path.is_dir()]
    path = local_path(text)
    if not path or not path.is_dir():
        raise OSError("That folder isn't there any more.")
    inside = []
    with os.scandir(path) as entries:
        for entry in entries:
            try:                             # not hidden (2) or system (4) folders
                if entry.is_dir() and not entry.stat().st_file_attributes & 6 and not entry.name.startswith((".", "$")):
                    inside.append((entry.name, entry.path))
            except OSError:
                continue
    return str(path), "" if path.parent == path else str(path.parent), sorted(inside, key=lambda item: item[0].lower())


# ---------- sound ----------

play_lock = threading.Lock()


def play_wav(path, wait=True):
    """Play a .wav on the current default speaker."""
    import winsound
    flags = winsound.SND_FILENAME | winsound.SND_NODEFAULT
    try:
        if wait:
            with play_lock:
                winsound.PlaySound(str(path), flags)
        else:
            winsound.PlaySound(str(path), flags | winsound.SND_ASYNC)
    except RuntimeError as error:        # no speaker, or the file is missing
        print("Couldn't play sound:", error, flush=True)


def speak_to_wav(text, voice, wav):
    """Turn text into speech with Piper, or with Windows' own voice where Piper isn't installed. True if it worked."""
    Path(wav).unlink(missing_ok=True)
    if not PIPER:
        return windows_speech(text, wav)
    env = dict(os.environ, PYTHONUTF8="1")     # otherwise Hindi text is garbled on its way to Piper
    python = BASE / "python" / "python.exe"
    done = subprocess.run([str(python), "-m", "piper", "-m", str(voice), "-f", str(wav)],
                          input=text.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          env=env, creationflags=NO_WINDOW)
    if done.returncode:
        print("Speech failed:", done.stderr.decode("utf-8", "replace")[-500:], flush=True)
    return done.returncode == 0 and Path(wav).is_file()


# Windows' own voices: the newer ones (Settings → Time & Language → Speech) and the older ones
VOICE_LISTS = (r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices")
ENGLISH, HINDI = 0x09, 0x39          # the language part of a Windows language number


def windows_voices():
    """[(voice, [language numbers])], the newer voices first."""
    com()
    from comtypes import COMError
    from comtypes.client import CreateObject
    found = []
    for place in VOICE_LISTS:
        try:
            category = CreateObject("SAPI.SpObjectTokenCategory")
            category.SetId(place, False)
            voices = category.EnumerateTokens()
        except (COMError, OSError):      # this list isn't on this Windows
            continue
        for i in range(voices.Count):
            voice = voices.Item(i)
            try:
                found.append((voice, [int(code, 16) for code in voice.GetAttribute("Language").split(";") if code]))
            except (COMError, OSError, ValueError):
                continue
    return found


def pick_voice(hindi):
    """Windows' Hindi voice, or its English one (an Indian one if there is), or None."""
    voices = windows_voices()
    if hindi:
        return next((voice for voice, codes in voices if any(c & 0x3FF == HINDI for c in codes)), None)
    return next((voice for voice, codes in voices if 0x4009 in codes), None) or \
        next((voice for voice, codes in voices if any(c & 0x3FF == ENGLISH for c in codes)), None)


@functools.lru_cache
def can_speak_hindi():
    """Piper always can. Windows only once its Hindi voice is added (the installer tries, which needs internet)."""
    try:
        return PIPER or pick_voice(hindi=True) is not None
    except Exception as error:           # COM errors come in many types
        print("Couldn't list Windows' voices:", error, flush=True)
        return False


def windows_speech(text, wav):
    from comtypes import COMError
    from comtypes.client import CreateObject
    hindi = any("\u0900" <= ch <= "\u097f" for ch in text)
    try:
        voice = pick_voice(hindi)
        if voice is None:
            print("Speech failed: Windows has no", "Hindi" if hindi else "English", "voice", flush=True)
            return False
        speaker, picture = CreateObject("SAPI.SpVoice"), CreateObject("SAPI.SpAudioFormat")
        speaker.Voice = voice
        picture.Type = 22                # 22 kHz, 16 bit, mono
        stream = CreateObject("SAPI.SpFileStream")
        stream.Format = picture
        stream.Open(str(wav), 3, False)  # 3: make a new file
        try:
            speaker.AudioOutputStream = stream
            speaker.Speak(text, 0)
        finally:
            stream.Close()
    except (COMError, OSError) as error:
        print("Speech failed:", error, flush=True)
        return False
    return Path(wav).is_file()


def com():
    """COM has to be started once in every thread that uses it; more times is harmless."""
    import comtypes
    try:
        comtypes.CoInitialize()
    except OSError:
        pass


def endpoint_volume(microphone=False):
    """Volume control of the default speaker (or microphone), looked up each time because the
    default changes when the soundbar connects."""
    com()
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    device = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(1 if microphone else 0, 1)
    return device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


def get_volume():
    """(percent, muted)"""
    volume = endpoint_volume()
    return round(volume.GetMasterVolumeLevelScalar() * 100), bool(volume.GetMute())


def set_volume(percent, microphone=False):
    volume = endpoint_volume(microphone)
    volume.SetMute(0, None)
    volume.SetMasterVolumeLevelScalar(max(0, min(100, percent)) / 100, None)


def microphone_blocked():
    """True when a switch in Windows' microphone privacy settings keeps Hall Hub from listening."""
    import winreg
    seen = winreg.KEY_READ | winreg.KEY_WOW64_64KEY     # the 64-bit settings, also for 32-bit Python on 64-bit Windows
    store = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    for root, name in ((winreg.HKEY_LOCAL_MACHINE, store), (winreg.HKEY_CURRENT_USER, store),
                       (winreg.HKEY_CURRENT_USER, store + r"\NonPackaged"),                  # all desktop apps
                       (winreg.HKEY_CURRENT_USER, store + "\\NonPackaged\\" + sys.executable.replace("\\", "#"))):
        try:
            with winreg.OpenKey(root, name, 0, seen) as key:
                if winreg.QueryValueEx(key, "Value")[0] == "Deny":
                    return True
        except OSError:                  # never set, which means allowed
            continue
    return False


def open_microphone_settings():
    os.startfile("ms-settings:privacy-microphone")


def set_mute(on):
    endpoint_volume().SetMute(1 if on else 0, None)


# ---------- the music player's pipe ----------

def pipe_request(line, done, timeout=1.0):
    """Send a line to mpv's pipe and feed each line that comes back to done() until it returns
    something. None if mpv isn't there or doesn't answer in time."""
    import msvcrt
    start = time.time()
    pipe = None
    while pipe is None:
        try:
            pipe = open(MPV_PIPE, "r+b", buffering=0)
        except FileNotFoundError:        # not running, or between two connections
            if time.time() - start > 0.2:
                return None
            time.sleep(0.02)
        except OSError:                  # busy with another request
            if time.time() - start > timeout:
                return None
            time.sleep(0.02)
    peek = ctypes.windll.kernel32.PeekNamedPipe
    peek.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p,
                     ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
    try:
        with pipe:
            handle = msvcrt.get_osfhandle(pipe.fileno())
            pipe.write(line)
            waiting, buf = ctypes.c_ulong(), b""
            while time.time() - start < timeout:
                if not peek(handle, None, 0, None, ctypes.byref(waiting), None):
                    return None
                if not waiting.value:
                    time.sleep(0.005)
                    continue
                buf += pipe.read(waiting.value)
                *lines, buf = buf.split(b"\n")
                for item in lines:
                    result = done(item) if item.strip() else None
                    if result is not None:
                        return result
    except OSError:
        pass
    return None


# ---------- screen ----------

def modern_standby():
    """True on laptops where switching the screen off also puts the laptop to sleep."""
    buf = ctypes.create_string_buffer(256)     # SYSTEM_POWER_CAPABILITIES; byte 20 is AoAc
    return bool(ctypes.windll.powrprof.GetPwrCapabilities(buf)) and buf.raw[20] != 0


def set_brightness(percent):
    subprocess.run([POWERSHELL, "-NoProfile", "-Command",
                    "Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods | "
                    f"ForEach-Object {{ $_.WmiSetBrightness(1, {int(percent)}) }}"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, creationflags=NO_WINDOW)


def screen_power(on):
    """Switch the laptop's screen on or off without letting it sleep."""
    if modern_standby():
        set_brightness(100 if on else 0)       # the dashboard goes black too
        return
    user32 = ctypes.windll.user32
    if on:
        user32.mouse_event(1, 0, 1, 0, 0)      # a nudge of the mouse wakes the screen
        user32.mouse_event(1, 0, -1 & 0xFFFFFFFF, 0, 0)
    else:
        # to every window: WM_SYSCOMMAND, SC_MONITORPOWER, 2 = off
        user32.SendMessageTimeoutW(ctypes.c_void_p(0xFFFF), 0x0112, ctypes.c_void_p(0xF170),
                                   ctypes.c_void_p(2), 2, 1000, None)


def idle_seconds():
    """How long since anyone touched the laptop's keyboard, mouse or touchpad."""
    class LastInput(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
    last = LastInput(ctypes.sizeof(LastInput))
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last)):
        return float("inf")
    return ((ctypes.windll.kernel32.GetTickCount() - last.time) & 0xFFFFFFFF) / 1000


def keep_awake():
    """No sleep while the calling thread lives (the screen may still go off)."""
    ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001))


# ---------- battery ----------

def battery():
    """(percent, "full" | "charging" | "discharging" | "plugged"), or None without a battery."""
    class Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                    ("saver", ctypes.c_ubyte), ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    status = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return None
    if status.flag & 128 or status.percent > 100:      # no battery, or unknown
        return None
    if status.ac != 1:
        return status.percent, "discharging"
    if status.flag & 8:
        return status.percent, "charging"
    return status.percent, "full" if status.percent >= 99 else "plugged"


# ---------- starting again ----------

def ask_restart():
    """Ask run.py to start the hub, camera and hotspot again, with the new settings."""
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenEventW.restype = ctypes.c_void_p
    event = kernel32.OpenEventW(2, 0, "Local\\HallHubRestart")
    if event:
        kernel32.SetEvent(ctypes.c_void_p(event))


# ---------- bluetooth soundbar ----------

def speaker_names():
    """Names to pick the soundbar from: "Speakers (JBL Bar 2.1)" gives "JBL Bar 2.1"."""
    com()
    from pycaw.pycaw import AudioUtilities
    devices = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0, 0xF)
    names = set()
    for i in range(devices.GetCount()):
        label = AudioUtilities.CreateDevice(devices.Item(i)).FriendlyName or ""
        inside = re.search(r"\((.+)\)$", label)
        names.add(inside.group(1) if inside else label)
    return sorted(names - {""})


def soundbar_endpoints(name):
    """[(device, connected)] for every speaker entry Windows has for the paired soundbar."""
    com()
    from pycaw.pycaw import AudioUtilities
    devices = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0, 0xF)   # speakers, in any state
    found = []
    for i in range(devices.GetCount()):
        device = devices.Item(i)
        label = AudioUtilities.CreateDevice(device).FriendlyName or ""
        if name.lower() in label.lower():
            found.append((device, device.GetState() == 1))
    return found


def soundbar_connected(name):
    return any(connected for _, connected in soundbar_endpoints(name))


def soundbar_switch(name, connect):
    """Connect or disconnect a paired Bluetooth speaker, like the button in Windows' Bluetooth
    settings: it sends the Bluetooth audio driver its "reconnect" or "disconnect" request."""
    com()
    from ctypes import POINTER, c_ulong, c_void_p, c_wchar_p
    from comtypes import CLSCTX_ALL, COMMETHOD, COMError, GUID, HRESULT, IUnknown
    from pycaw.pycaw import AudioUtilities

    class IConnector(IUnknown):
        _iid_ = GUID("{9C2C4058-23F5-41DE-877A-DF3AF236A09E}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetType", (["out"], POINTER(c_ulong), "kind")),
            COMMETHOD([], HRESULT, "GetDataFlow", (["out"], POINTER(c_ulong), "flow")),
            COMMETHOD([], HRESULT, "ConnectTo", (["in"], c_void_p, "other")),
            COMMETHOD([], HRESULT, "Disconnect"),
            COMMETHOD([], HRESULT, "IsConnected", (["out"], POINTER(c_ulong), "connected")),
            COMMETHOD([], HRESULT, "GetConnectedTo", (["out"], POINTER(c_void_p), "other")),
            COMMETHOD([], HRESULT, "GetConnectorIdConnectedTo", (["out"], POINTER(c_wchar_p), "id")),
            COMMETHOD([], HRESULT, "GetDeviceIdConnectedTo", (["out"], POINTER(c_wchar_p), "id")),
        ]

    class IDeviceTopology(IUnknown):
        _iid_ = GUID("{2A07407E-6497-4A18-9787-32F79BD0D98F}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetConnectorCount", (["out"], POINTER(c_ulong), "count")),
            COMMETHOD([], HRESULT, "GetConnector", (["in"], c_ulong, "index"),
                      (["out"], POINTER(POINTER(IConnector)), "connector")),
        ]

    class KSPROPERTY(ctypes.Structure):
        _fields_ = [("Set", GUID), ("Id", c_ulong), ("Flags", c_ulong)]

    class IKsControl(IUnknown):
        _iid_ = GUID("{28F54685-06FD-11D2-B27A-00A0C9223196}")
        _methods_ = [
            COMMETHOD([], HRESULT, "KsProperty", (["in"], POINTER(KSPROPERTY), "prop"), (["in"], c_ulong, "size"),
                      (["in"], c_void_p, "data"), (["in"], c_ulong, "data_size"),
                      (["out"], POINTER(c_ulong), "returned")),
        ]

    enumerator = AudioUtilities.GetDeviceEnumerator()
    request = KSPROPERTY(GUID("{7FA06C40-B8F6-4C7E-8556-E8C33A12E54D}"), 0 if connect else 1, 1)
    for device, _ in soundbar_endpoints(name):
        try:
            topology = device.Activate(IDeviceTopology._iid_, CLSCTX_ALL, None).QueryInterface(IDeviceTopology)
            driver = enumerator.GetDevice(topology.GetConnector(0).GetDeviceIdConnectedTo())
            control = driver.Activate(IKsControl._iid_, CLSCTX_ALL, None).QueryInterface(IKsControl)
            control.KsProperty(ctypes.byref(request), ctypes.sizeof(request), None, 0)
        except COMError as error:
            print("Soundbar request failed:", error, flush=True)
    for _ in range(20):                  # it takes a few seconds
        if soundbar_connected(name) == connect:
            break
        time.sleep(0.5)
