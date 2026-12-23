"""
Sounds and music by notes made into one file the mixer reads where it lies
(the blob SOUNDS, include/fm_synth_mixer.h), and a C header of their numbers.

A folder: every *.wav in it a sound, every *.mml a music, sets/*.mml its own
sets of instruments (fm_synth_music.py tells the notes and the sets):

    sounds/tick.wav  sounds/alarm.wav  sounds/morning.mml  sounds/sets/bells.mml

    python3 fm_synth_sounds.py sounds -o clock_sounds.bin -H clock_sounds.h --prefix CLOCK

The header names the numbers, CLOCK_SOUND_ALARM 0, CLOCK_SOUND_TICK 1,
CLOCK_MUSIC_MORNING 0, and the file as the program has it embedded: clock_sounds,
clock_sounds_size. Each kind is numbered by the names of its files, sorted as
their letters are numbered in Unicode (capitals first): the same on every
computer. A name is one of C: letters, digits and _, not a digit first; two
that differ in capitals only are refused, and "count" is the header's own.
Other files, hidden ones (.name) and other folders are left alone.

A sound is a WAV of PCM, 8 or 16 bits, any rate up to 65535; of a folder each
is made mono, IMA ADPCM of 4 bits a sample, and plays once. For the rest (going
round, 8 bits, stereo, a gain) a program's own script of Python has the class:

    from fm_synth_sounds import Sounds

    sounds = Sounds()
    sounds.add_sound("tick", wav="tick.wav")
    sounds.add_sound("hum", wav="hum.wav", loop=True, codec="pcm8")
    sounds.add_music("morning", "@1 = fm car(mult 2)\\nA t120 o4 @1 c e g")
    sounds.write("clock_sounds.bin", "clock_sounds.h", "CLOCK")

Python alone is enough: the standard library, nothing else.
"""

import os
import re
import struct
import sys

if __name__ == "__main__":  # python3 -I leaves the folder of the script out of its path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fm_synth_music import NAME, SYNTHS, MusicError, assemble, read_set, read_text  # noqa: E402

MAGIC = 0x4E534744  # "DGSN"
NAMES_MAGIC = 0x4D4E4744  # "DGNM": the names after the blob's data

# How a sound's samples are kept (the byte of its codec in the blob): 8 bits unsigned, IMA ADPCM of 4 bits.
SOUND_CODECS = {"pcm8": 1, "adpcm": 2}
IMA_STEPS = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130,
             143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282,
             1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630,
             9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767]
IMA_INDEX = [-1, -1, -1, -1, 2, 4, 6, 8]


def ima_adpcm_stream(samples):
    """
    Signed 16-bit samples as IMA ADPCM: the state it starts from (the predictor at the first sample, the step index
    that follows its first 64 samples best: from the smallest step a loud start lags) and the nibbles.
    """
    def error(index):
        state = [samples[0], index]
        total = 0
        for v in samples[:64]:
            ima_code(state, v)
            total += (state[0] - v) ** 2
        return total

    index   = min(range(89), key=error)
    state   = [samples[0], index]
    nibbles = [ima_code(state, v) for v in samples]
    return (samples[0], index), bytes(nibbles[k] | (nibbles[k + 1] << 4 if k + 1 < len(nibbles) else 0) for k in range(0, len(nibbles), 2))


def ima_code(state, v):
    """The nibble of one sample against the state [predictor, step index] of its channel, the state moved on."""
    pred, index = state
    step, diff, code = IMA_STEPS[index], v - pred, 0
    if diff < 0:
        code, diff = 8, -diff
    delta = step >> 3
    if diff >= step:
        code |= 4; diff -= step; delta += step
    step >>= 1
    if diff >= step:
        code |= 2; diff -= step; delta += step
    step >>= 1
    if diff >= step:
        code |= 1; delta += step
    state[0] = max(-32768, min(32767, pred - delta if code & 8 else pred + delta))
    state[1] = max(0, min(88, index + IMA_INDEX[code & 7]))
    return code


def read_wav(path, stereo=False):
    """A WAV file of PCM, 8 or 16 bits: its samples, signed 16-bit (stereo: (left, right) pairs, else mono), and its rate."""
    import wave
    with wave.open(path, "rb") as w:
        channels, width, rate, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())
    if width not in (1, 2):
        raise ValueError(f"{path}: 8 or 16 bits a sample, not {8 * width}")
    if width == 1:
        values = [(b - 128) << 8 for b in frames]
    else:
        values = list(struct.unpack(f"<{len(frames) // 2}h", frames))
    if stereo and channels == 2:
        return [(values[i], values[i + 1]) for i in range(0, len(values), 2)], rate
    return [sum(values[i:i + channels]) // channels for i in range(0, len(values), channels)], rate


def sound_data(name, samples, rate, loop, codec, stereo, side, gain):
    """
    A sound as sounds_blob takes it: (samples, rate, loop, codec, side), or None when it has no samples (a name only).
    samples: signed 16-bit, a list of values, or of (left, right) pairs for stereo; None: none. Kept mono unless
    stereo, and then too when its channels hardly differ; gain: its loudness against the recording (0.5 half), made
    into its samples here; the rest as Sounds.add_sound tells. ValueError, naming the sound, when something is wrong.
    """
    if samples is not None and gain != 1.0:
        def g(v):
            return max(-32768, min(32767, int(round(v * gain))))
        samples = [(g(v[0]), g(v[1])) if isinstance(v, (tuple, list)) else g(v) for v in samples]
    if samples is not None and len(samples) and isinstance(samples[0], (tuple, list)):
        # stereo made mono when it is not asked for, or when its channels differ by less than a step of 8 bits
        if not stereo or max(abs(l - r) for l, r in samples) < 256:
            samples = [(l + r) // 2 for l, r in samples]
    if side is not None and not 0 <= side <= 3:
        raise ValueError(f"sound {name}: side 0..3 (its rate the sound's / 2^side) or None, not {side}")
    if samples is not None and (not rate or rate > 65535):
        raise ValueError(f"sound {name}: a rate of 1..65535, not {rate}")
    if codec not in SOUND_CODECS:
        raise ValueError(f"sound {name}: codec adpcm or pcm8, not {codec}")
    return (list(samples), rate, loop, codec, side) if samples is not None and len(samples) else None


def sounds_blob(sounds, songs, names=None):
    """
    SOUNDS of the sounds (sound_data's, None a name only) and the songs (fm_synth_music.assemble's bytes, None a name
    only), each by its number: 'DGSN', version 1, the count; for each sound 12 bytes: the offset of its data from the
    start of the blob, its samples, its rate, its codec (bits 0-3; bit 5: middle and side, bit 6: stereo, bit 7: it
    goes round), the side's rate as a shift (its samples: samples >> shift, rounded up); then the data: a stream for
    each channel one after the other (left and right, or the middle and the side), an ADPCM sound from the predictor
    (int16), step index (byte) and a byte 0 of each stream, then each stream's nibbles from a byte of its own (the
    first in the low half).

    names: (the names of the sounds, those of the musics), as many as there are of each, or None. Given, they follow
    everything else: each name and a byte 0, the sounds' first, then the offset of the first name (u32) and 'DGNM'
    (u32) at the very end. A reader that knows them finds a number by its name (fm_synth_sounds_find); one that does
    not, as DGX-GE's, never reads past the data its entries name, and plays the blob as before.
    """
    # with music, version 2: the count of the musics after that of the sounds, 8 bytes a music after the sounds'
    # entries (the offset of its song, its size; 0: a name only), its songs after the samples; without, version 1
    songs = songs if any(songs) else []
    head = struct.pack("<IHHHH", MAGIC, 2, len(sounds), len(songs), 0) if songs else struct.pack("<IHH", MAGIC, 1, len(sounds))
    data, entries = b"", []
    at = len(head) + 12 * len(sounds) + 8 * len(songs)
    for d in sounds:
        if d is None:
            entries.append(struct.pack("<IIHBB", 0, 0, 0, 0, 0))
            continue
        samples, rate, loop, codec, side = d
        stereo, shift = isinstance(samples[0], (tuple, list)), 0
        if not stereo:
            streams = [samples]
        elif side is None:
            streams = [[l for l, _ in samples], [r for _, r in samples]]
        else:
            # the side at a 2^side-th of the rate: the mean of each run of its samples
            shift, mid, dif = side, [(l + r) // 2 for l, r in samples], [(l - r) // 2 for l, r in samples]
            k = 1 << shift
            streams = [mid, [sum(dif[i:i + k]) // len(dif[i:i + k]) for i in range(0, len(dif), k)]]
        if codec == "adpcm":
            coded = [ima_adpcm_stream(st) for st in streams]
            body  = b"".join(struct.pack("<hBB", p, i, 0) for (p, i), _ in coded) + b"".join(n for _, n in coded)
        else:
            body = b"".join(bytes((max(-32768, min(32767, v)) >> 8) + 128 for v in st) for st in streams)
        flags = SOUND_CODECS[codec] | (0x20 if stereo and side is not None else 0) | (0x40 if stereo else 0) | (0x80 if loop else 0)
        entries.append(struct.pack("<IIHBB", at + len(data), len(samples), rate, flags, shift))
        data += body
    for song in songs:
        entries.append(struct.pack("<II", at + len(data) if song else 0, len(song or b"")))
        data += song or b""
    blob = head + b"".join(entries) + data
    if names is None:
        return blob
    sound_names, music_names = names
    if len(sound_names) != len(sounds) or len(music_names) != len(songs):
        raise ValueError(f"names: {len(sounds)} of sounds and {len(songs)} of musics, not {len(sound_names)} and {len(music_names)}")
    text = b"".join(name.encode("ascii") + b"\0" for name in list(sound_names) + list(music_names))
    return blob + text + struct.pack("<II", len(blob), NAMES_MAGIC)


def _write_files(files):
    """
    Files [(path, bytes)] whole or not at all: those that differ from what is there written beside their places first,
    then put in them; one that is the same already is not touched (what is built from it stays).
    """
    temps = []
    try:
        for path, data in files:
            try:
                with open(path, "rb") as f:
                    if f.read() == data:
                        continue
            except FileNotFoundError:
                pass
            try:
                with open(path + ".tmp", "wb") as f:
                    temps.append((path + ".tmp", path))
                    f.write(data)
            except OSError as e:
                raise OSError(e.errno, e.strerror, path) from None  # the file asked for, not the one beside it
        for temp, path in temps:
            os.replace(temp, path)
    finally:
        for temp, _ in temps:
            if os.path.exists(temp):
                os.remove(temp)


class Sounds:
    """Sounds and musics by their names, numbered as they are added, each kind from 0."""

    def __init__(self, synth="fm"):
        """synth: the synthesizer of the songs that name none (#synth): fm, chip or nes."""
        if synth not in SYNTHS:
            raise ValueError(f"synth {synth!r}: chip, nes or fm")
        self.synth = synth
        self.sounds = []      # the names of the sounds, by their numbers
        self.sound_data = []  # what sound_data gave for them (None: a name only)
        self.musics = []      # the names of the musics, by their numbers
        self.music_data = []  # their songs
        self.music_sets = {}  # name -> the text of a set of instruments
        self._macros = {}     # what follows the prefix in the header, SOUND_TICK -> where it came from
        self._blob = None     # made once, until something is added

    def _macro(self, kind, name, where):
        """The name in the header of a sound or a music, once in it; where: the file, or what it is, for the errors."""
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"{where}: the name goes into the names of C: letters a-z, digits and _, not a digit first; not {name!r}")
        macro = f"{kind}_{name.upper()}"
        if name.upper() == "COUNT":
            raise ValueError(f"{where}: {macro} is the name of how many there are in the header; give it another name")
        if macro in self._macros:
            other = self._macros[macro]
            raise ValueError(f"{where} twice" if other == where else f"{where} and {other}: one name in the header, {macro}; give one of them another name")
        return macro

    def add_sound(self, name, wav=None, samples=None, rate=0, loop=False, codec="adpcm", stereo=False, side=1, gain=1.0):
        """
        A sound, the next number: <PREFIX>_SOUND_<NAME> of the header. Its samples: a WAV file (PCM of 8 or 16 bits,
        mono or stereo, any rate up to 65535) or samples given (signed 16-bit, at rate: a list of values, or of (left,
        right) pairs for stereo); neither: a name only, it plays nothing. loop: it goes round until stopped. codec:
        IMA ADPCM, 4 bits a sample ("adpcm"), or 8 bits unsigned ("pcm8"). Mono unless stereo; stereo is kept as the
        middle (L + R) / 2 at the full rate and the side (L - R) / 2 at a 2^side-th of it (side=1: half; the two of
        one signal differ little), side=None: left and right as they are; channels that hardly differ are kept mono.
        gain: its loudness against the recording (0.5 half), made into its samples here (nothing at play).
        """
        import wave
        where = os.fspath(wav) if wav is not None else f"sound {name}"
        macro = self._macro("SOUND", name, where)
        if wav is not None and samples is not None:
            raise ValueError(f"sound {name}: a file or samples, not both")
        if wav is not None:
            try:
                samples, rate = read_wav(where, stereo)
            except (wave.Error, EOFError, RuntimeError) as e:  # RuntimeError: a part of its head longer than the file
                raise ValueError(f"{where}: not a WAV of PCM{f' ({e})' if str(e) else ''}; save it as plain PCM of 8 or 16 bits") from None
            except (struct.error, IndexError):
                raise ValueError(f"{where}: cut short in the middle of a sample") from None
        try:
            data = sound_data(name, samples, rate, loop, codec, stereo, side, gain)
        except ValueError as e:
            raise ValueError(f"{where}: {e}" if wav is not None else str(e)) from None
        if data is None and samples is not None:
            raise ValueError(f"{where}: no samples in it")
        self._macros[macro] = where
        self.sounds.append(name)
        self.sound_data.append(data)
        self._blob = None
        return len(self.sounds) - 1

    def add_set(self, name, text, path=None):
        """
        A set of instruments of the project (#set <name> of a song; fm_synth_music.py), before a ready one of its name
        (tools/music_sets/), checked here: its errors name path, or the set.
        """
        where = path or f"set {name}"
        if not re.fullmatch(NAME, name):
            raise ValueError(f"{where}: the name of a set: a small letter, then small letters, digits, _ or -; not {name!r}")
        if name in self.music_sets:
            raise ValueError(f"{where}: a set {name} twice")
        try:
            read_set(text, name)
        except MusicError as e:
            raise MusicError(f"{where}: {e}") from None
        self.music_sets[name] = text

    def add_music(self, name, text, path=None, synth=None):
        """
        A music by notes, the next number: <PREFIX>_MUSIC_<NAME> of the header. text: MML (fm_synth_music.py); its
        errors name path, or the music, with the line and the column. synth: its synthesizer (chip, nes, fm; None: the
        one of Sounds), unless the text says its own (#synth). A set it takes (#set) is added before it.
        """
        where = path or f"music {name}"
        macro = self._macro("MUSIC", name, where)
        if len(self.musics) == 255:
            raise ValueError(f"{where}: 255 musics at most (the number 255 is that of none)")
        try:
            song = assemble(text, synth or self.synth, self.music_sets.get)
        except MusicError as e:
            raise MusicError(f"{where}: {e}") from None
        self._macros[macro] = where
        self.musics.append(name)
        self.music_data.append(song)
        self._blob = None
        return len(self.musics) - 1

    def add_folder(self, folder):
        """
        The sounds (*.wav) and the musics (*.mml) of a folder, each kind in the order of the names, with its sets of
        instruments (sets/*.mml). Any other file, a hidden one and any other folder is left alone.
        """
        def files(where, ending):
            """(name, path) of the files of a kind, sorted; .WAV is .wav too."""
            found = [os.path.splitext(f) + (os.path.join(where, f),) for f in os.listdir(where) if not f.startswith(".")]
            return sorted((name, path) for name, ext, path in found if ext.lower() == ending and not os.path.isdir(path))

        folder = os.fspath(folder)
        wavs, notes = files(folder, ".wav"), files(folder, ".mml")
        if not wavs and not notes:
            raise ValueError(f"{folder}: no sounds (*.wav) and no music (*.mml) in it")
        sets = os.path.join(folder, "sets")
        for name, path in files(sets, ".mml") if os.path.isdir(sets) else []:
            self.add_set(name, read_text(path), path)
        for name, path in wavs:
            self.add_sound(name, wav=path)
        for name, path in notes:
            self.add_music(name, read_text(path), path)

    def blob(self):
        """The bytes of the file (sounds_blob), with the names of the sounds and the musics."""
        if self._blob is None:
            # musics named only, none with a song, are left out of the blob, and so are their names
            musics = self.musics if any(self.music_data) else []
            self._blob = sounds_blob(self.sound_data, self.music_data, (self.sounds, musics))
        return self._blob

    def header(self, prefix):
        """
        The C header (C++ too) for a prefix, CLOCK: the numbers CLOCK_SOUND_<NAME>, CLOCK_MUSIC_<NAME>, how many of
        each, and the file as a program has it, clock_sounds, clock_sounds_size: the bytes of clock_sounds.bin under
        the name ESP-IDF gives an embedded file, and "ld -r -b binary clock_sounds.bin" one linked on a computer.
        """
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", prefix):
            raise ValueError(f"the prefix {prefix!r}: capitals, digits and _, from a capital (CLOCK: CLOCK_SOUND_TICK)")
        array = f"{prefix.lower()}_sounds"
        lines = [f"/* Made by fm_synth_sounds.py: the sounds and the music of {array}.bin by their numbers. Do not edit. */", "#pragma once", "", "#include <stdint.h>", ""]
        for kind, names in (("SOUND", self.sounds), ("MUSIC", self.musics)):
            lines += [f"#define {prefix}_{kind}_{name.upper()} {i}" for i, name in enumerate(names)]
            lines += [f"#define {prefix}_{kind}_COUNT {len(names)}", ""]
        lines += [f"/* the file in the program: fm_synth_sounds_open(&sounds, {array}, {array}_size) */",
                  f"#define {array}_size {len(self.blob())}u",
                  "#ifdef __cplusplus", 'extern "C" {', "#endif",
                  f'extern const uint8_t {array}[] __asm__("_binary_{array}_bin_start");',
                  "#ifdef __cplusplus", "}", "#endif"]
        return "\n".join(lines) + "\n"

    def write(self, blob_path, header_path, prefix):
        """The file and its header, both or none; one that would be the same as it is there is not touched."""
        blob_path, header_path = os.fspath(blob_path), os.fspath(header_path)
        if os.path.realpath(blob_path) == os.path.realpath(header_path):
            raise ValueError(f"{blob_path}: the file of the sounds and the header are two files, not one")
        header = self.header(prefix)
        _write_files([(blob_path, self.blob()), (header_path, header.encode("utf-8"))])


def main(argv):
    import argparse

    ap = argparse.ArgumentParser(description="The sounds (*.wav) and the music (*.mml, sets/*.mml) of a folder into one file and a C header of their numbers.")
    ap.add_argument("folder")
    ap.add_argument("-o", dest="blob", required=True, metavar="BLOB", help="the file of the sounds (<prefix>_sounds.bin, the prefix in small letters, when the program embeds it)")
    ap.add_argument("-H", dest="header", required=True, metavar="HEADER", help="the C header")
    ap.add_argument("--prefix", required=True, help="what the names of the header begin with, in capitals: CLOCK for CLOCK_SOUND_TICK")
    ap.add_argument("--synth", choices=sorted(SYNTHS), default="fm", help="the synthesizer of the songs that name none (#synth); fm when unsaid")
    a = ap.parse_args(argv)
    try:
        sounds = Sounds(a.synth)
        sounds.add_folder(a.folder)
        sounds.write(a.blob, a.header, a.prefix)
    except OSError as e:
        print(f"{e.filename}: {e.strerror}", file=sys.stderr)
        return 1
    except ValueError as e:  # MusicError is one
        print(e, file=sys.stderr)
        return 1
    print(f"{a.blob}: {len(sounds.blob())} bytes, {len(sounds.sounds)} sounds, {len(sounds.musics)} musics")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
