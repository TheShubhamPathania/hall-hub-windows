"""Starts and looks after everything: the hub, the camera, the hotspot and the dashboard on the
laptop's screen. Windows runs this at sign-in (shortcut in the Startup folder); restart.bat and
stop.bat use it too.

    pythonw run.py            start (does nothing if it is already running)
    pythonw run.py --restart  stop the running one, then start
    pythonw run.py --stop     stop
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import config
import winsys

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
PYTHON = BASE / "python" / "python.exe"
URL = "http://127.0.0.1:8000"
LOG_LIMIT = 5_000_000

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
HANDLE = ctypes.c_void_p
kernel32.CreateEventW.restype = kernel32.CreateMutexW.restype = kernel32.CreateJobObjectW.restype = HANDLE
kernel32.GetCurrentProcess.restype = HANDLE
kernel32.CreateEventW.argtypes = [HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
kernel32.CreateMutexW.argtypes = [HANDLE, ctypes.c_int, ctypes.c_wchar_p]
kernel32.CreateJobObjectW.argtypes = [HANDLE, ctypes.c_wchar_p]
kernel32.WaitForSingleObject.argtypes = [HANDLE, ctypes.c_ulong]
kernel32.SetEvent.argtypes = kernel32.ResetEvent.argtypes = [HANDLE]
kernel32.AssignProcessToJobObject.argtypes = [HANDLE, HANDLE]
kernel32.SetInformationJobObject.argtypes = [HANDLE, ctypes.c_int, HANDLE, ctypes.c_ulong]


class JobLimits(ctypes.Structure):       # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_ulong),
                ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t), ("active", ctypes.c_ulong),
                ("affinity", ctypes.c_size_t), ("priority", ctypes.c_ulong), ("scheduling", ctypes.c_ulong),
                ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


def tie_children():
    """Everything started from here ends when this process ends, whatever ends it.
    The job handle is never closed on purpose: Windows closes it when this process ends."""
    job = kernel32.CreateJobObjectW(None, None)
    limits = JobLimits(flags=0x2000)     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (kernel32.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess())):
        log("Couldn't tie the programs together, error", ctypes.get_last_error())


def log(*words):
    with open(DATA / "run.log", "a", encoding="utf-8") as f:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), *words, file=f)


def keep_running(name, command, wait=5):
    """Run a program, write what it prints to data/<name>.log, and start it again if it ends."""
    path = DATA / f"{name}.log"
    while True:
        try:
            if path.exists() and path.stat().st_size > LOG_LIMIT:
                path.replace(path.with_suffix(".old.log"))
            with open(path, "ab") as out:
                code = subprocess.run(command, cwd=BASE, stdin=subprocess.DEVNULL, stdout=out,
                                      stderr=subprocess.STDOUT, creationflags=winsys.NO_WINDOW,
                                      env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")).returncode
            log(name, "ended with code", code, "- starting it again")
        except OSError as error:
            log(name, "couldn't start:", error)
        time.sleep(wait)


def find_browser():
    for root in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        for app in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            path = Path(os.environ.get(root, "C:\\"), app)
            if path.is_file():
                return path
    return None


def show_dashboard():
    """Full screen dashboard. Closing it with Alt+F4 leaves it closed; a crash opens it again."""
    while True:
        try:
            urllib.request.urlopen(URL, timeout=5).close()
            break
        except OSError:
            time.sleep(2)
    browser = find_browser()
    if not browser:
        log("No Edge or Chrome found, so the dashboard isn't shown on this screen.")
        return
    while subprocess.run([str(browser), "--kiosk", URL, "--edge-kiosk-type=fullscreen", "--no-first-run",
                          "--kiosk-idle-timeout-minutes=0", "--disable-session-crashed-bubble",
                          f"--user-data-dir={DATA / 'browser'}"]).returncode:
        log("The dashboard's browser stopped - opening it again")
        time.sleep(5)


def main():
    DATA.mkdir(exist_ok=True)
    stop = kernel32.CreateEventW(None, 1, 0, "Local\\HallHubStop")
    mutex = kernel32.CreateMutexW(None, 0, "Local\\HallHubRunning")
    asked = sys.argv[1:]
    if "--stop" in asked or "--restart" in asked:
        kernel32.SetEvent(stop)
        stopped = kernel32.WaitForSingleObject(mutex, 15000) in (0, 0x80)
        kernel32.ResetEvent(stop)
        if "--stop" in asked or not stopped:
            return 0 if stopped else 1
        time.sleep(2)                    # let the old programs finish closing
    elif kernel32.WaitForSingleObject(mutex, 0) not in (0, 0x80):
        return 0                         # already running

    tie_children()
    winsys.keep_awake()
    log("Starting")
    jobs = [("hub", [str(PYTHON), "hub.py"], 5), ("camera", [str(PYTHON), "camera.py"], 5)]
    if config.HOTSPOT_NAME:
        jobs.append(("hotspot", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                 str(BASE / "hotspot.ps1"), "-Name", config.HOTSPOT_NAME,
                                 "-PasswordFile", str(DATA / "hotspot-password.txt")], 30))
    for args in jobs:
        threading.Thread(target=keep_running, args=args, daemon=True).start()
    if config.DASHBOARD_ON_SCREEN:
        threading.Thread(target=show_dashboard, daemon=True).start()
    kernel32.WaitForSingleObject(stop, 0xFFFFFFFF)
    log("Stopping")
    return 0


if __name__ == "__main__":
    sys.exit(main())
