# Changes

## 0.1.1 - 2026-12-24

- The file of sounds keeps the names of its sounds and songs, the names of
  their files: `fm_synth_sounds_find()` gives the number of a name,
  `fm_synth_sounds_name()` the name of a number. This is for a program that
  learns what to play only at run time, from a script or a setting. The names
  lie after everything else, and the rest of the file is byte for byte as
  0.1.0 wrote it, so a reader that does not know them, as DGX-GE's, reads the
  file as before; a file of 0.1.0 opens here with no names.
- A music, or silence, asked for with no fade while one fades out for another
  begins at once, as `fm_synth_mixer_music()` says it does. It waited for the
  end of that fade.
- A sound numbered 32768 or more that goes round no longer reads through a
  null pointer at its first round, and `fm_synth_mixer_stop()` finds it. A file
  of more than 32767 songs does not open.
- `fm_synth_mixer_free()` leaves the mixer's lock in its place. It cleared the
  lock and put it back, so a task filling at that moment could go in without it
  and read voices already freed.
- A damaged file whose count of samples is near 2^32 does not open on a 32-bit
  chip. The size of its data wrapped round, passed the check, and playing it
  read past the end of the file.

## 0.1.0 - 2026-12-23

The first version. The code comes from the game engine
[DGX-GE](https://github.com/jef-sure/esp32-component-dgx-ge), where it is the
sound of games; here it depends on ESP-IDF alone. The files of sounds and the
songs keep the formats they had there (`DGSN` 1 and 2, `DGMU` 1 and 2), and
the same song gives the same samples, made in blocks: `fm` takes a quarter fewer
instructions than it did there. Two faults of its fades are gone: the last sample
of a music faded out to silence sounded at full volume, a click; and a music asked
for just as another was about to fade in, still silent, never began.

- Music by notes on three synthesizers: `fm`, after the OPL2, the default one;
  `chip`, a square, a triangle and noise; `nes`, after the 2A03. A song is a
  text in MML of up to eight channels; two sets of instruments come with the
  component. `fm_synth_use()` in CMake chooses which synthesizers the firmware
  carries.
- Settings of `fm` the OPL2 does not have: an operator that depends on the
  loudness of the note (`velocity`), a hold at the top of the envelope (`hold`)
  and a slow fall while the note sounds (`fade`), a frequency of any ratio to
  the note's (`mult 3.5`, `detune`) or a constant one (`freq`), the depth of
  `vibrato` and `tremolo`, and for the instrument their speed and a delay
  (`lfo`, `delay`). A song that uses any of them is `DGMU` 3, which DGX-GE
  up to 0.7 does not play; the others are as they were, byte for byte.
- A mixer of recorded sounds: WAV files kept as IMA ADPCM or 8 bits, mono or
  stereo, played on voices beside the music, with separate volumes, and fades
  from one song to another.
- `fm_synth_sounds(<folder> PREFIX <P>)`: a folder of WAV files and songs built
  into the firmware by one line of CMake, with a header of their numbers. The
  same from the command line and from Python, `tools/fm_synth_sounds.py`.
- `fm_synth_output_open()`: the mixer under a FreeRTOS lock as the source of a
  task that feeds the speaker, that of jef-sure/boards or the program's own.
- A song without the mixer (`fm_synth.h`), written to a WAV file or compiled to
  WebAssembly: `tools/synth/`. The mixer and the synthesizers built on a
  computer with make: `host/fm_synth_host.mk`.
- The example `chimes`: a melody, a tick every second and a bell on the button,
  for the CYD (ESP32-2432S028R) and for a computer.
