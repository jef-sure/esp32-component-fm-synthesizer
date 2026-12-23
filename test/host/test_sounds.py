"""
Sounds and notes made into one file and the header of their numbers (fm_synth_sounds.py): a folder's files by their
names, sets of instruments beside the notes, what of a folder is left alone and what is refused, by the file's name;
the samples of a sound (mono, gain, the errors); the blob of version 1 without music and 2 with; the header compiled as
C and C++ beside the file itself; a file unchanged left as it is; the command line.
"""
import os
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..", "..", "tools")
TOOL = os.path.join(TOOLS, "fm_synth_sounds.py")
sys.path.insert(0, TOOLS)
from fm_synth_music import MusicError, assemble  # noqa: E402
from fm_synth_sounds import SOUND_CODECS, Sounds, read_wav, sound_data, sounds_blob  # noqa: E402

failed = []
tmp = tempfile.TemporaryDirectory()
folders = 0
NOTES = "A c e g\n"
BELLS = "#synth fm\n@1 bell = fm mod(mult 7 level 20) car(mult 1 decay 900 sustain 0 percussive)\n"


def check(ok, what):
    if not ok:
        failed.append(what)


def wav(path, values=(0, 1000, -1000, 500), rate=8000, width=2, channels=1):
    """A WAV of PCM: values as samples of so many bytes."""
    with wave.open(path, "wb") as w:
        w.setnchannels(channels), w.setsampwidth(width), w.setframerate(rate)
        w.writeframes(b"".join((v + 128 if width == 1 else v).to_bytes(width, "little", signed=width > 1) for v in values))


def folder_with(*names, **data):
    """A new folder: a WAV or notes for each name, or the bytes given ({name: bytes}, as files=)."""
    global folders
    folders += 1
    folder = os.path.join(tmp.name, f"f{folders}")
    os.makedirs(folder)
    for name in names:
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if name.lower().endswith(".wav"):
            wav(path)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(NOTES)
    for name, content in data.get("files", {}).items():
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(content)
    return folder


def of(folder, **kw):
    s = Sounds(**kw)
    s.add_folder(folder)
    return s


def raises(what, call, *words, kind=ValueError):
    """The call refused, its words in the error, in one line."""
    try:
        call()
    except kind as e:
        check(all(w in str(e) for w in words) and "\n" not in str(e), f"{what}: {e!r} (wanted {words})")
        return
    except Exception as e:
        check(False, f"{what}: {type(e).__name__} {e} (wanted {kind})")
        return
    check(False, f"{what}: not refused")


def refused(folder, *words):
    """A folder refused, by its class and by the command line: one line on stderr, exit code 1, nothing written."""
    raises(f"{os.listdir(folder)}", lambda: of(folder), *words, kind=(ValueError, OSError))
    out = os.path.join(tmp.name, "refused")
    r = run(folder, "-o", out + ".bin", "-H", out + ".h", "--prefix", "CLOCK")
    check(r.returncode == 1 and not r.stdout and r.stderr.count("\n") == 1 and all(w in r.stderr for w in words), f"{os.listdir(folder)}: {r}")
    check(not [f for f in os.listdir(tmp.name) if f.startswith("refused")], f"{os.listdir(folder)}: refused, a file written")


def run(*args, python=(sys.executable, "-I"), **kw):
    return subprocess.run([*python, TOOL, *args], capture_output=True, text=True, **kw)


def head(blob):
    """The version, the sounds, the musics of a blob."""
    magic, version, sounds = struct.unpack_from("<IHH", blob)
    assert magic == 0x4E534744
    return version, sounds, struct.unpack_from("<H", blob, 8)[0] if version == 2 else 0


def song_in(blob, i):
    off, size = struct.unpack_from("<II", blob, 12 + 12 * head(blob)[1] + 8 * i)
    return blob[off:off + size]


# ---- a folder: each kind numbered by the names of its files; a sound and a music of one name both there
folder = folder_with("b.wav", "a.wav", "theme.mml", "theme.wav", files={"sets/bells.mml": BELLS.encode()})
s = of(folder)
check(s.sounds == ["a", "b", "theme"] and s.musics == ["theme"], f"by name: {s.sounds} {s.musics}")
header = s.header("CLOCK")
for line in ("#define CLOCK_SOUND_A 0", "#define CLOCK_SOUND_B 1", "#define CLOCK_SOUND_THEME 2", "#define CLOCK_SOUND_COUNT 3", "#define CLOCK_MUSIC_THEME 0",
             "#define CLOCK_MUSIC_COUNT 1", f"#define clock_sounds_size {len(s.blob())}u"):
    check(line + "\n" in header, f"{line!r} in {header}")
check("extern const uint8_t clock_sounds[]" in header and '"_binary_clock_sounds_bin_start"' in header, f"the file's name in the program: {header}")
check(tmp.name not in header, "no path of this computer in the header")
check(head(s.blob()) == (2, 3, 1) and song_in(s.blob(), 0) == assemble(NOTES), "the folder's blob")
# capitals before small letters, as the bytes of the names go, whatever the language of the computer
check(of(folder_with("b.wav", "C.wav", "a_1.wav", "a.wav", "a1.wav")).sounds == ["C", "a", "a1", "a_1", "b"], "the order of the names")
# sounds alone, music alone: the count of the other 0
s = of(folder_with("a.wav"))
check(head(s.blob()) == (1, 1, 0) and "#define X_MUSIC_COUNT 0\n" in s.header("X"), "sounds alone: version 1")
s = of(folder_with("a.mml"))
check(head(s.blob()) == (2, 0, 1) and "#define X_SOUND_COUNT 0\n" in s.header("X"), "music alone")
# a set of the folder, before a ready one of its name; the synthesizer of songs that name none
s = of(folder_with(files={"t.mml": b"#set bells\nA @bell c\n", "sets/bells.mml": BELLS.encode()}))
check(song_in(s.blob(), 0) == assemble("#set b\nA @bell c\n", sets=lambda n: BELLS), "a set of the folder")
s = of(folder_with(files={"t.mml": b"#set chip\nA @bell c\n", "sets/chip.mml": BELLS.encode()}))
check(song_in(s.blob(), 0) == assemble("#set b\nA @bell c\n", sets=lambda n: BELLS), "a set of the folder before the ready one")
s = of(folder_with(files={"t.mml": b"@1 = triangle\nA @1 c\n"}), synth="nes")
check(song_in(s.blob(), 0) == assemble("@1 = triangle\nA @1 c\n", "nes"), "the synthesizer given")
# left alone: other files, hidden ones (macOS makes ._tick.wav beside tick.wav), folders; the letters of .WAV as they come
s = of(folder_with("TICK.WAV", "Theme.MML", files={"README.txt": b"x", ".DS_Store": b"x", "._TICK.WAV": b"x", ".x.mml": b"x", "tick.wav.bak": b"x",
                                                   "notes": b"x", "old/b.wav": b"x", "sets/.DS_Store": b"x", "sets/README.txt": b"x", "sets/._a.mml": b"x"}))
check(s.sounds == ["TICK"] and s.musics == ["Theme"], f"left alone: {s.sounds} {s.musics}")
check("#define X_SOUND_TICK 0\n" in s.header("X") and "#define X_MUSIC_THEME 0\n" in s.header("X"), "the names in capitals")

# ---- refused, naming the file: names that are none in C, alike in capitals, the count's
refused(folder_with("my beep.wav"), "my beep.wav")
refused(folder_with("1up.wav"), "1up.wav")
refused(folder_with("a-b.wav"), "a-b.wav")
refused(folder_with("a.b.wav"), "a.b.wav")
refused(folder_with("my song.mml"), "my song.mml")
refused(folder_with("caf\u00e9.wav"), "caf")
refused(folder_with("tick.wav", "TICK.wav"), "tick.wav", "TICK.wav")
refused(folder_with("tick.wav", "tick.WAV"), "tick.wav", "tick.WAV")
refused(folder_with("theme.mml", "Theme.mml"), "theme.mml", "Theme.mml")
refused(folder_with("count.wav"), "count.wav", "SOUND_COUNT")
refused(folder_with("Count.mml"), "Count.mml", "MUSIC_COUNT")
# nothing to play
refused(folder_with(), "no sounds")
refused(folder_with(files={"README.txt": b"x", "sets/bells.mml": BELLS.encode()}), "no sounds")
r = run(os.path.join(tmp.name, "nowhere"), "-o", "x.bin", "-H", "x.h", "--prefix", "X", cwd=tmp.name)
check(r.returncode == 1 and "nowhere: No such file" in r.stderr and r.stderr.count("\n") == 1, f"no such folder: {r}")
# WAVs that are none, or not of 8 or 16 bits, empty, cut short, too fast
good = os.path.join(tmp.name, "good.wav")
wav(good)
with open(good, "rb") as f:
    GOOD = f.read()
refused(folder_with(files={"mp3.wav": b"ID3\x04" + bytes(100)}), "mp3.wav", "not a WAV")
refused(folder_with(files={"nothing.wav": b""}), "nothing.wav", "not a WAV")
refused(folder_with(files={"half_head.wav": GOOD[:20]}), "half_head.wav", "not a WAV")
refused(folder_with(files={"float.wav": GOOD[:20] + b"\x03\x00" + GOOD[22:]}), "float.wav", "not a WAV")
refused(folder_with(files={"cut.wav": GOOD[:-1]}), "cut.wav", "cut short")
refused(folder_with(files={"long_head.wav": GOOD[:16] + b"\xff\xff\xff\x7f" + GOOD[20:]}), "long_head.wav", "not a WAV", "save it as plain PCM of 8 or 16 bits")


def extensible(kind):
    """The good WAV with the longer head some programs write (WAVE_FORMAT_EXTENSIBLE): kind 1 PCM, 3 floats."""
    fmt = b"\xfe\xff" + GOOD[22:36] + struct.pack("<HHIH", 22, 16, 4, kind) + bytes.fromhex("000000001000800000aa00389b71")
    return b"RIFF" + struct.pack("<I", len(GOOD) - 8 + 24) + b"WAVEfmt " + struct.pack("<I", len(fmt)) + fmt + GOOD[36:]


refused(folder_with(files={"floats.wav": extensible(3)}), "floats.wav", "not a WAV of PCM", "save it as plain PCM of 8 or 16 bits")
# of PCM: Python reads it from 3.12 on, an older one does not
folder = folder_with(files={"longer.wav": extensible(1)})
if sys.version_info >= (3, 12):
    check(of(folder).sound_data == of(folder_with("longer.wav")).sound_data, "a WAV of PCM with the longer head")
else:
    refused(folder, "longer.wav", "save it as plain PCM of 8 or 16 bits")
for name, more, words in (("deep.wav", dict(width=3), ("8 or 16 bits", "24")), ("deeper.wav", dict(width=4), ("8 or 16 bits", "32")),
                          ("empty.wav", dict(values=()), ("no samples",)), ("fast.wav", dict(rate=96000), ("65535", "96000"))):
    folder = folder_with()
    wav(os.path.join(folder, name), **more)
    refused(folder, name, *words)
os.symlink("gone.wav", os.path.join(folder := folder_with("a.wav"), "b.wav"))
refused(folder, "b.wav", "No such file")
# notes: the file, the line, the column; a set, though no song uses it; its name; text that is none
refused(folder_with(files={"t.mml": b"A c\nA c x\n"}), "t.mml: line 2, column 5")
refused(folder_with(files={"t.mml": b""}), "t.mml", "no channel")
refused(folder_with(files={"t.mml": "; caf\u00e9\nA c\n".encode("latin-1")}), "t.mml", "UTF-8")
refused(folder_with("t.mml", files={"sets/bad.mml": b"#synth fm\n@1 = square\n"}), os.path.join("sets", "bad.mml") + ": line 2")
refused(folder_with("t.mml", files={"sets/latin.mml": b"#synth fm\n;\xe9\n"}), "latin.mml", "UTF-8")
refused(folder_with("t.mml", files={"sets/Bells.mml": BELLS.encode()}), "Bells.mml", "small letters")
refused(folder_with(files={"t.mml": b"#set bels\nA c\n", "sets/bells.mml": BELLS.encode()}), "t.mml: line 1, column 6", "bels")
check(of(folder_with(files={"t.mml": b"\xef\xbb\xbfA c e g\r\n", "sets/bells.mml": b"\xef\xbb\xbf" + BELLS.encode()})).music_data == [assemble(NOTES)],
      "an editor's mark of UTF-8 at the start, lines of Windows")


# ---- the prefix: a name of C in capitals
def refused_prefix(prefix):
    s = Sounds()
    s.add_sound("a", samples=[1], rate=8000)
    raises(f"prefix {prefix!r}", lambda: s.header(prefix), "prefix", repr(prefix))
    out = os.path.join(tmp.name, "prefix")
    r = run(folder_with("a.wav"), "-o", out + ".bin", "-H", out + ".h", "--prefix", prefix)
    check(r.returncode == 1 and r.stderr.count("\n") == 1 and "prefix" in r.stderr and not os.path.exists(out + ".bin"), f"prefix {prefix!r}: {r}")


for bad in ("9x", "", "clock", "MY CLOCK", "MY-CLOCK", "_X", "\u00c9T\u00c9", "X\n"):
    refused_prefix(bad)
check('"_binary_my_clock_2_sounds_bin_start"' in of(folder_with("a.wav")).header("MY_CLOCK_2"), "a prefix of several words")

# ---- the samples of a sound: what sound_data gives and refuses
D = dict(rate=8000, loop=False, codec="adpcm", stereo=False, side=1, gain=1.0)
check(sound_data("x", [1, 2], **D) == ([1, 2], 8000, False, "adpcm", 1), "mono as given")
check(sound_data("x", None, **{**D, "rate": 0}) is None and sound_data("x", [], **D) is None, "no samples: a name only")
check(sound_data("x", [(1000, 0), (0, 3000)], **D)[0] == [500, 1500], "stereo not asked for: mono")
check(sound_data("x", [(1000, 0), (0, 3000)], **{**D, "stereo": True})[0] == [(1000, 0), (0, 3000)], "stereo kept")
check(sound_data("x", [(1000, 800), (0, 200)], **{**D, "stereo": True})[0] == [900, 100], "channels that hardly differ: mono")
check(sound_data("x", [100, -30000, 30000], **{**D, "gain": 2.0})[0] == [200, -32768, 32767], "gain, within 16 bits")
check(sound_data("x", [(100, 1000)], **{**D, "gain": 0.5, "stereo": True})[0] == [(50, 500)], "gain of stereo")
for more, said in (({"side": 4}, "sound x: side 0..3 (its rate the sound's / 2^side) or None, not 4"), ({"rate": 0}, "sound x: a rate of 1..65535, not 0"),
                   ({"rate": 65536}, "sound x: a rate of 1..65535, not 65536"), ({"codec": "mp3"}, "sound x: codec adpcm or pcm8, not mp3")):
    raises(said, lambda: sound_data("x", [1], **{**D, **more}), said)
wav(good, (1, 2, 3, 4), channels=2)
check(read_wav(good) == ([1, 3], 8000) and read_wav(good, True) == ([(1, 2), (3, 4)], 8000), "read_wav: mono of stereo, the pairs")
wav(good, (-128, 0, 127), width=1)
check(read_wav(good) == ([-32768, 0, 32512], 8000), "read_wav: 8 bits")

# ---- the blob: names only among the sounds and the musics
one = sound_data("x", [0, 1000, -1000, 0], 8000, True, "pcm8", False, 1, 1.0)
plain = sounds_blob([one], [])
check(plain[:8] == struct.pack("<IHH", 0x4E534744, 1, 1) and struct.unpack_from("<I", plain, 8)[0] == 8 + 12 and plain[20:] == bytes([128, 131, 124, 128]), f"version 1: {plain}")
check(struct.unpack_from("<IHBB", plain, 12) == (4, 8000, SOUND_CODECS["pcm8"] | 0x80, 0), "its samples, rate, codec, going round")
check(sounds_blob([one], [None, None]) == plain, "musics named only: version 1")
song = assemble(NOTES)
blob = sounds_blob([None, one], [None, song])
check(head(blob) == (2, 2, 2) and struct.unpack_from("<H", blob, 10)[0] == 0, f"version 2: {head(blob)}")
check(struct.unpack_from("<IIHBB", blob, 12) == (0, 0, 0, 0, 0) and struct.unpack_from("<I", blob, 24)[0] == 12 + 2 * 12 + 2 * 8, "a name only; the samples after the entries")
check(struct.unpack_from("<II", blob, 36) == (0, 0) and song_in(blob, 1) == song and blob.endswith(song), "a music named only; the song where its entry says")

# ---- the names after everything else; the blob before them as it was
named = sounds_blob([None, one], [None, song], (["step", "hum"], ["intro", "theme"]))
text = b"step\0hum\0intro\0theme\0"
check(named[:len(blob)] == blob and named[len(blob):] == text + struct.pack("<II", len(blob), 0x4D4E4744), f"the names: {named[len(blob):]}")
raises("names not as many", lambda: sounds_blob([one], [], (["a", "b"], [])), "names: 1 of sounds")
s = Sounds()
s.add_sound("tick", samples=[1], rate=8000)
s.add_music("theme", "A c")
check(s.blob().endswith(b"tick\0theme\0" + struct.pack("<II", len(s.blob()) - 19, 0x4D4E4744)), "Sounds: the names of its sounds and musics")
s = Sounds()
s.add_sound("tick", samples=[1], rate=8000)
check(s.blob().endswith(b"tick\0" + struct.pack("<II", len(s.blob()) - 13, 0x4D4E4744)), "sounds alone: their names")

# ---- by hand: what a folder has no words for; the refusals
s = Sounds(synth="chip")
check(s.add_sound("step") == 0 and s.add_sound("hum", samples=[1, 2], rate=8000, loop=True, codec="pcm8") == 1 and s.add_sound("tick", wav=good, gain=0.5) == 2, "add_sound: the numbers")
check(s.sound_data[0] is None and s.sound_data[2][0] == [-16384, 0, 16256], f"add_sound: {s.sound_data}")
check(s.add_music("a", "A c") == 0 and s.add_music("b", "A c", synth="nes") == 1, "add_music: the numbers")
s.add_set("bells", BELLS)
check(s.add_music("c", "#synth fm\n#set bells\nA @bell c") == 2, "add_set")
check([len(m) and (m[4], m[10] if m[4] == 2 else 0) for m in s.music_data] == [(1, 0), (2, 1), (2, 2)], "the synthesizer given, add_music's, a song's own")
raises("a sound twice", lambda: s.add_sound("hum", samples=[1], rate=8000), "sound hum", "twice")
raises("a sound alike in capitals", lambda: s.add_sound("HUM", samples=[1], rate=8000), "sound HUM", "sound hum")
raises("a music twice", lambda: s.add_music("a", "A c"), "music a", "twice")
raises("a set twice", lambda: s.add_set("bells", BELLS), "bells", "twice")
raises("a sound's name", lambda: s.add_sound("a b"), "sound a b")
raises("a sound of no samples", lambda: s.add_sound("none", samples=[], rate=8000), "sound none", "no samples")
raises("a sound's codec", lambda: s.add_sound("c", samples=[1], rate=8000, codec="mp3"), "sound c: codec")
raises("a sound of two sources", lambda: s.add_sound("c", wav=good, samples=[1], rate=8000), "sound c", "not both")
raises("notes", lambda: s.add_music("d", "A x"), "music d: line 1, column 3", kind=MusicError)
raises("notes of a file", lambda: s.add_music("d", "A x", path="music/d.mml"), "music/d.mml: line 1, column 3", kind=MusicError)
raises("a set's error", lambda: s.add_set("bad", "#synth fm\n@1 = square\n", "sets/bad.mml"), "sets/bad.mml: line 2", kind=MusicError)
raises("a set's error, no file", lambda: s.add_set("bad", "A c"), "set bad: line 1", kind=MusicError)
check(len(s.sounds) == len(s.sound_data) == 3 and len(s.musics) == len(s.music_data) == 3, "what was refused is not there")
for bad in ("saw", "", None):
    raises(f"synth {bad!r}", lambda: Sounds(synth=bad), "chip, nes or fm")
s = Sounds(synth="chip")
for i in range(255):
    s.add_music(f"m{i}", "A c")
raises("255 musics", lambda: s.add_music("more", "A c"), "music more", "255")
# a music added after the blob was asked for is in the next one
s = Sounds()
s.add_sound("a", samples=[1], rate=8000)
before = s.blob()
s.add_music("m", "A c")
check(before != s.blob() and head(s.blob()) == (2, 1, 1), "the blob after another add")

# ---- written: a file unchanged is not touched, one changed is
bin_path, h_path = os.path.join(tmp.name, "clock_sounds.bin"), os.path.join(tmp.name, "clock_sounds.h")
folder = folder_with("tick.wav", "theme.mml")


def make(prefix="CLOCK"):
    r = run(folder, "-o", bin_path, "-H", h_path, "--prefix", prefix)
    check(r.returncode == 0 and not r.stderr, f"the command line: {r}")
    out = []
    for p in (bin_path, h_path):
        out.append(os.stat(p).st_mtime_ns)
        os.utime(p, ns=(1, 1))
    return out


make()
with open(bin_path, "rb") as f, open(h_path, encoding="utf-8") as g:
    check(f.read() == of(folder).blob() and g.read() == of(folder).header("CLOCK"), "the command line: the blob and the header of the folder")
check(make() == [1, 1], "nothing changed: neither file touched")
wav(os.path.join(folder, "tick.wav"), (0, 2000, 3000, 500))
changed = make()
check(changed[0] != 1 and changed[1] == 1, f"a sample changed, as many of them: the blob alone {changed}")
wav(os.path.join(folder, "tock.wav"))
changed = make()
check(1 not in changed, f"a sound more: both {changed}")
check(not [f for f in os.listdir(tmp.name) if f.endswith(".tmp")], "nothing left beside them")
r = run(folder, "-o", os.path.join(tmp.name, "nowhere", "x.bin"), "-H", h_path, "--prefix", "OTHER")
check(r.returncode == 1 and r.stderr.count("\n") == 1 and "x.bin: No such file" in r.stderr and os.stat(h_path).st_mtime_ns == 1, f"a file that cannot be written: {r}")
r = run(folder, "-o", bin_path, "-H", os.path.join(tmp.name, "nowhere", "x.h"), "--prefix", "OTHER")
check(r.returncode == 1 and "x.h: No such file" in r.stderr and os.stat(bin_path).st_mtime_ns == 1, f"the other of the two: {r}")
# one file for both: refused, however its path is written
both = os.path.join(tmp.name, "both")
for other in (both, os.path.join(tmp.name, ".", "both")):
    r = run(folder, "-o", both, "-H", other, "--prefix", "CLOCK")
    check(r.returncode == 1 and r.stderr.count("\n") == 1 and "both: the file of the sounds and the header are two files" in r.stderr and not os.path.exists(both), f"one path for both: {r}")
r = run(folder_with(files={"t.mml": b"@1 = triangle\nA @1 c\n"}), "-o", bin_path + "2", "-H", h_path + "2", "--prefix", "X", "--synth", "chip")
with open(bin_path + "2", "rb") as f:
    check(r.returncode == 0 and song_in(f.read(), 0) == assemble("@1 = triangle\nA @1 c\n", "chip"), f"--synth: {r}")

# ---- the header compiled beside the file as the program's build puts it in: C, strict C, C++
make()
code = """
#include "clock_sounds.h"
#include "clock_sounds.h"
#ifdef __cplusplus
#include <cstdio>
#else
#include <stdio.h>
#endif
int main(void)
{
    unsigned sum = 0;
    for (unsigned i = 0; i < clock_sounds_size; ++i) sum += clock_sounds[i];
    printf("%u %u %d %d\\n", clock_sounds_size, sum, CLOCK_SOUND_TOCK, CLOCK_MUSIC_THEME);
    return 0;
}
"""
with open(bin_path, "rb") as f:
    data = f.read()
want = f"{len(data)} {sum(data)} 1 0\n"
cc, cxx = shlex.split(os.environ.get("CC", "cc")), shlex.split(os.environ.get("CXX", "c++"))
if shutil.which("ld") and shutil.which(cc[0]):
    subprocess.run(["ld", "-r", "-b", "binary", "-z", "noexecstack", "-o", "sounds.o", "clock_sounds.bin"], cwd=tmp.name, check=True)
    for compiler, std, name in ((cc, "gnu11", "t.c"), (cc, "c99", "t.c"), (cxx, "c++11", "t.cpp"), (cxx, "gnu++20", "t.cpp")):
        if not shutil.which(compiler[0]):
            print(f"test_sounds.py: {std} skipped (no {compiler[0]})")
            continue
        with open(os.path.join(tmp.name, name), "w") as f:
            f.write(code)
        r = subprocess.run([*compiler, f"-std={std}", "-pedantic", "-Wall", "-Wextra", "-Werror", name, "sounds.o", "-o", "t"], cwd=tmp.name, capture_output=True, text=True)
        check(r.returncode == 0, f"{std}: {r.stderr}")
        if r.returncode == 0:
            r = subprocess.run(["./t"], cwd=tmp.name, capture_output=True, text=True)
            check(r.stdout == want, f"{std}: {r.stdout} (wanted {want})")
else:
    print("test_sounds.py: the header compiled skipped (no compiler or no ld)")

tmp.cleanup()
if failed:
    print("\n".join(failed))
    sys.exit(1)
print("test_sounds.py: ok")
