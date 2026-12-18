"""Security camera: records clips when something moves, deletes old ones, and shows the live
picture at http://<laptop>:8081 (user "hall", password in data/camera-password.txt)."""
import collections
import datetime
import hmac
import logging
import threading
import time
from fractions import Fraction
from pathlib import Path

import cv2
from flask import Flask, Response, request

import config
import settings                      # noqa: F401  (applies the Settings screen's choices)

BASE = Path(__file__).resolve().parent
PASSWORD_FILE = BASE / "data" / "camera-password.txt"
CLIPS = Path(config.RECORDINGS_DIR)
FPS = 8
SIZE = (1280, 720)
SMALL = (320, 180)                   # motion is looked for in a small copy, to save the processor
BEFORE = 2 * FPS                     # frames kept from before the motion started
QUIET_SECONDS = 30                   # a clip ends after this long with nothing moving
MAX_CLIP_SECONDS = 600               # then a new file starts, so a power cut loses little

newest = {"frame": None, "id": 0}
fresh = threading.Condition()


class Motion:
    """Compares each frame with a slowly updated picture of the empty hall."""

    def __init__(self):
        self.background = None

    def seen(self, frame):
        small = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(frame, SMALL), cv2.COLOR_BGR2GRAY), (9, 9), 0)
        if self.background is None:
            self.background = small.astype("float32")
            return False
        changed = cv2.absdiff(small, cv2.convertScaleAbs(self.background))
        cv2.accumulateWeighted(small, self.background, 0.05)
        return cv2.countNonZero(cv2.threshold(changed, 25, 255, cv2.THRESH_BINARY)[1]) >= config.MOTION_PIXELS


try:
    import av                        # not on 32-bit Windows
except ImportError:
    av = None


def new_clip_path():
    day = CLIPS / time.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    return day / time.strftime("%H-%M-%S.mp4")


class Clip:
    """One .mp4 in H.264, which iPhones and Macs play. It's written so that it still plays if
    the power goes off halfway."""

    def __init__(self, size, start):
        self.path = new_clip_path()
        self.start, self.last = start, -1
        self.file = av.open(str(self.path), "w", options={"movflags": "hybrid_fragmented"})
        self.video = self.file.add_stream("libx264", rate=FPS, options={"preset": "veryfast", "crf": "26"})
        self.video.width, self.video.height = size
        self.video.pix_fmt = "yuv420p"
        self.video.codec_context.time_base = Fraction(1, 1000)
        self.video.codec_context.gop_size = 5 * FPS
        print("Recording", self.path, flush=True)

    def write(self, image, when):
        frame = av.VideoFrame.from_ndarray(image, format="bgr24")
        self.last = max(self.last + 1, round((when - self.start) * 1000))     # milliseconds
        frame.pts, frame.time_base = self.last, Fraction(1, 1000)
        self.file.mux(self.video.encode(frame))

    def close(self):
        self.file.mux(self.video.encode(None))
        self.file.close()
        print("Recording finished", flush=True)


class OpenCVClip:
    """32-bit Windows has no PyAV, so OpenCV writes the clip: MPEG-4 video, which a Mac's
    QuickTime and VLC play. A clip cut off by a power cut doesn't play, so clips are kept short."""
    MAX_SECONDS = 120

    def __init__(self, size, start):
        self.path = new_clip_path()
        self.start, self.written = start, 0
        self.file = cv2.VideoWriter(str(self.path), cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*"mp4v"), FPS, size)
        if not self.file.isOpened():
            raise OSError(f"Can't write {self.path}")
        print("Recording", self.path, flush=True)

    def write(self, image, when):
        # a constant frame rate: repeat a frame for a gap, so the clip keeps time with the clock
        for _ in range(round((when - self.start) * FPS) + 1 - self.written):     # none when ahead
            self.file.write(image)
            self.written += 1

    def close(self):
        self.file.release()
        print("Recording finished", flush=True)


class Recorder:
    def __init__(self):
        self.motion = Motion()
        self.before = collections.deque(maxlen=BEFORE)
        self.clip = None
        self.last_motion = self.started = 0

    def add(self, frame, moving, now):
        if moving:
            self.last_motion = now
        longest = MAX_CLIP_SECONDS if av else OpenCVClip.MAX_SECONDS
        if self.clip and (now - self.last_motion > QUIET_SECONDS or now - self.started > longest):
            self.close()
        if moving and not self.clip:
            self.started = now
            self.clip = (Clip if av else OpenCVClip)((frame.shape[1], frame.shape[0]), self.before[0][1] if self.before else now)
            while self.before:
                self.clip.write(*self.before.popleft())
        if self.clip:
            self.clip.write(frame, now)
        else:
            self.before.append((frame, now))

    def close(self):
        clip, self.clip = self.clip, None
        self.before.clear()
        if clip:
            clip.close()


def open_camera():
    camera = cv2.VideoCapture(config.CAMERA_NUMBER, cv2.CAP_DSHOW)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, SIZE[0])
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, SIZE[1])
    return camera


def stamp(frame):
    text = "HALL  " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for colour, width in (((0, 0, 0), 4), ((255, 255, 255), 1)):
        cv2.putText(frame, text, (12, frame.shape[0] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.7, colour, width, cv2.LINE_AA)


def capture():
    """Frames from the webcam until it stops giving any."""
    camera = open_camera()
    recorder = Recorder()
    try:
        if not camera.isOpened():
            print("No webcam found, or another program is using it", flush=True)
            return
        print("Camera on", flush=True)
        due = time.monotonic()
        while camera.grab():
            now = time.monotonic()
            if now < due:
                continue
            due = max(due + 1 / FPS, now)
            ok, frame = camera.retrieve()
            if not ok:
                break
            moving = recorder.motion.seen(frame)     # before the clock is drawn on
            stamp(frame)
            recorder.add(frame, moving, now)
            with fresh:
                newest["frame"], newest["id"] = frame, newest["id"] + 1
                fresh.notify_all()
        print("The webcam stopped", flush=True)
    finally:
        recorder.close()
        camera.release()


def delete_old_clips():
    while True:
        limit = time.time() - config.KEEP_RECORDINGS_DAYS * 86400
        for clip in CLIPS.glob("*/*.mp4"):
            try:
                if clip.stat().st_mtime < limit:
                    clip.unlink()
                    if not any(clip.parent.iterdir()):
                        clip.parent.rmdir()
            except OSError as error:
                print("Couldn't delete", clip, error, flush=True)
        time.sleep(3600)


app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.WARNING)


@app.before_request
def sign_in():
    try:
        password = PASSWORD_FILE.read_text(encoding="ascii").strip()
    except OSError:
        password = ""
    given = request.authorization
    if not (password and given and given.username == "hall"
            and hmac.compare_digest((given.password or "").encode(), password.encode())):
        return Response("Sign in with user hall and the camera password.", 401,
                        {"WWW-Authenticate": 'Basic realm="Hall camera"'})


@app.route("/")
def page():
    return ("<!doctype html><meta name=viewport content='width=device-width'><title>Hall camera</title>"
            "<body style='margin:0;background:#000'><img src=/stream style='width:100%' alt='Live camera'>")


@app.route("/stream")
def stream():
    def frames():
        last = 0
        while True:
            with fresh:
                fresh.wait_for(lambda: newest["id"] != last, timeout=10)
                if newest["id"] == last:
                    continue
                frame, last = newest["frame"], newest["id"]
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n"
            time.sleep(0.2)              # 5 pictures a second at most
    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


def main():
    CLIPS.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=delete_old_clips, daemon=True).start()
    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=8081, threaded=True, use_reloader=False),
                     daemon=True).start()
    while True:
        capture()
        time.sleep(15)


if __name__ == "__main__":
    main()
