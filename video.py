"""Pictures from video files: a thumbnail, and a live stream of frames for formats the browser
can't show by itself (old .avi and .wmv files, iPhone HEVC and so on). The sound always comes
from the music player; these frames follow its position."""
import threading
import time

import cv2
import numpy as np

try:
    import av                        # not on 32-bit Windows, where OpenCV reads the videos instead
except ImportError:
    av = None

FPS = 20
WIDTH = 960                              # plenty for the gallery, and light on the processor
streams = threading.BoundedSemaphore(2)  # the laptop's screen and one phone


def picture(frame, width):
    """A decoded frame as a JPEG, no wider than width and the right way up."""
    scale = min(1, width / max(frame.width, frame.height))
    image = frame.to_ndarray(format="bgr24", width=max(2, int(frame.width * scale) // 2 * 2),
                             height=max(2, int(frame.height * scale) // 2 * 2))
    turns = round((getattr(frame, "rotation", 0) or 0) / 90) % 4     # phones store upright videos sideways
    if turns:
        image = np.ascontiguousarray(np.rot90(image, turns))
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def small_jpeg(image, width):
    scale = min(1, width / max(image.shape[:2]))
    if scale < 1:
        image = cv2.resize(image, (int(image.shape[1] * scale), int(image.shape[0] * scale)), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def thumbnail(path):
    """One frame from a little way in (the first one is often black), or None."""
    if av is None:
        file = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)     # it turns phone videos upright by itself
        try:
            count = file.get(cv2.CAP_PROP_FRAME_COUNT)
            if count > 10:
                file.set(cv2.CAP_PROP_POS_FRAMES, count // 10)
            ok, image = file.read()
            return small_jpeg(image, 640) if ok else None
        finally:
            file.release()
    with av.open(str(path)) as file:
        if not file.streams.video:
            return None
        if file.duration:
            file.seek(file.duration // 10 + (file.start_time or 0))
        for frame in file.decode(file.streams.video[0]):
            return picture(frame, 640)
    return None


def frames(path, where):
    """JPEG frames in step with the player. where() gives (seconds, paused), or None once the
    player has moved on to something else."""
    if av is None:
        yield from opencv_frames(path, where)
        return
    with av.open(str(path)) as file:
        stream = file.streams.video[0]
        stream.thread_type = "AUTO"
        begin = (file.start_time or 0) / av.time_base
        decoded = file.decode(stream)
        catching_up, sent = False, None
        while True:
            now = where()
            if now is None:
                return
            position, paused = now
            if paused and sent is not None:
                time.sleep(0.1)
                continue
            frame = next(decoded, None)
            if frame is None:            # past the last picture: wait for the sound to end, or a skip back
                time.sleep(0.2)
                if sent is not None and position < sent - 1:
                    file.seek(int((position + begin) * av.time_base))
                    decoded, catching_up, sent = file.decode(stream), True, None
                continue
            if frame.time is None:
                continue
            at = frame.time - begin
            if at > position + 1 or (at < position - 3 and not catching_up):     # the player skipped
                file.seek(int((position + begin) * av.time_base))
                decoded, catching_up, sent = file.decode(stream), True, None
                frame = next(decoded, None)
                if frame is None or frame.time is None:
                    continue
                at = frame.time - begin
            if at < position - 0.1 and sent is not None or at < position - 0.5:
                continue                 # late: skip it
            catching_up = False
            if sent is not None and 0 <= at - sent < 0.9 / FPS:
                continue
            if at > position:
                time.sleep(min(at - position, 0.5))
            sent = at
            yield picture(frame, WIDTH)


def opencv_frames(path, where):
    """frames() with OpenCV, for 32-bit Windows."""
    file = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    try:
        sent, jumped = None, -10.0
        while True:
            now = where()
            if now is None:
                return
            position, paused = now
            if paused and sent is not None:
                time.sleep(0.1)
                continue
            at = file.get(cv2.CAP_PROP_POS_MSEC) / 1000           # when the next frame is
            skipped = at > position + 1 or at < position - 3
            if (sent is None or skipped) and time.monotonic() - jumped > 2:     # the start, or the player skipped
                file.set(cv2.CAP_PROP_POS_MSEC, position * 1000)      # it may land a little early: late ones are skipped
                jumped, at = time.monotonic(), file.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if at > position:
                time.sleep(min(at - position, 0.5))
                continue
            ok, image = file.read()
            if not ok:                   # past the last picture: wait for the sound to end, or a skip back
                time.sleep(0.2)
                if sent is not None and position < sent - 1:
                    file.set(cv2.CAP_PROP_POS_MSEC, position * 1000)
                continue
            if at < position - 0.5 and sent is not None or sent is not None and 0 <= at - sent < 0.9 / FPS:
                continue                 # late, or more pictures a second than needed: skip it
            sent = at
            yield small_jpeg(image, WIDTH)
    finally:
        file.release()
