"""Sorts the songs and videos by itself: artist, genre, years, mood, listening time, skips and newest.
New files are found and sorted on their own. The files themselves are never moved or changed.

Artist names are hard for speech recognition: the English model hears "Karan Aujla" as "curran or
glass", while the Hindi one gets it nearly right. So what both models heard is compared with the
artists and songs that are really in the music folder.
"""
import difflib
import json
import os
import re
import threading
import time
from pathlib import Path

import hindi

DATA = Path(__file__).resolve().parent / "data"
INDEX_FILE = DATA / "library.json"       # tags read from the song files, so they're read once
PLAYS_FILE = DATA / "plays.json"         # {song: {"plays", "seconds", "skips", "last"}}
SOUNDS_FILE = DATA / "sounds.json"       # {song: [stamp, [moods]]} worked out by moods.py from the sound
MOODS_FILE = DATA / "moods.json"         # {song: [moods]} said by voice: "mark this song as romantic"
lock = threading.Lock()

# mood -> words that mean it, in a request, genre, album or folder name
MOODS = {
    "romantic": "romantic romance love pyar pyaar ishq mohabbat रोमांटिक रोमांस लव प्यार इश्क मोहब्बत",
    "sad": "sad heartbreak breakup dard सैड दर्द दुखी उदास",
    "party": "party dance club bhangra पार्टी डांस भांगड़ा",
    "devotional": "devotional bhajan bhakti aarti gurbani shabad spiritual भजन भक्ति आरती गुरबानी शबद",
    "relaxing": "relaxing relax calm chill peaceful soft lofi sukoon रिलैक्स सुकून शांत",
    "workout": "workout gym exercise running वर्कआउट जिम",
}
# words in a song's own name that say its mood clearly enough
TITLE_MOODS = {
    "romantic": "romantic love pyar pyaar ishq mohabbat mohabbatein sanam jaanam janam humsafar valentine",
    "sad": "sad breakup heartbreak judaai bewafa dard tanhai",
    "party": "party dance dj bhangra",
    "devotional": "bhajan aarti chalisa mantra shabad gurbani hanuman krishna hare shiv ganesh waheguru keshavam",
    "relaxing": "lofi relaxing",
    "workout": "workout gym",
}
# words of a request that aren't part of a name
FILLER = set("play please put on some the a an any me my song songs track tracks music by of from all give get "
             "video videos listen to i want hear can you for good nice singer artist something let us only now sung".split())
HINDI_FILLER = {hindi.normalise(w) for w in (
    "ले लिए लीड प्ले प्लीज गाना गाने गानों सॉन्ग सॉंग सॉंस सॉन्ग्स म्यूजिक का के की को चलाओ चला दो बजाओ बजा सुनाओ सुना लगाओ लगा "
    "वीडियो बाई बाय मुझे कोई कुछ अच्छे सारे है वाला वाले").split()}
CUE = re.compile(r"\b(play|songs?|music|tracks?|listen|hear)\b|^(please|put on)\b")
HINDI_CUE = re.compile(r"चला|बजा|सुना|लगा|गान|सॉन्ग|सॉंग|सॉंस|म्यूजिक|^(प्ले|ले|लिए|लीड|प्लीज)\b")
JUNK = re.compile(r"\b(www\.)?[\w-]+\.(com|in|net|org|info|co|pk|me|fm|io)\b", re.I)     # download sites in tags


def simplify(text):
    """Make spellings comparable: 'Tum Hee Hoo' and 'tum hi ho' both become 'tum hi ho'."""
    if hindi.has_hindi(text):
        text = hindi.transliterate(text)
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text.lower().replace("_", " "))
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    for old, new in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ph", "f"), ("w", "v"), ("z", "j")):
        text = text.replace(old, new)
    return " ".join(text.split())


def words_of(text):
    return {simplify(w) for w in text.split()} - {""}


MOOD_WORDS = {mood: words_of(text) for mood, text in MOODS.items()}
TITLE_WORDS = {mood: words_of(text) for mood, text in TITLE_MOODS.items()}


ERAS = {simplify(w) for w in "old sixties seventies eighties nineties 60s 70s 80s 90s".split()}


def load(file):
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def store(file, data):
    part = file.with_suffix(".part")     # so a power cut can't leave half a file
    part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(part, file)


# ---------- what the song files say ----------

def read_tags(path):
    """[title, artist, album, genre, year], each "" when the file doesn't say."""
    try:
        import mutagen
        tags = mutagen.File(path, easy=True)
        return [JUNK.sub("", str((tags.get(name) or [""])[0])).strip(" -|") for name in ("title", "artist", "album", "genre", "date")]
    except Exception:                    # a bad file must never stop the hub; mutagen has many error types
        return [""] * 5


def split_name(stem):
    """'03 - Tum Hi Ho - Arijit Singh' -> ('Tum Hi Ho', 'Arijit Singh')."""
    stem = re.sub(r"^\s*\d{1,2}\s*[-._)]\s*", "", stem).replace("_", " ").strip()
    title, _, artist = stem.partition(" - ")
    return title.strip() or stem, artist.strip()


def split_artists(text):
    return [a.strip() for a in re.split(r"\s*(?:,|;|/|&|\bfeat\.?|\bft\.?|\bx\b|\band\b)\s*", text, flags=re.I) if a.strip()]


def years(date):
    """'1994-05-02' -> {"nineties", "90s", "old"}."""
    match = re.match(r"(19|20)(\d)\d", date)
    if not match:
        return set()
    names = {"196": "sixties", "197": "seventies", "198": "eighties", "199": "nineties", "200": "twothousands"}
    old = {"old"} if int(match.group(0)) < 2005 else {"new"}
    return old | {simplify(names.get(match.group(0)[:3], "")), match.group(2) + "0s"} - {""}


def songs(paths, roots):
    """[{path, title, artists, about...}] for these files. Only new or changed files are opened."""
    with lock:
        known, fresh, changed = load(INDEX_FILE), {}, False
        for path in paths:
            try:
                info = path.stat()
                stamp = [info.st_mtime, info.st_size]
            except OSError:
                continue
            entry = known.get(str(path))
            if not entry or entry[0] != stamp:
                entry, changed = [stamp, info.st_ctime, *read_tags(path)], True    # ctime: when it was copied here
            fresh[str(path)] = entry
        if changed:
            store(INDEX_FILE, {**known, **fresh})
    said, sounds = load(MOODS_FILE), load(SOUNDS_FILE)
    tagged = {simplify(a) for entry in fresh.values() for a in split_artists(entry[3])}
    found = []
    for name, (stamp, added, title, artist, album, genre, date) in fresh.items():
        path = Path(name)
        file_title, file_artist = split_name(path.stem)
        if simplify(file_title) in tagged and file_artist:       # "Karan Aujla - Softly"
            file_title, file_artist = file_artist, file_title
        folders = next((path.relative_to(r).parts[:-1] for r in map(Path, roots) if r in path.parents), ())
        found.append({"path": path, "title": title or file_title, "file_title": file_title,
                      "artists": split_artists(artist) + split_artists(file_artist), "folders": folders,
                      "about": {simplify(w) for text in (genre, album, *folders) for w in re.split(r"[\s/,;&-]+", text)} - {""} | years(date),
                      "stamp": stamp, "added": added, "genre": genre, "year": (re.match(r"\d{4}", date) or [""])[0], "sound": set(sounds[name][1]) if sounds.get(name, [0])[0] == stamp else None,
                      "moods": set(said.get(name, ()))})
    return found


def song_moods(song):
    if song["moods"]:                    # what somebody said wins over any guess
        return song["moods"]
    by_tag = {mood for mood, words in MOOD_WORDS.items() if words & song["about"]}
    if by_tag:
        return by_tag
    title = set(simplify(song["title"] + " " + song["file_title"]).split())
    return {mood for mood, words in TITLE_WORDS.items() if words & title} or song["sound"] or set()


def mood_of(words):
    """The mood these request words name, or None."""
    return next((mood for mood, names in MOOD_WORDS.items() if names & set(words)), None)


def mark(path, mood):
    with lock:
        said = load(MOODS_FILE)
        said[str(path)] = [mood]
        store(MOODS_FILE, said)


# ---------- finding what was asked for ----------

def request_words(heard):
    """The words that may be a name, from what each speech model heard: [[...], [...]]."""
    english = [simplify(w) for w in heard.get("en", "").lower().split() if w not in FILLER]
    spoken = hindi.normalise(heard.get("hi", ""))
    other = [simplify(w) for w in spoken.split() if w not in HINDI_FILLER]
    return [[w for w in words if w] for words in (english, other)]


def asks_for_music(heard):
    return bool(CUE.search(heard.get("en", "").lower()) or HINDI_CUE.search(hindi.normalise(heard.get("hi", ""))))


def likeness(name, heard_words):
    """0 to 1: how well a name fits some run of words in what was heard."""
    name = simplify(name)
    size, target = len(name.split()), name.replace(" ", "")
    if not target:
        return 0
    best = 0
    for words in heard_words:
        for length in range(max(1, size - 1), size + 2):
            for i in range(len(words) - length + 1):
                best = max(best, difflib.SequenceMatcher(None, target, "".join(words[i:i + length])).ratio())
    # short and one-word names look like many other words, so they have to fit better
    need = 1 if len(target) < 4 else 0.88 if size == 1 else 0.8
    return best if best >= need else 0


def find(heard, library, sure=False):
    """What was asked for, as (kind, name, songs), or None.
    kind: "song", "artist", "mood" or "genre" (any genre or folder name, such as Punjabi).
    sure: nobody said "play" or "song", so only a name that fits all the words counts."""
    words = request_words(heard)
    if sure:
        names = {simplify(n): (kind, n, s) for s in library for kind, n in
                 [("song", s["title"]), ("song", s["file_title"]), *(("artist", a) for a in s["artists"])]}
        for group in words:
            for name, (kind, shown, song) in names.items():
                if len(name) >= 5 and difflib.SequenceMatcher(None, name.replace(" ", ""), "".join(group)).ratio() >= 0.9:
                    return kind, shown, [song] if kind == "song" else [s for s in library if shown in s["artists"]]
        return None
    if not any(words):
        return None
    mood = next((m for m in map(mood_of, words) if m), None)
    artists = {}
    for song in library:
        for artist in song["artists"]:
            artists.setdefault(simplify(artist), artist)
        for folder in song["folders"]:       # folders are often named after the singer
            artists.setdefault(simplify(folder), folder)
    score, artist = max(((likeness(a, words), a) for a in artists), default=(0, ""))
    if mood and (mood_of(artist.split()) or not score):      # a folder called "Romantic" isn't a singer
        score = 0
    theirs = [s for s in library if artist in [simplify(a) for a in (*s["artists"], *s["folders"])]] if score else []
    titles = [(max(likeness(s["title"], words), likeness(s["file_title"], words)), i) for i, s in enumerate(theirs or library)]
    title_score, best = max(titles, default=(0, 0))
    if theirs:
        title = simplify(theirs[best]["title"])
        if title_score and title not in artist and artist not in title:
            return "song", theirs[best]["title"], [theirs[best]]
        if mood:
            theirs = [s for s in theirs if mood in song_moods(s)] or theirs
        sings = any(artist in map(simplify, s["artists"]) for s in theirs)
        return "artist" if sings else "genre", artists[artist], theirs      # or a folder, such as Punjabi
    if mood and any(w and set(w) <= MOOD_WORDS[mood] for w in words):
        return "mood", mood, [s for s in library if mood in song_moods(s)]
    if title_score:
        return "song", library[best]["title"], [library[best]]
    if mood:
        return "mood", mood, [s for s in library if mood in song_moods(s)]
    for group in words:
        matches = [s for s in library if group and set(group) <= s["about"]]
        if matches:
            return "genre", " ".join(group), matches
    if words[0] and set(words[0]) <= ERAS:       # no song says which year it's from
        return "genre", " ".join(words[0]), []
    return None


# ---------- what is listened to ----------

def note(path, seconds=0, plays=0, skips=0):
    """Add to what is known about how a song is listened to."""
    with lock:
        data = load(PLAYS_FILE)
        use = data.setdefault(str(path), {"plays": 0, "seconds": 0, "skips": 0, "last": 0})
        for name, more in (("plays", plays), ("seconds", seconds), ("skips", skips)):
            use[name] += more
        use["last"] = int(time.time())
        store(PLAYS_FILE, data)


def use_of(path, data):
    return data.get(str(path), {"plays": 0, "seconds": 0, "skips": 0, "last": 0})


def mostly_skipped(use):
    return use["skips"] >= 2 and use["skips"] > use["plays"]


def by_use(paths, kind):
    """These files in the order asked for. kind: "least", "most" (favourites), "skipped" or "new"."""
    data = load(PLAYS_FILE)
    if kind == "new":
        index = load(INDEX_FILE)
        return sorted(paths, key=lambda p: -index.get(str(p), [0, 0])[1])
    uses = [(use_of(p, data), p) for p in paths]
    if kind == "skipped":
        return [p for u, p in sorted((x for x in uses if x[0]["skips"]), key=lambda x: -x[0]["skips"])]
    if kind == "most":                   # time spent listening, less a minute for every skip
        liked = [(u["seconds"] - 60 * u["skips"], p) for u, p in uses if u["plays"]]
        return [p for liking, p in sorted(liked, key=lambda x: -x[0]) if liking > 0]
    # songs that were skipped were heard little for a reason, so those go to the end
    return [p for u, p in sorted(uses, key=lambda x: (mostly_skipped(x[0]), x[0]["seconds"], x[0]["last"]))]


# ---------- listening for the mood ----------

def next_unheard(library):
    """A song whose mood isn't known from its tags, its folder or its sound."""
    return next((s for s in library if s["sound"] is None and not s["moods"]
                 and not any(words & s["about"] for words in MOOD_WORDS.values())), None)


def keep_sound(song, moods):
    with lock:
        sounds = load(SOUNDS_FILE)
        sounds[str(song["path"])] = [song["stamp"], sorted(moods)]
        store(SOUNDS_FILE, sounds)
