"""Understands commands said in your own words ("I'm bored of this one, put something else on").

A small open source language model (Qwen3 1.7B, Apache 2.0) runs on the laptop with llama.cpp's
server, which run.py starts. hub.py asks it only when the fixed commands don't match. The model
can't do or say anything itself: it picks one line from the list below, and the grammar makes any
other answer impossible. Commands that delete things or read out passwords aren't on the list.
"""
import json
import re
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
SERVER = BASE / "llama" / "llama-server.exe"
MODEL = BASE / "models" / "qwen3-1.7b-q4_k_m.gguf"
PORT = 8012
TIMEOUT = 25                         # seconds; a slow laptop needs several

# what the model may answer -> (what it means, the hub's command)
ACTIONS = {
    "next": ("a different, other or new song; change, switch or skip it; the user dislikes or is tired of this song",
             ("music_control", {"action": "next"})),
    "least played": ("songs I rarely play, have heard less, or not heard for long", ("play_by_use", {"kind": "least"})),
    "most played": ("my favourites, songs I play the most", ("play_by_use", {"kind": "most"})),
    "often skipped": ("songs I usually skip", ("play_by_use", {"kind": "skipped"})),
    "newly added": ("songs I copied here lately", ("play_by_use", {"kind": "new"})),
    "play anything": ("start music when none is on, no song named", ("play_music", {"query": "", "mode": "all"})),
    "previous": ("go back to the song that played before", ("music_control", {"action": "previous"})),
    "pause": ("pause for a moment", ("music_control", {"action": "pause"})),
    "resume": ("continue after a pause", ("music_control", {"action": "resume"})),
    "stop": ("stop the music completely", ("music_control", {"action": "stop"})),
    "restart": ("this same song from its beginning", ("music_control", {"action": "restart"})),
    "repeat": ("keep repeating this song", ("music_control", {"action": "repeat_on"})),
    "song name": ("what is this song called", ("music_control", {"action": "what"})),
    "singer": ("who sings this", ("music_control", {"action": "who"})),
    "louder": ("turn the volume up, too quiet, can't hear it", ("change_volume", {"direction": "up"})),
    "quieter": ("turn the volume down, too loud", ("change_volume", {"direction": "down"})),
    "mute": ("silence the sound", ("mute", {"on": True})),
    "unmute": ("sound back on", ("mute", {"on": False})),
    "weather": ("weather today", ("weather", {"tomorrow": False})),
    "weather tomorrow": ("weather tomorrow", ("weather", {"tomorrow": True})),
    "rain": ("will it rain, is an umbrella needed", ("weather_detail", {"kind": "rain", "tomorrow": False})),
    "time": ("the time now", ("time", {})),
    "date": ("today's day or date", ("date", {"tomorrow": False})),
    "read list": ("what is on my to-do or shopping list", ("read_todo", {})),
    "timer left": ("time left on the timer", ("timer_left", {})),
    "battery": ("laptop's battery", ("battery", {})),
    "screen off": ("make the screen dark", ("screen", {"on": False})),
    "joke": ("something funny", ("joke", {})),
    "help": ("what can you do", ("help", {})),
}
NAMED = {"play song": "a song named by the user", "play artist": "songs by a named singer",
         "add to list": "something to buy or to do", "timer": "a countdown, with its length"}
EXAMPLES = (
    ("i don't like this one", "next"), ("give me some other track", "next"), ("swap this track", "next"), ("give me a new song", "next"),
    ("something i have not listened to much", "least played"), ("play what i usually like", "most played"),
    ("can we have some tunes", "play anything"), ("put on shape of you", "play song: shape of you"),
    ("i feel like hearing some kishore kumar", "play artist: kishore kumar"), ("i can barely hear it", "louder"), ("play what was on before", "previous"),
    ("should i carry my umbrella", "rain"),
    ("the music is too low", "louder"), ("it is so loud in here", "quieter"),
    ("enough music for today", "stop"), ("we are out of sugar", "add to list: sugar"),
    ("tell me when twenty minutes are over", "timer: twenty minutes"), ("who is the president", "unknown"), ("turn on the light", "unknown"), ("how far is the moon", "unknown"),
    ("order me a pizza", "unknown"), ("send a message to my sister", "unknown"), ("erase all of it", "unknown"), ("yesterday i went to the market", "unknown"),
)

GRAMMAR = ("root ::= " + " | ".join(f'"{name}"' for name in (*ACTIONS, "unknown"))
           + " | (" + " | ".join(f'"{name}"' for name in NAMED) + ') ": " [a-z0-9\' ]{1,60}')
SYSTEM = ("You control a music player and home assistant. The user's words come from speech recognition and may have "
          "small mistakes. Answer with the one action that does what the user wants.\n\nActions:\n"
          + "\n".join(f"{name} = {meaning}" for name, (meaning, _) in ACTIONS.items()) + "\n"
          + "\n".join(f"{name}: <words> = {meaning}" for name, meaning in NAMED.items())
          + "\nunknown = anything else, such as questions about the world, chat, or things you can't do")


def prompt(text):
    def turn(said):                      # the empty "think" part makes the model answer at once
        return f"<|im_start|>user\n{said}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    return (f"<|im_start|>system\n{SYSTEM}<|im_end|>\n"
            + "".join(f"{turn(said)}{action}<|im_end|>\n" for said, action in EXAMPLES) + turn(text))


def server_command():
    """How run.py starts the model, or None when its files aren't there."""
    if not (SERVER.is_file() and MODEL.is_file()):
        return None
    return [str(SERVER), "--model", str(MODEL), "--host", "127.0.0.1", "--port", str(PORT),
            "--ctx-size", "2048", "--parallel", "1", "--no-webui"]


def ask(text, timeout=TIMEOUT):
    """The model's answer, such as "next" or "play song: kesariya". Raises OSError if it isn't running."""
    body = {"prompt": prompt(text), "grammar": GRAMMAR, "temperature": 0, "n_predict": 24, "cache_prompt": True}
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return json.load(reply)["content"].strip()


def to_command(answer, text, parse_duration):
    """The model's answer as a hub command, or None. A name or a length has to come from what was
    said, so the model can't make one up."""
    if answer in ACTIONS:
        return ACTIONS[answer][1]
    name, _, words = answer.partition(": ")
    words = words.strip()
    said = set(re.findall(r"[a-z0-9']+", text.lower()))
    if name not in NAMED or not words or not set(words.split()) <= said:
        return None
    if name == "timer":
        seconds = parse_duration(words)
        return ("set_timer", {"seconds": seconds}) if seconds else None
    if name == "add to list":
        return "add_todo", {"item": words}
    return "play_music", {"query": words, "mode": "artist" if name == "play artist" else "song"}
