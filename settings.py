"""What was chosen on the Settings screen (data/settings.json). Importing this puts those choices
over the starting values in config.py, so nobody has to edit that file."""
import json
import re
import sys
from pathlib import Path

import config
import winsys

DATA = Path(__file__).resolve().parent / "data"
FILE = DATA / "settings.json"
HOTSPOT_PASSWORD = DATA / "hotspot-password.txt"


def text(longest, empty=True):
    def check(value):
        value = str(value).strip()
        if len(value) > longest or not (value or empty) or not value.isprintable():
            raise ValueError(f"Use {'0' if empty else '1'} to {longest} letters.")
        return value
    return check


def number(low, high, kind=float):
    def check(value):
        value = kind(value)
        if not low <= value <= high:
            raise ValueError(f"Pick a number from {low} to {high}.")
        return value
    return check


def choice(*allowed):
    def check(value):
        if value not in allowed:
            raise ValueError("Pick one from the list.")
        return value
    return check


def yes_no(value):
    if not isinstance(value, bool):
        raise ValueError("Pick on or off.")
    return value


def folder(value):
    path = winsys.local_path(str(value))
    if not path:
        raise ValueError("Pick a folder on this laptop or a USB disk.")
    if not winsys.can_share(path):
        raise ValueError("This folder belongs to Windows or is too broad. Pick a folder inside it.")
    return str(path)


def wifi_name(value):
    value = text(32)(value)
    if len(value.encode("utf-8")) > 32 or '"' in value:
        raise ValueError("Use a shorter name, without quotes.")
    return value


CHECKS = {
    "CITY": text(60, empty=False), "CITY_HINDI": text(60, empty=False),
    "LATITUDE": number(-90, 90), "LONGITUDE": number(-180, 180),
    "MUSIC_DIR": folder, "VIDEO_DIR": folder,
    "REPLY_LANGUAGE": choice("hindi", "english"),
    "HINDI_VOICE": choice("hi_IN-priyamvada-medium.onnx", "hi_IN-rohan-medium.onnx"),
    "WAKE_CONFIDENCE": number(0.3, 0.95),
    "SOUNDBAR_NAME": text(80), "AI_COMMANDS": yes_no, "VOICE_ASSISTANT": yes_no,
    "SCREEN_OFF_MINUTES": number(0, 600, int), "SCREEN_ON_WHILE_MUSIC": yes_no,
    "DASHBOARD_ON_SCREEN": yes_no, "DASHBOARD_ON_NETWORK": yes_no,
    "HOTSPOT_NAME": wifi_name,
    "MOTION_PIXELS": number(10, 5000, int), "KEEP_RECORDINGS_DAYS": number(1, 365, int),
}


def saved():
    try:
        values = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        values = {}
    good = {}
    for name, value in values.items() if isinstance(values, dict) else ():
        try:
            good[name] = CHECKS[name](value)
        except (KeyError, ValueError, TypeError):
            print("Ignoring a saved setting:", name, file=sys.stderr, flush=True)
    return good


def apply():
    if not hasattr(config, "VIDEO_DIR"):     # a config.py from before there were videos
        config.VIDEO_DIR = winsys.user_folder("Videos")
    if not hasattr(config, "AI_COMMANDS"):   # or before the AI model
        config.AI_COMMANDS = False
    if not hasattr(config, "VOICE_ASSISTANT"):   # or when the voice assistant was always on
        config.VOICE_ASSISTANT = False
    for name, value in saved().items():
        setattr(config, name, value)


def current():
    return {name: getattr(config, name) for name in CHECKS}


def save(changes):
    """Check and keep the changes. Returns {setting: problem}; nothing is saved if there is one."""
    problems, good = {}, {}
    password = changes.get("hotspot_password")
    if password is not None and not re.fullmatch(r"[ -~]{8,63}", str(password)):
        problems["hotspot_password"] = "Use 8 to 63 English letters, digits or signs."
    for name, value in changes.items():
        if name in CHECKS:
            try:
                good[name] = CHECKS[name](value)
                if CHECKS[name] is folder and not Path(good[name]).is_dir():
                    raise ValueError("That folder isn't there.")
            except (ValueError, TypeError) as error:
                problems[name] = str(error) if isinstance(error, ValueError) and "literal" not in str(error) \
                    and "convert" not in str(error) else "Type a number."
    if problems:
        return problems
    FILE.write_text(json.dumps({**saved(), **good}, ensure_ascii=False, indent=1), encoding="utf-8")
    if password is not None:
        HOTSPOT_PASSWORD.write_text(str(password), encoding="ascii")
    return {}


apply()
