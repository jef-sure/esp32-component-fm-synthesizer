# Music by notes

[По-русски](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/music-ru.md)

A song is a text file `*.mml` in the folder of sounds. MML, Music Macro Language, is how music was written for the
sound chips of home computers and consoles: letters are notes, numbers are lengths. The build assembles the text
into a compact song, and the mixer synthesizes it while it plays.

- [A first song](#a-first-song)
- [Notes and commands](#notes-and-commands)
- [Settings of the song](#settings-of-the-song)
- [The fm synthesizer](#the-fm-synthesizer)
- [The chip synthesizer](#the-chip-synthesizer)
- [The nes synthesizer](#the-nes-synthesizer)
- [Sets of instruments](#sets-of-instruments)
- [Echo](#echo)
- [Loudness](#loudness)
- [Errors](#errors)

## A first song

```mml
; two channels on FM: an instrument of its own for the tune, a sine for the bass
@1 bell = fm mod(mult 4 level 30 decay 900 sustain 0 release 700 percussive) car(attack 2 decay 5000 sustain 6 release 1200 percussive)
@2 bass = fm car(attack 6 decay 4000 sustain 8 release 400)
A t120 o5 l8 @bell v12 $ c e g > c < b g e4
B o3 l2 @bass v10 $ c g
```

A line is one of three things: a setting of the song (`#...`), an instrument (`@1 = ...`) or notes. A line of notes
begins with the name of a channel, `A` to `H`. All channels start together, each plays one note at a time.

Here channel A sets the tempo to 120 quarter notes a minute, takes octave 5 and eighth notes as the default length,
the instrument `bell` and the volume 12. Then come the notes; `$` marks the place where the channel's loop
begins. Every channel has its `$`, and both parts are four quarter notes long, so they stay together.

## Notes and commands

| MML | what it does |
|---|---|
| `A ...`, `CD ...` | notes of channel A; several names give the same notes to each of them. More lines with the same name continue the channel |
| `c d e f g a b` | notes; `+` or `#` after a note is a sharp, `-` is a flat: `f+`, `c#`, `b-` |
| `c4`, `c8.`, `c16..`, `c3` | the length after a note: 1 is a whole note, then 2, 4, 8, 16, 32, 64, and 3, 6, 12, 24, 48 for triplets. Each dot adds half of what was added before it |
| `r4` | a rest |
| `c4&c8`, `c4&d4` | a tie. The same pitch makes one longer note; another pitch continues the first note without a new attack |
| `o4`, `<`, `>` | the octave, 0 to 9 (`o4 a` is 440 Hz); one octave down, one up. 4 at the start |
| `l8`, `l8.` | the length of notes written without one; a quarter note at the start |
| `t150` | the tempo, 1 to 999 quarter notes a minute, for the whole song from this moment; 120 at the start |
| `v12` | the volume of the channel, 0 to 15; 15 at the start |
| `@1`, `@bell` | the instrument, by its number or name. A name ends at a space |
| `q6` | how much of its length a note sounds, in eighths, 1 to 8. The rest is its release; 8 at the start |
| `[c e g]3`, `[c d \| e]2` | a repeat, twice when there is no number. The part after `\|` is left out the last time |
| `$` | the start of the loop: after its last note the channel returns here. Without it the channel ends |
| `; ...` | a comment to the end of the line |

Names of channels are capital letters; in the commands case does not matter, and spaces are free.

Time is counted in ticks, 48 to a quarter note, so every length in the table is a whole number of ticks. Channels do not
wait for each other at `$`: if one part is a beat longer than another, they drift apart with every loop.

## Settings of the song

They stand before the instruments and the notes, each at most once.

| setting | what it does |
|---|---|
| `#synth fm` | the synthesizer: `fm`, `chip` or `nes`. Without it `fm`, or the one named by `SYNTH` in `fm_synth_sounds()` |
| `#set msx-music` | a [set of instruments](#sets-of-instruments) the song takes some of its instruments from |
| `#tail 300ms` | when all channels have played their notes, the song sounds this much longer and ends, cutting off what still rings; 0 to 65534 ms. Without it the song ends when the last note has died away |

An instrument is `@` with a number from 0 to 99, a name if you want one, and the description after `=`. A name begins
with a letter and has letters, digits, `_` and `-`. The description depends on the synthesizer. `@0` without a
description is a plain sine on `fm` and a square of 50% on the other two; a channel that names no instrument plays `@0`.

## The fm synthesizer

It is modelled on the OPL2 (YM3812), the chip of the AdLib card. A channel has two operators, a modulator and a
carrier. Each has a wave, a frequency that is a multiple of the note's, a level and an envelope. With `connect fm`
the output of the modulator shifts the phase of the carrier, and only the carrier is heard. The deeper the shift, the
more overtones; as the modulator has an envelope too, the timbre changes along the note, bright at the start and
soft at the end, as a struck string does. With `connect add` both are heard side by side.

```mml
#synth fm
@1 = fm mod(mult 2 level 20 attack 2 decay 300 sustain 6 release 100 feedback 4) car(mult 1 attack 5 decay 800 sustain 10 release 200) volume 14
A t120 o4 l4 @1 c e g > c2
```

An instrument is one line: `fm`, the settings of the modulator in `mod(...)`, those of the carrier in `car(...)`,
then `connect fm` (the default) or `connect add`, and `volume` 0 to 15 (15 by default). Without `mod(...)` the
modulator is silent and the carrier is a plain wave.

| setting of an operator | what it does |
|---|---|
| `mult 2` | its frequency relative to the note: 0.5, 1 to 10, 12 or 15, as on the OPL2; 1 by default. Whole ratios sound harmonic; a high modulator gives a metallic attack |
| `level 20` | quieter by 0.75 dB a step, 0 to 63; 0, the loudest, by default. For the modulator it is the depth of the shift |
| `feedback 5` | only for the modulator: its output is added to its own phase, 0 to 7, and the tone gets harsher, up to noise; 0 by default |
| `wave half-sine` | `sine` (the default), `half-sine` (the lower half is silent), `abs-sine` (the lower half is turned up), `quarter-sine` (only the rising quarters) |
| `attack 5` | ms from silence to the top; `never` keeps the operator silent; 0 by default |
| `decay 800`, `release 200` | how fast it falls to the sustain level, and how fast it dies after the note: ms for a fall of 96 dB; `never` stops the stage; 0 by default |
| `sustain 10` | the level held while the note sounds: 15 is the top, each step is 3 dB lower, 0 is 93 dB lower; 15 by default |
| `percussive` | the sustain is not held: the level goes on falling at the pace of the release. This is how a struck or plucked instrument behaves |
| `ksr` | the envelope runs much faster on high notes. Without it, a little faster |
| `ksl 3` | quieter on high notes: 0, 1.5, 3 or 6 dB an octave above G0; 0 by default |
| `vibrato`, `tremolo` | the pitch wavers by 7 cents at 6.1 Hz; the level by 1 dB at 3.7 Hz |

The times are those of the lowest notes, as the envelope of the OPL2 runs faster with pitch. The attack rises
along a curve, the decay and the release are straight lines in decibels.

To make an instrument, start from the ready one closest to it: their descriptions are in
[tools/music_sets/msx-music.mml](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/tools/music_sets/msx-music.mml).
Copy the line into the song, then change `level` of the modulator, then its `mult`.

## The chip synthesizer

The simple waves of the first sound chips: a square with a duty of 12.5, 25 or 50%, a triangle and noise.

```mml
; a march: the tune, a bass, a drum
#synth chip
@1 = square 25% attack 2 decay 60 sustain 9 release 40
@2 = triangle release 30
@3 = noise decay 40 sustain 0
A t132 o5 l8 @1 v13 $ c e g > c4 < g e c [d f a]2 g4
B @2 o3 l4 $ c g c g d a g2
C @3 o6 l8 v9 $ [c r c c]4
```

An instrument is a wave (`square 25%`, `square` for 50%, `triangle`, `noise`) and its envelope:

| setting | what it does |
|---|---|
| `attack 2` | ms from silence to the top; 0 by default |
| `decay 60` | ms from the top down to the sustain level; 0 by default |
| `sustain 9` | the level held while the note sounds, 0 to 15; 15 by default |
| `release 40` | ms from there to silence after the note; 0 by default |
| `volume 12` | the volume of the instrument, 0 to 15; 15 by default |

The pitch of noise follows the note, so a high note hisses and a low one rumbles.

## The nes synthesizer

It is modelled on the 2A03 of the NES console. Instruments are written as on `chip`, with these differences:

- `square` can also be `75%`. Its frequency comes from the 11-bit timer of the console, so high notes are slightly
  out of tune, as they were there. A note too low for the timer sounds an octave higher, or two.
- `triangle` is a staircase of 32 steps with no volume control: `v` and `volume` do not change it, and it
  sounds at full level until its envelope reaches silence.
- `noise long` (the default) is a hiss, `noise short` repeats every 93 steps and sounds metallic. The console has
  16 noise frequencies, and the nearest one to the note is taken.
- The volume of a channel has 16 steps.

```mml
#synth nes
@1 lead = square 75% decay 120 sustain 7 release 60
@2 bass = triangle release 20
@3 hat = noise short decay 40 sustain 0 volume 8
A t140 o5 l8 @lead $ e g a4 g e d4
B o3 l4 @bass $ c g a g
C o7 l8 @hat $ [c r]4
```

## Sets of instruments

`#set` gives the song ready instruments:

```mml
#synth fm
#set msx-music
A t110 o4 l8 @piano c e g > c < g e c4
B o2 l4 @acoustic-bass c g c g
```

Two sets come with the component, in
[tools/music_sets](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/tools/music_sets):

- `msx-music` for `fm`, with the numbers and names of the built-in instruments of the YM2413, the chip of MSX-MUSIC:
  1 `violin`, 2 `guitar`, 3 `piano`, 4 `flute`, 5 `clarinet`, 6 `oboe`, 7 `trumpet`, 8 `organ`, 9 `horn`,
  10 `synth`, 11 `harpsichord`, 12 `vibraphone`, 13 `synth-bass`, 14 `acoustic-bass`, 15 `electric-guitar`.
  The settings were made for this synthesizer, they are not those of the chip.
- `chip` for `chip` and `nes`: 0 `square`, 1 `lead`, 2 `thin`, 3 `pluck`, 4 `pad`, 5 `bass`, 6 `kick`, 7 `hat`,
  8 `snare`.

A set of your own is a file in the folder `sets` beside the songs, `main/sounds/sets/bells.mml` for `#set bells`. It has a
line `#synth` and instruments, no notes:

```mml
#synth fm
@1 bell = fm mod(mult 4 level 30 decay 900 sustain 0 release 700 percussive) car(attack 2 decay 5000 sustain 6 release 1200 percussive)
@2 glass = fm mod(mult 7 level 34 decay 400 sustain 0 release 300 percussive) car(attack 1 decay 3000 sustain 3 release 900 percussive)
```

A set of your own takes the place of a ready one with the same name. An instrument written in the song takes the place of the one
with the same number in the set. Of a song with `#set`, only the
instruments it uses get into the firmware.

A song without `#set` keeps every number from `@0` to the highest one it defines, the gaps included, at 28 bytes each on
`fm` and 10 on the other two. Number the instruments from 0 or 1 without gaps: one instrument `@90` makes a song 2.5 KB larger.

## Echo

Short notes sound flat on their own; an echo gives them depth. There is no command for it, but two more channels will do: they
play the same notes later and quieter.

```mml
; the tune on A, its echo on B a quarter later and on C a half later
#synth fm
@1 = fm mod(mult 5 level 45 attack 12 decay 14000 sustain 0 release 2000 percussive) car(attack 12 decay 14000 sustain 0 release 2100)
@2 = fm mod(mult 5 level 50 attack 20 decay 14000 sustain 0 release 5000 percussive) car(level 7 attack 20 decay 14000 sustain 0 release 5000)
@3 = fm mod(mult 5 level 55 attack 30 decay 14000 sustain 0 release 5000 percussive) car(level 14 attack 30 decay 14000 sustain 0 release 5000)
A t120 @1
B r4 @2
C r2 @3
ABC o4 l4 q2 v13 $ e g b r a f+ d r
```

The line `ABC` gives the same notes to all three channels, and the rests before it make the delay. The rests stand before `$`, so
they are played once, and the delay stays the same on every round. `q2` keeps the notes short, or the echo
drowns in them.

The instruments of the echo differ from the first one in four things: a larger `level` of the carrier makes the note quieter, a
larger `level` of the modulator makes it duller, a longer `attack` softens its start, and a longer `release` lets it fade more
slowly. For a simpler echo, leave out `C` and `@3`. On `chip` and `nes` a lower `v` in the lines `B` and `C` is enough; then take `v13` out of the common line and give it to `A`.

## Loudness

One channel at full volume (`v15`, an instrument with `volume 15`, the envelope at its top) reaches a quarter of
full scale, so four such channels fit without distortion. With `connect add` a channel can be twice as loud. When
there are more, lower `v`: the mixer cuts off what goes over the scale, and that is heard as crackling.

Recorded sounds are added to the same sum, so leave some room for them too, or lower the music while a sound plays:
`fm_synth_output_music_level()` in [the API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md#volumes).

## Errors

The build stops at a mistake and names the file, the line and the column:

```
/home/me/clock/main/sounds/morning.mml: line 4, column 22: 'x' is no command of the notes
```
