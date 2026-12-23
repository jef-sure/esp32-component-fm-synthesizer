"""
The assembler of music by notes: MML into songs (notes, octaves, lengths, dots, ties, repeats, the loop point,
instruments), errors naming the line and the column.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from fm_synth_music import MusicError, assemble as assemble_music  # noqa: E402


def assemble(text, synth="chip", **more):
    """The songs of this test are of the chip (the synthesizer when none is named is FM)."""
    return assemble_music(text, synth=synth, **more)


failed = []


def check(ok, what):
    if not ok:
        failed.append(what)


def song(text):
    """The head, the instruments and the channels' events of a song, read back: (tempo, instruments, [(events, loop)])."""
    b = assemble(text)
    magic, version, channels, count, tempo = struct.unpack_from("<IHBBH", b)
    assert magic == 0x554D4744 and version == 1
    instruments = [struct.unpack_from("<BBBBHHH", b, 10 + 10 * i) for i in range(count)]
    out = []
    for c in range(channels):
        start, loop = struct.unpack_from("<II", b, 10 + 10 * count + 8 * c)
        events, at, loop_at = [], start, None
        while True:
            if at == loop:
                loop_at = len(events)
            op = b[at]
            at += 1
            if op == 0xFF:
                break
            if op < 0x80 or op == 0x80:
                n = b[at]
                at += 1
                if n & 0x80:
                    n = (n & 0x7F) << 8 | b[at]
                    at += 1
                events.append(("note", op, n) if op < 0x80 else ("rest", n))
            elif op == 0x81:
                events.append(("slur",))
            elif op == 0x84:
                events.append(("tempo", struct.unpack_from("<H", b, at)[0]))
                at += 2
            else:
                events.append(({0x82: "instrument", 0x83: "volume", 0x85: "gate"}[op], b[at]))
                at += 1
        out.append((events, loop_at if loop != 0xFFFFFFFF else None))
    return tempo, instruments, out


def refused(text, *words):
    try:
        assemble(text)
    except MusicError as e:
        check(all(w in str(e) for w in words), f"{text!r}: {e} (wanted {words})")
        return
    check(False, f"{text!r}: not refused")


# notes: o4 a is 69 (440 Hz), c d e of octave 4, sharps and flats, < and >, the octave given
_, _, [(ev, _)] = song("A o4 a c d e c+ c# d- < c > > c o2 b")
check([e[1] for e in ev] == [69, 60, 62, 64, 61, 61, 61, 48, 72, 47], f"notes: {ev}")
# lengths: 48 ticks a quarter; 1 2 8 16 32, triplets 3 12, dots each half of the one before, l with its dots
_, _, [(ev, _)] = song("A c c1 c2 c8 c16 c32 c3 c12 c4. c4.. c2... l8 c l8. c c4 l16 r r8.")
check([e[-1] for e in ev] == [48, 192, 96, 24, 12, 6, 64, 16, 72, 84, 180, 24, 36, 48, 12, 36], f"lengths: {ev}")
# a tie: the same pitch one note, another a slur (the next goes on from it); across lengths and dots
_, _, [(ev, _)] = song("A c4&c8. d4 & e8 & e8 f")
check(ev == [("note", 60, 84), ("note", 62, 48), ("slur",), ("note", 64, 48), ("note", 65, 48)] or
      ev == [("note", 60, 84), ("slur",), ("note", 62, 48), ("note", 64, 48), ("note", 65, 48)], f"ties: {ev}")
check(ev == [("note", 60, 84), ("slur",), ("note", 62, 48), ("note", 64, 48), ("note", 65, 48)], f"the slur before its note: {ev}")
# repeats written out, nested, the part after | left out the last time; the commands inside them too
_, _, [(ev, _)] = song("A [c [d e]2]2 [f | g]3 [a]")
check([e[1] for e in ev] == [60, 62, 64, 62, 64, 60, 62, 64, 62, 64, 65, 67, 65, 67, 65, 69, 69], f"repeats: {ev}")
_, _, [(ev, _)] = song("A [v3 c]2")
check(ev == [("volume", 3), ("note", 60, 48)] * 2, f"commands in a repeat: {ev}")
# tempo, volume, gate, instrument, the loop point; a long note in two bytes
tempo, inst, [(ev, loop)] = song("@1 = square 12.5% attack 2 decay 40ms sustain 8 release 30 volume 9\nA t150 v12 q6 @1 c $ d1&d1")
check(tempo == 120 and ev[:4] == [("tempo", 150), ("volume", 12), ("gate", 6), ("instrument", 1)] and loop == 5 and ev[5] == ("note", 62, 384),
      f"commands, loop: {ev} {loop}")
check(inst == [(2, 15, 15, 0, 0, 0, 0), (0, 9, 8, 0, 2, 40, 30)], f"instruments: {inst}")  # @0 a plain square of 50%
_, inst, _ = song("@0 = triangle release 80\n@2 = noise\nA c")
check(inst == [(3, 15, 15, 0, 0, 0, 80), (2, 15, 15, 0, 0, 0, 0), (4, 15, 15, 0, 0, 0, 0)], f"instruments by number: {inst}")
_, inst, _ = song("@1 = square 25%\nA c")
check(inst[1][0] == 1, f"a square of 25%: {inst}")
# channels: sorted by name, lines adding to one, several names one line, case not counting in the notes
_, _, chans = song("B o2 c\nA C D\nA E\nCD g")
check([[e[1] for e in ev] for ev, _ in chans] == [[60, 62, 64], [36], [67], [67]], f"channels: {chans}")
check(song("A T150 O5 L8 V3 C")[2] == song("A t150 o5 l8 v3 c")[2], "the case of the notes does not count")
# comments; a channel's loop with no note in it refused
check(song("A c ; d e\n; a line of a comment\n")[2][0][0] == [("note", 60, 48)], "comments")
# errors: the line and the column
refused("A c\nA c64.", "line 2, column 3", "dots")
refused("A c5", "line 1, column 3", "length")
refused("A o4 c x", "line 1, column 8", "'x'")
refused("A [c d", "line 1, column 3", "]")
refused("A c ]", "line 1, column 5", "[")
refused("A c | d", "line 1, column 5", "|")
refused("A $ c $ d", "line 1, column 7", "$")
refused("A [$ c]", "line 1, column 4", "$")
refused("A c $ v3", "$", "no time")
refused("A @3 c", "line 1, column 3", "@3")
refused("A o9 g >c", "line 1, column 9", "out of reach")
refused("A c & r", "line 1, column 5", "&")
refused("A & c", "line 1, column 3", "&")
refused("A t0 c", "line 1, column 3", "tempo")
refused("A v16", "line 1, column 3", "volume")
refused("A q9", "line 1, column 3", "gate")
refused("A l c", "line 1, column 3", "l <length>")
# a digit is 0..9: no other that Unicode calls one
refused("A c\u00b2", "line 1, column 4", "'\u00b2'")
refused("A c\u0664", "line 1, column 4", "'\u0664'")
refused("A v\u00b2", "line 1, column 3", "volume")
refused("A @\u00e9 c", "line 1, column 3", "an instrument 0..99")
refused("@\u0661 = noise\nA c", "line 1, column 1", "a line is")
refused("@1 = noise decay \u0664\nA c", "line 1, column 18", "decay")
refused("#tail \u0664\nA c", "line 1, column 7", "#tail")
refused("x c d", "line 1, column 1", "instrument")
refused("AA c", "line 1, column 1")
refused("I c", "line 1, column 1")
refused("@1 = saw\nA c", "line 1", "wave")
refused("@1 = square 30%\nA c", "line 1, column 13", "12.5%")
refused("@1 = square sustain 16\nA c", "line 1, column 21", "sustain")
refused("@1 = noise attack\nA c", "line 1, column 12", "attack")
refused("@1 = noise\n@1 = noise\nA c", "line 2", "once")
refused("; only a comment\n", "no channel")
refused("A " + "c1&" * 171 + "c1", "longer")

if failed:
    print("\n".join(failed))
    sys.exit(1)
print("test_music.py: ok")
