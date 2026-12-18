"""Checks an installed Hall Hub on real Windows. GitHub runs this after the installer (see
.github/workflows/windows.yml); those machines have no webcam, microphone, speaker or Wi-Fi."""
import base64
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

HOME = Path(r"C:\hall-hub")
sys.path.insert(0, str(HOME))
sys.stdout.reconfigure(encoding="utf-8")

try:
    import av                        # noqa: E402  (not on 32-bit Windows)
except ImportError:
    av = None
import cv2                           # noqa: E402
import numpy as np                   # noqa: E402
from vosk import KaldiRecognizer, Model   # noqa: E402

import ai                            # noqa: E402
import camera                        # noqa: E402
import config                        # noqa: E402
import hindi                         # noqa: E402
import hub                           # noqa: E402
import winsys                        # noqa: E402


def speech(text, voice):
    """Text -> spoken by Piper -> 16 kHz samples, like the microphone gives."""
    out = HOME / "data" / "test.wav"
    assert winsys.speak_to_wav(text, HOME / voice, out), "Piper made no sound file"
    with wave.open(str(out)) as w:
        rate, data = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype="int16")
    data = np.interp(np.arange(0, len(data), rate / 16000), np.arange(len(data)), data).astype("int16")
    quiet = np.zeros(16000, "int16")
    return np.concatenate([quiet, data, quiet])


def recognise(model, samples):
    rec = KaldiRecognizer(model, 16000)
    rec.AcceptWaveform(samples.tobytes())
    return json.loads(rec.FinalResult())["text"]


def test_speech():
    english, hindi_model = Model(str(HOME / config.VOSK_MODEL)), Model(str(HOME / config.VOSK_HINDI_MODEL))
    print("Voices:", "Piper" if winsys.PIPER else "Windows'", "| Hindi:", winsys.can_speak_hindi())
    # a computer voice is harder to recognise than a person, so most have to work, not all
    for model, voice, parse, lines in (
            (english, config.VOICE, hub.english_parse,
             ("what time is it", "play music", "tell me a joke", "what's the weather", "set a timer for ten minutes")),
            (hindi_model, config.HINDI_VOICE, hindi.parse,
             ("अगला गाना", "गाना चलाओ", "मौसम कैसा है", "कितने बजे हैं", "पांच मिनट का टाइमर लगाओ"))):
        if parse is hindi.parse and not winsys.can_speak_hindi():
            print("No Hindi voice on this Windows (32-bit uses Windows' own), so Hindi isn't spoken here")
            assert not (hub.HINDI and hub.VOICE), "spoken replies must be in English without a Hindi voice"
            continue
        understood = 0
        for line in lines:
            for _ in range(3):           # Piper says it a little differently each time
                said = recognise(model, speech(line, voice))
                print(f"{line} -> heard: {said} -> {parse(said)}")
                if parse(said) is not None and parse(said) == parse(line):
                    understood += 1
                    break
        assert understood >= 4, f"only {understood} of {len(lines)} understood"
    wake = hub.WakeListener(english)

    def wakes():
        samples = speech("hey magic", config.VOICE).reshape(-1, 1)
        return any(wake.heard(samples[i:i + hub.BLOCK]) for i in range(0, len(samples), hub.BLOCK))
    assert any(wakes() for _ in range(3)), "wake phrase missed"


def test_own_words():
    """The AI model's server, with the instructions ai.py gives it."""
    if not ai.server_command():
        print("Not on 32-bit Windows")
        assert not winsys.PIPER, "the 64-bit version must have the AI"
        return
    server = subprocess.Popen(ai.server_command(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    config.AI_COMMANDS = True
    try:
        hub.warm_up_ai()
        right = 0
        for said, want in (("i am bored of this song", "next"), ("it is too loud", "down"), ("what is the capital of france", None),
                           ("we need to buy tomatoes", "tomatoes"), ("give me something i rarely listen to", "least")):
            began = time.time()
            command = hub.understand({"en": said, "hi": ""})
            print(f"{said} -> {command} ({time.time() - began:.1f} s)")
            right += want in command[1].values() if command and want else command is None and want is None
        assert right >= 4, f"only {right} of 5 understood"
    finally:
        config.AI_COMMANDS = False
        server.kill()


def test_sorting():
    """Artist names as both speech models hear them, what is listened to, and the mood models."""
    folder = HOME / "data" / "test-songs"
    (folder / "Romantic").mkdir(parents=True, exist_ok=True)
    noise = (np.random.default_rng(1).standard_normal(16000 * 20) * 3000).astype("int16")
    for name in ("Softly - Karan Aujla.wav", "Lover - Diljit Dosanjh.wav", "Romantic/Raabta - Arijit Singh.wav"):
        with wave.open(str(folder / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(noise.tobytes())
    songs = hub.library.songs(sorted(folder.rglob("*.wav")), [folder])
    for heard, want in (({"en": "claire curran or glass songs", "hi": "लिए कारण औजला सॉन्ग"}, ("artist", "Karan Aujla", 1)),
                        ({"en": "play romantic songs", "hi": ""}, ("mood", "romantic", 1)),
                        ({"en": "play softly", "hi": ""}, ("song", "Softly", 1))):
        kind, name, found = hub.library.find(heard, songs)
        assert (kind, name, len(found)) == want, (kind, name, len(found))
    lover, softly = songs[0]["path"], songs[-1]["path"]
    hub.library.note(lover, seconds=300, plays=2)
    hub.library.note(softly, skips=3)
    paths = [s["path"] for s in songs]
    assert hub.library.by_use(paths, "most") == [lover] and hub.library.by_use(paths, "skipped") == [softly]
    assert hub.library.by_use(paths, "least")[-1] == softly
    assert hub.moods.available(), "the mood models are missing"
    print("Mood of noise:", hub.moods.moods(softly))


def test_every_listed_command():
    for area in hub.COMMAND_GUIDE:
        for lang, parse in (("en", hub.english_parse), ("hi", hindi.parse)):
            for line in area[lang]:
                for example in line.split(" · "):
                    assert parse(example), f"not understood: {example}"


def check_clicks(web):
    """Clicking a song in the list or the gallery plays it, and the gallery knows what comes next."""
    listed = {s["title"]: s["key"] for s in web.get("/api/songs").json["songs"]}
    first, second = listed["तेरा गाना"], listed["Tum Hi Ho"]

    def playing(key):
        deadline = time.time() + 20
        while (web.get("/api/state").json["song"] or {}).get("key") != key:
            assert time.time() < deadline, "the clicked song didn't start"
            time.sleep(0.2)
    assert web.post("/api/play", json={"keys": [first, second]}).status_code == 200
    playing(first)
    cards = web.get("/api/state").json["up_next"]
    assert [c["key"] for c in cards] == [first, second] and "path" not in cards[0], cards
    assert web.post("/api/play", json={"index": 2, "key": first}).status_code == 409
    assert web.post("/api/play", json={"index": 2, "key": second}).status_code == 200
    playing(second)
    assert web.post("/api/play", json={"keys": ["0123456789abcdef"]}).status_code == 404
    assert web.post("/api/play", json={"action": "stop everything"}).status_code == 400
    assert web.post("/api/play", json={"action": "stop"}).status_code == 200      # the dashboard's ■ button
    assert web.get("/api/state").json["song"] is None
    assert web.post("/api/volume", json={"change": 10}).status_code in (200, 503)    # 503: no speaker here
    assert web.post("/api/volume", json={"change": True}).status_code == 400


def test_music():
    music = Path(config.MUSIC_DIR)
    for name in ("Tum Hi Ho - Arijit Singh.wav", "तेरा गाना - कोई.wav"):
        with wave.open(str(music / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(bytes(16000 * 60))
    start = subprocess.Popen

    def silent(args, **kw):              # no speaker here
        return start([args[0], "--ao=null", *args[1:]], **kw)
    hub.subprocess.Popen = silent
    try:
        hub.play_files(sorted(hub.scan_music()))
        deadline = time.time() + 20
        while not hub.music_is_playing():
            assert time.time() < deadline, "mpv didn't start or answer"
            time.sleep(0.2)
        assert hub.music_info()["title"] == "Tum Hi Ho", hub.music_info()
        hub.music_control("next")
        time.sleep(1)
        assert hub.music_info()["title"] == "तेरा गाना", hub.music_info()
        hub.music_control("pause")
        assert not hub.music_is_playing()
        began = time.time()
        assert all(hub.mpv_send("get_property", "pause") for _ in range(50)), "a reply went missing"
        print("50 player requests:", round(time.time() - began, 2), "s")
        assert hub.search_songs("tum hee ho", hub.scan_music())
        check_clicks(hub.app.test_client())
        hub.stop_music()
        assert hub.mpv_send("get_property", "pause") is None
    finally:
        hub.subprocess.Popen = start


def make_video(path, codec, audio, rate=25, seconds=40):
    """A clip whose brightness says which second it is."""
    if av is None:                   # 32-bit Windows: the build machine's ffmpeg makes it
        level = f"floor(T)*6"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=s=640x360:r={rate}:d={seconds},format=rgb24,"
                        f"geq=r='{level}':g='{level}':b='{level}'", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
                        "-t", str(seconds), "-c:v", codec, "-pix_fmt", "yuv420p", "-c:a", audio, str(path)], check=True)
        return
    with av.open(str(path), "w") as file:
        picture = file.add_stream(codec, rate=rate)
        picture.width, picture.height, picture.pix_fmt = 640, 360, "yuv420p"
        sound = file.add_stream(audio, rate=44100)
        for i in range(seconds * rate):
            frame = av.VideoFrame.from_ndarray(np.full((360, 640, 3), i // rate * 6, "uint8"), format="rgb24")
            file.mux(picture.encode(frame))
        file.mux(picture.encode(None))
        silence = av.AudioFrame.from_ndarray(np.zeros((1, 1152 * 2), "int16"), format="s16", layout="stereo")
        silence.sample_rate = 44100
        resampler = av.AudioResampler(format=sound.format, layout="stereo", rate=44100,
                                      frame_size=sound.codec_context.frame_size or 1152)
        for i in range(seconds * 44100 // 1152):
            silence.pts = i * 1152
            for part in resampler.resample(silence):
                file.mux(sound.encode(part))
        file.mux(sound.encode(None))


def test_video():
    videos = Path(config.VIDEO_DIR)
    videos.mkdir(exist_ok=True)
    make_video(videos / "Kesariya (Official Video).mp4", "libx264", "aac")
    make_video(videos / "Old Wedding.avi", "mpeg4", "mp2")
    web, start = hub.app.test_client(), subprocess.Popen
    hub.subprocess.Popen = lambda args, **kw: start([args[0], "--ao=null", *args[1:]], **kw)     # no speaker here
    try:
        for command, title in ((hub.english_parse("play kesariya"), "Kesariya (Official Video)"),
                               (hindi.parse("ओल्ड वेडिंग का वीडियो चलाओ"), "Old Wedding"),
                               (hub.english_parse("play old wedding video"), "Old Wedding")):
            print(command, hub.run_tool(*command))
            deadline = time.time() + 20
            while not (hub.music_is_playing() and (hub.music_info() or {}).get("position", 0) > 0.5):
                assert time.time() < deadline, "the video's sound didn't start"
                time.sleep(0.2)
            song = web.get("/api/state").json["song"]
            assert song["video"] and song["title"] == title and "path" not in song, song
            part = web.get("/api/video/" + song["key"], headers={"Range": "bytes=0-99"})
            assert part.status_code == 206 and len(part.data) == 100, part.status
            assert web.get("/api/video/0123456789abcdef").status_code == 404
            assert web.get("/api/cover").mimetype == "image/jpeg"
            assert web.get("/api/cover/" + song["key"]).mimetype == "image/jpeg"
            assert web.get("/api/cover/0123456789abcdef").status_code == 404
            hub.mpv_send("seek", 20, "absolute")
            time.sleep(1)
            stream = web.get("/api/frames/" + song["key"], buffered=False)
            parts = iter(stream.response)
            for _ in range(20):
                jpeg = next(parts).split(b"\r\n\r\n", 1)[1]
            second = cv2.imdecode(np.frombuffer(jpeg, "uint8"), 1).mean() / 6
            heard = hub.mpv_send("get_property", "time-pos")["data"]
            stream.close()
            print(f"  picture from second {second:.1f}, sound at {heard:.1f}")
            assert abs(second - int(heard)) < 1.3, "picture and sound are apart"
        assert "videos" in hub.run_tool(*hub.english_parse("play videos")) or hub.HINDI
        assert hub.music_info()["count"] == 2
        hub.stop_music()
        assert web.get("/api/state").json["song"] is None
    finally:
        hub.subprocess.Popen = start


def test_camera():
    recorder = camera.Recorder()
    still = np.full((720, 1280, 3), 90, "uint8")
    now = 0.0
    for i in range(60):
        frame = still.copy()
        if 20 <= i < 40:
            frame[200:500, i * 20:i * 20 + 200] = 250
        moving = recorder.motion.seen(frame)
        assert not (i < 20 and moving), "motion in a still picture"
        recorder.add(frame, moving, now)
        now += 1 / camera.FPS
    assert recorder.clip, "motion didn't start a recording"
    recorder.close()
    clip = max(camera.CLIPS.glob("*/*.mp4"), key=lambda p: p.stat().st_mtime)
    video = cv2.VideoCapture(str(clip))
    frames = 0
    while video.read()[0]:
        frames += 1
    codec = int(video.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little")
    print("Clip:", clip, clip.stat().st_size, "bytes,", frames, "frames,", codec)
    assert frames > 40
    assert codec.lower() in ((b"h264", b"avc1") if camera.av else (b"mp4v", b"fmp4")), codec
    seconds = frames / video.get(cv2.CAP_PROP_FPS)
    assert abs(seconds - 56 / camera.FPS) < 0.5, f"plays at the wrong speed: {seconds} s"


def test_windows_calls():
    print("Battery:", winsys.battery(), hub.battery_text())
    print("Modern standby:", winsys.modern_standby())
    for part in (winsys.get_volume, lambda: winsys.soundbar_endpoints("x"),
                 lambda: winsys.soundbar_switch("no such soundbar", True)):
        try:
            print("Sound:", part())
        except Exception as error:       # no sound card here
            print("Sound:", repr(error))
    winsys.screen_power(False)
    winsys.screen_power(True)


def test_microphone_permission():
    import winreg
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged"
    assert not winsys.microphone_blocked(), "the installer should allow the microphone"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        winreg.SetValueEx(key, "Value", 0, winreg.REG_SZ, "Deny")
        try:
            assert winsys.microphone_blocked()
            hub.microphone_trouble(hub.sd.PortAudioError("test"))
            assert "blocking" in hub.get_state("status"), hub.get_state("status")
        finally:
            winreg.SetValueEx(key, "Value", 0, winreg.REG_SZ, "Allow")
    hub.microphone_heard(np.full((hub.BLOCK, 1), -32768, "int16"))      # sound again: the note goes away
    assert not hub.microphone["problem"] and hub.get_state("status").startswith("Say")


def get(url, data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    request = urllib.request.Request(url, body, {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError:
        return 0, b""


def wait_for(url, want):
    deadline = time.time() + 90
    while get(url)[0] != want:
        assert time.time() < deadline, f"{url}: wanted {want}, got {get(url)}"
        time.sleep(1)


def run(*args):
    return subprocess.Popen([str(HOME / "python" / "pythonw.exe"), str(HOME / "run.py"), *args], cwd=HOME)


def check_settings(dash):
    page = dash + "/settings"
    assert get(page)[0] == 200
    before = json.loads(get(dash + "/api/settings")[1])
    assert before["values"]["CITY"] == "Mohali" and len(before["hotspot_password"]) >= 8, before
    assert get(page, headers={"Host": "evil.example"})[0] == 403
    own = socket.gethostbyname(socket.gethostname())
    assert get(f"http://{own}:8000/settings")[0] == 403, "settings must not open over the network"
    assert get(f"http://{own}:8000/api/state")[0] == 200
    status, answer = get(dash + "/api/settings", {"LATITUDE": "x", "hotspot_password": "short"})
    assert status == 400 and set(json.loads(answer)["problems"]) == {"LATITUDE", "hotspot_password"}, answer
    status, answer = get(dash + "/api/settings/cities?q=Shimla")
    city = json.loads(answer)["cities"][0]
    print("City:", city)
    assert city["hindi"] == "शिमला", city
    start = json.loads(get(dash + "/api/settings/folders")[1])
    assert any(f["path"] == "C:\\" for f in start["folders"]), start
    songs = Path("C:\\मेरे गाने")
    songs.mkdir(exist_ok=True)
    (songs / "one.mp3").write_bytes(b"x")
    quoted = urllib.request.quote
    top = json.loads(get(dash + "/api/settings/folders?path=" + quoted("C:\\"))[1])
    assert not top["allowed"] and str(songs) in [f["path"] for f in top["folders"]], top
    inside = json.loads(get(dash + "/api/settings/folders?path=" + quoted(str(songs)))[1])
    assert inside["allowed"] and inside["songs"] == 1 and inside["above"] == "C:\\", inside
    for closed in ("C:\\", "C:\\Windows\\Media", "C:\\hall-hub\\data", str(Path.home()), "C:\\not there", r"\\other\share"):
        assert get(dash + "/api/settings", {"MUSIC_DIR": closed})[0] == 400, closed
    assert get(dash + "/api/settings", {
        "MUSIC_DIR": str(songs),
        "CITY": city["name"], "CITY_HINDI": city["hindi"], "LATITUDE": city["latitude"], "LONGITUDE": city["longitude"],
        "REPLY_LANGUAGE": "english", "hotspot_password": "new password 1"})[0] == 200
    time.sleep(4)
    wait_for(dash + "/api/state", 200)
    after = json.loads(get(dash + "/api/settings")[1])
    assert after["values"]["MUSIC_DIR"] == str(songs), after
    assert after["values"]["CITY"] == "Shimla" and after["hotspot_password"] == "new password 1", after
    deadline = time.time() + 60
    while "Hub: Hall hub ready." not in (HOME / "data" / "hub.log").read_text(encoding="utf-8"):
        assert time.time() < deadline, "the hub didn't start again in English"
        time.sleep(1)
    shared = ""
    while shared != str(songs):
        assert time.time() < deadline + 30, f"the new folder isn't shared: {shared}"
        shared = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding = [Text.Encoding]::UTF8; (Get-SmbShare Music).Path"],
                                capture_output=True, encoding="utf-8").stdout.strip()


def test_whole_thing():
    dash, cam = "http://127.0.0.1:8000", "http://127.0.0.1:8081/"
    photos = Path(config.GALLERY_DIR, "Goa trip")
    photos.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".jpg", np.zeros((10, 10, 3), "uint8"))[1].tofile(str(photos / "समुद्र 1.jpg"))
    run()
    wait_for(dash + "/api/state", 200)
    wait_for(cam, 401)
    password = (HOME / "data" / "camera-password.txt").read_text().strip()
    login = {"Authorization": "Basic " + base64.b64encode(f"hall:{password}".encode()).decode()}
    assert get(cam, headers=login)[0] == 200
    assert run().wait(20) == 0, "a second start should do nothing"
    listed = json.loads(get(dash + "/api/photos")[1])["photos"]
    assert "Goa trip/समुद्र 1.jpg" in listed, listed
    assert get(dash + "/photos/" + urllib.request.quote("Goa trip/समुद्र 1.jpg"))[0] == 200
    assert get(dash + "/songs")[0] == 200 and "songs" in json.loads(get(dash + "/api/songs")[1])
    deadline = time.time() + 60
    while (state := json.loads(get(dash + "/api/state")[1]))["status"] != "Voice assistant off":
        assert time.time() < deadline, state["status"]
        time.sleep(1)
    assert state["voice"] is False
    log = (HOME / "data" / "hub.log").read_text(encoding="utf-8")
    assert "voice assistant is off" in log and "Wake phrase" not in log, "nothing may listen to the microphone"
    own = socket.gethostbyname(socket.gethostname())
    assert get(f"http://{own}:8000/")[0] == 200, "phones and Macs must reach the dashboard"
    assert get(dash + "/api/gallery", {"folder": r"\\somewhere\share"})[0] == 400
    assert get(dash + "/api/gallery", {"folder": r"C:\Windows"})[0] == 400
    assert get(dash + "/api/gallery", {"folder": str(photos)})[0] == 200
    check_settings(dash)
    time.sleep(15)                       # long enough for a crash loop to show
    assert "ended with code" not in (HOME / "data" / "run.log").read_text(encoding="utf-8"), "something crashed"
    subprocess.run(["cmd", "/c", str(HOME / "restart.bat")], check=True, stdin=subprocess.DEVNULL)
    time.sleep(8)
    wait_for(dash + "/api/state", 200)
    assert run("--stop").wait(30) == 0
    time.sleep(3)
    assert get(dash)[0] == 0 and get(cam)[0] == 0, "still running after stop"


failed = 0
for name, test in list(globals().items()):
    if name.startswith("test_"):
        print("-----", name, flush=True)
        try:
            test()
            print("ok", flush=True)
        except Exception:
            import traceback
            traceback.print_exc()
            failed += 1
sys.exit(1 if failed else 0)
