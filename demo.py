"""Sample songs and videos played by the real hub and mpv (no speaker here), for pictures."""
import sys, time, pathlib, shutil, subprocess, threading, json
sys.path.insert(0, r"C:\hall-hub")
import numpy as np, cv2, av, hub, config, winsys
from flask import request
W = r"C:\Windows\Web\Wallpaper"
pics, music, videos = (pathlib.Path(p) for p in (config.GALLERY_DIR, config.MUSIC_DIR, config.VIDEO_DIR))
for p in (pics, music, videos): p.mkdir(exist_ok=True)
for i, f in enumerate((r"Theme1\img1", r"Theme1\img13", r"Theme2\img7", r"Theme2\img8", r"Theme1\img2")): shutil.copy(rf"{W}\{f}.jpg", pics / f"photo {i}.jpg")
def clip(path, source, codec, audio):
    big = cv2.resize(cv2.imread(source), (1600, 1000))
    with av.open(str(path), "w") as f:
        v = f.add_stream(codec, rate=25, options={"preset": "veryfast", "crf": "20"} if codec == "libx264" else {}); v.width, v.height, v.pix_fmt = 1280, 720, "yuv420p"
        if codec != "libx264": v.bit_rate = 6_000_000
        a = f.add_stream(audio, rate=44100)
        for i in range(25 * 40):
            x, y = int(i * .3), int(i * .25)
            f.mux(v.encode(av.VideoFrame.from_ndarray(np.ascontiguousarray(big[y:y + 720, x:x + 1280]), format="bgr24")))
        f.mux(v.encode(None))
        r = av.AudioResampler(format=a.format, layout="stereo", rate=44100, frame_size=a.codec_context.frame_size or 1152)
        for i in range(40 * 44100 // 1152):
            s = av.AudioFrame.from_ndarray(np.zeros((1, 2304), "int16"), format="s16", layout="stereo"); s.sample_rate = 44100; s.pts = i * 1152
            for q in r.resample(s): f.mux(a.encode(q))
        f.mux(a.encode(None))
clip(videos / "Beach holiday.mp4", rf"{W}\Theme1\img1.jpg", "libx264", "aac")
clip(videos / "Old trip.avi", rf"{W}\Theme2\img8.jpg", "mpeg4", "mp2")
with av.open(str(music / "Tum Hi Ho - Arijit Singh.mp3"), "w") as f:
    a = f.add_stream("mp3", rate=44100); r = av.AudioResampler(format=a.format, layout="stereo", rate=44100, frame_size=1152)
    for i in range(60 * 44100 // 1152):
        s = av.AudioFrame.from_ndarray(np.zeros((1, 2304), "int16"), format="s16", layout="stereo"); s.sample_rate = 44100; s.pts = i * 1152
        for q in r.resample(s): f.mux(a.encode(q))
    f.mux(a.encode(None))
im = cv2.imread(rf"{W}\Theme1\img13.jpg"); h, w = im.shape[:2]; n = min(h, w); cv2.imwrite(str(music / "cover.jpg"), cv2.resize(im[(h-n)//2:(h+n)//2, (w-n)//2:(w+n)//2], (700, 700)))
start = subprocess.Popen
hub.subprocess.Popen = lambda args, **k: start([args[0], "--ao=null", *args[1:]], **k)
hub.save_todo(["Milk", "Call the plumber", "Electricity bill"])
hub.TODO_TIMES.write_text(json.dumps({k: time.time() - 3600 * n for n, k in enumerate(["Milk", "Call the plumber", "Electricity bill"], 1)}), encoding="utf-8")
hub.winsys.speaker_names = lambda: ["JBL Bar 2.1"]
hub.socket.gethostname = lambda: "hallhub"
hub.set_state(status="Say “Hey Magic”", online=True)
threading.Thread(target=hub.weather_loop, daemon=True).start()
@hub.app.route("/demo", methods=["POST"])
def demo():
    print(hub.run_tool(*hub.english_parse(request.json["say"])), flush=True); return "ok"
print("ready", flush=True)
hub.app.run(port=8000, threaded=True)
