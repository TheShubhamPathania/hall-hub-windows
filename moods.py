"""Works out a song's mood by listening to it, with no internet.

Open source models from the Music Technology Group (Universitat Pompeu Fabra) do this with
onnxruntime: one turns the sound into numbers, the others turn those into moods. Their licence,
CC BY-NC-SA 4.0, allows use at home but not in something that is sold.
"""
import importlib.util
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent / "models" / "mood"
LISTENER = FOLDER / "discogs-effnet-bsdynamic-1.onnx"
THEMES, PARTY, RELAXED = (FOLDER / f"{name}-discogs-effnet-1.onnx" for name in ("mtg_jamendo_moodtheme", "mood_party", "mood_relaxed"))
LOVE, MELANCHOLIC, ROMANTIC, SAD = 31, 33, 43, 44     # places in THEMES' list of 56
RATE, FRAME, HOP, BANDS, PATCH = 16000, 512, 256, 96, 128
PARTS, PART_SECONDS = 3, 10          # it hears three parts of the song, 10 seconds each


def available():
    return all(file.is_file() for file in (LISTENER, THEMES, PARTY, RELAXED))


def read_sound(path):
    """Parts from the middle of the song, as 16 kHz mono samples."""
    if importlib.util.find_spec("av") is None:       # 32-bit Windows
        return read_with_player(path)
    import av
    with av.open(str(path)) as file:
        stream = file.streams.audio[0]
        length = float(file.duration or 0) / 1_000_000
        parts = []
        for i in range(PARTS) if length > 2 * PARTS * PART_SECONDS else (None,):
            if i is not None:
                file.seek(int(length * (i + 1) / (PARTS + 1) * 1_000_000))
            resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
            want, got = RATE * PART_SECONDS * (1 if i is not None else PARTS), []
            for frame in file.decode(stream):
                frame.pts = None
                got += [out.to_ndarray().ravel() for out in resampler.resample(frame)]
                if sum(map(len, got)) >= want:
                    break
            if got:
                parts.append(np.concatenate(got)[:want])
    return parts


def read_with_player(path):
    """read_sound() with the music player, which writes each part to a .wav file."""
    import mutagen
    import winsys
    try:
        length = mutagen.File(path).info.length
    except Exception:                    # not a kind mutagen knows, or damaged; mutagen has many error types
        length = 0
    long = length > 2 * PARTS * PART_SECONDS
    starts = [length * (i + 1) / (PARTS + 1) for i in range(PARTS)] if long else [0]
    parts = []
    with tempfile.TemporaryDirectory() as folder:
        for i, start in enumerate(starts):
            out = Path(folder, f"{i}.wav")
            subprocess.run([str(winsys.MPV), "--no-config", "--no-video", "--really-quiet", "--ao=pcm", f"--ao-pcm-file={out}",
                            "--audio-channels=mono", f"--audio-samplerate={RATE}", "--audio-format=s16",
                            f"--start={start:.1f}", f"--length={PART_SECONDS if long else PART_SECONDS * PARTS}", str(path)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=300, creationflags=winsys.NO_WINDOW)
            try:
                with wave.open(str(out)) as sound:
                    samples = np.frombuffer(sound.readframes(sound.getnframes()), "int16")
            except (OSError, EOFError, wave.Error):      # the player couldn't read the song
                continue
            if len(samples):
                parts.append(samples.astype("float32") / 32768)
    return parts


@lru_cache
def mel_filters():
    """The models were trained with this exact filter bank (Slaney's mel scale, equal-area triangles)."""
    def to_mel(hz):
        return np.where(hz < 1000, hz * 3 / 200, 15 + np.log(np.maximum(hz, 1) / 1000) * 27 / np.log(6.4))

    def to_hz(mel):
        return np.where(mel < 15, mel * 200 / 3, 1000 * np.exp((mel - 15) * np.log(6.4) / 27))
    edges = to_hz(np.linspace(0, to_mel(np.float64(RATE / 2)), BANDS + 2))
    bins = np.linspace(0, RATE / 2, FRAME // 2 + 1)
    up = (bins - edges[:-2, None]) / np.diff(edges)[:-1, None]
    down = (edges[2:, None] - bins) / np.diff(edges)[1:, None]
    return np.maximum(0, np.minimum(up, down)) * (2 / (edges[2:] - edges[:-2]))[:, None]


def spectrogram(sound):
    frames = np.lib.stride_tricks.sliding_window_view(sound, FRAME)[::HOP]
    power = np.abs(np.fft.rfft(frames * np.hanning(FRAME), axis=1)) ** 2
    return np.log10(1 + 10000 * power @ mel_filters().T).astype("float32")


@lru_cache
def model(path):
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1     # leave the processor to the voice assistant and camera
    return onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def moods(path):
    """{"party", "relaxing", "romantic", "sad"}: those that fit how the song sounds.

    Tried on 30 well-known Hindi, Punjabi and English songs: party and slow songs are told apart
    well, but love songs and sad ones often sound the same, so many get both."""
    patches = []
    for sound in read_sound(path):
        mel = spectrogram(sound) if len(sound) >= FRAME else ()
        patches += [mel[i:i + PATCH] for i in range(0, len(mel) - PATCH + 1, PATCH)]
    if not patches:
        return set()
    listener = model(LISTENER)
    heard = listener.run(["embeddings"], {listener.get_inputs()[0].name: np.stack(patches)})[0]

    def judge(file):
        return model(file).run(None, {model(file).get_inputs()[0].name: heard})[0].mean(axis=0)
    party, relaxed, themes = judge(PARTY)[1], judge(RELAXED)[1], judge(THEMES)
    fits = {"party": party >= 0.85, "relaxing": party < 0.5 and relaxed >= 0.9,
            "romantic": party < 0.6 and themes[LOVE] + themes[ROMANTIC] >= 0.15,
            "sad": party < 0.5 and themes[MELANCHOLIC] + themes[SAD] >= 0.13}
    return {mood for mood, fit in fits.items() if fit}
