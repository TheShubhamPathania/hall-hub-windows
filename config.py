"""Starting values. The usual way to change them is "Hall Hub Settings" on the desktop, and what
is chosen there wins over this file. After changing this file, double-click restart.bat."""
from winsys import user_folder

# Wake phrase: the hub answers only after hearing one of these (it ignores "Alexa" and everything else).
WAKE_PHRASES = ("hey magic", "hi magic")
WAKE_CONFIDENCE = 0.65        # 0 to 1: raise to 0.8 if it wakes up by mistake, lower to 0.5 if it misses you
# Optional: a custom-trained openWakeWord model for the phrase, e.g. "models/hey_magic.onnx".
# When the file exists it is used instead of the speech model (more accurate, see README.md).
WAKE_MODEL = "models/hey_magic.onnx"

# Screen sleep: after this many minutes with nobody using the assistant, the screen goes
# completely dark and the laptop looks switched off. The camera keeps recording.
# Saying the wake phrase turns the screen back on. 0 = never turn the screen off.
SCREEN_OFF_MINUTES = 10
SCREEN_ON_WHILE_MUSIC = True  # keep the screen on while a song is playing

# Weather location (Open-Meteo, free, no account needed)
CITY = "Mohali"
CITY_HINDI = "मोहाली"          # how the Hindi voice says the city
LATITUDE = 30.77
LONGITUDE = 76.69

# Where your songs are kept (folders inside are fine)
MUSIC_DIR = user_folder("Music")      # or your own, e.g. r"D:\Songs"

# Videos: "play videos" looks here and in the songs folder
VIDEO_DIR = user_folder("Videos")

# The photo gallery. The dashboard shows songs there now, so these three aren't used at the moment.
GALLERY_DIR = user_folder("Pictures")   # or your own, e.g. r"D:\Photos\Goa trip"
GALLERY_SECONDS = 10                    # how long each photo stays in front
GALLERY_ORDER = "name"                  # "name" (A to Z) or "shuffle"

# The soundbar's name as Windows' Bluetooth settings show it, e.g. "JBL Bar 2.1" (pair it there
# first, see README.md). Empty = laptop speakers
SOUNDBAR_NAME = ""

# The voice assistant ("Hey Magic"). Off: nothing listens to the microphone or speaks, which
# leaves the laptop free for the camera, the music and the dashboard on your phone or Mac.
VOICE_ASSISTANT = False

# Reply language: "hindi" or "english". Commands are understood in both languages either way;
# this picks the language of the spoken replies.
REPLY_LANGUAGE = "hindi"
# Hindi voices: "hi_IN-priyamvada-medium.onnx" or "hi_IN-rohan-medium.onnx" (male)
HINDI_VOICE = "hi_IN-priyamvada-medium.onnx"

# Understand commands said in your own words, with a small AI model on the laptop (no internet).
# It uses about 1.5 GB of memory and is asked only when the fixed commands don't match.
AI_COMMANDS = False

# Hotspot: the laptop makes its own Wi-Fi, so your phone and Mac can reach it with no
# home internet. The password is in data/hotspot-password.txt. "" = no hotspot
HOTSPOT_NAME = "HallHub"
# Let phones and Macs on the hotspot open the dashboard at http://hallhub.local:8000
DASHBOARD_ON_NETWORK = True
# Show the dashboard full screen on the laptop after sign-in (the desktop icon still opens it)
DASHBOARD_ON_SCREEN = False

# Security camera
CAMERA_NUMBER = 0                       # 0 = built-in webcam, 1 = a second one
RECORDINGS_DIR = r"C:\hall-hub\recordings"
KEEP_RECORDINGS_DAYS = 30
MOTION_PIXELS = 100                     # raise it (say 300) if it records when nothing happens

# Speech models (part of the installer)
VOICE = "en_US-lessac-medium.onnx"
VOSK_MODEL = "vosk-model-small-en-in-0.4"
VOSK_HINDI_MODEL = "vosk-model-small-hi-0.22"
# Speech recognition languages, run side by side: ("en", "hi"), ("hi",) or ("en",)
SPEECH_LANGUAGES = ("en", "hi")
