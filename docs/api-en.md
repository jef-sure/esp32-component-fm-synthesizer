# The API

[По-русски](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-ru.md)

The headers in [include/](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/include) describe
every function in full. This page shows how the parts fit together.

- [From files to the speaker](#from-files-to-the-speaker)
- [Opening the sound](#opening-the-sound)
- [Playing](#playing)
- [Volumes](#volumes)
- [One mixer, to the end of the program](#one-mixer-to-the-end-of-the-program)
- [The lock](#the-lock)
- [Stereo and a task of your own](#stereo-and-a-task-of-your-own)
- [The folder of sounds: fm_synth_sounds()](#the-folder-of-sounds-fm_synth_sounds)
- [Which synthesizers: fm_synth_use()](#which-synthesizers-fm_synth_use)
- [Sounds that repeat, are stereo or have 8 bits](#sounds-that-repeat-are-stereo-or-have-8-bits)
- [The command line](#the-command-line)
- [A song without the mixer](#a-song-without-the-mixer)
- [In the browser](#in-the-browser)
- [On the computer, with make](#on-the-computer-with-make)
- [Memory and time](#memory-and-time)
- [A checkout in a project](#a-checkout-in-a-project)

## From files to the speaker

| part | header | what it is |
|---|---|---|
| the sounds, `fm_synth_sounds_t` | `fm_synth_mixer.h` | a file in flash with recordings and songs, each kind numbered from 0. It is read in place and not copied to RAM |
| the mixer, `fm_synth_mixer_t` | `fm_synth_mixer.h` | plays recordings on voices and one song beside them, and gives the sum as 16-bit samples |
| the output, `fm_synth_output_t` | `fm_synth_output.h` | what the program plays through: a small structure of functions over the mixer |
| the start, `fm_synth_output_open()` | `fm_synth_freertos.h` | opens the first two, starts the task that sends samples to the speaker, and returns the output |

A voice is a place for one playing sound. Their number is set at the start.

## Opening the sound

```c
#include "clock_sounds.h"
#include "fm_synth_freertos.h"

/* starts a task that calls source(ctx, samples, count) again and again and sends the samples to the speaker */
bool speaker_start(fm_synth_source_t source, void *ctx, uint32_t *rate_out);

fm_synth_output_t clock_sound_open(void)
{
    static fm_synth_mixer_t  mixer;
    static fm_synth_sounds_t sounds;

    return fm_synth_output_open(&mixer, &sounds, clock_sounds, clock_sounds_size,
                                4,              /* voices: how many sounds play at once */
                                22050,          /* the sample rate of the speaker */
                                80,             /* the volume, of 255 */
                                speaker_start);
}
```

With [jef-sure/boards](https://github.com/jef-sure/esp32-component-boards) `speaker_start` is its `board_sound_start`.
`board_sound_init()` gives the rate and, for some boards, a volume in percent, `mixer_volume`; 0 means that the board has none, as
the CYD, and the program chooses it. Both cases are in the program of the
[README](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/README.md). The README also has a whole
`speaker_start` for an amplifier on I2S.

The task asks for 16-bit mono samples. `rate_out` may be `NULL`; `fm_synth_output_open()` passes `NULL`, as it already
knows the rate.

If there is no sound, all fields of the returned output are `NULL`. This happens when the rate is 0, the start
function returned `false`, the file is not a file of sounds, or memory ran out. The functions below do nothing with
such an output, so a program for boards with and without a speaker needs no checks.

## Playing

`sound` is the output returned by `fm_synth_output_open()`. The numbers are from the header made in the build.

```c
fm_synth_output_play(&sound, CLOCK_SOUND_TICK);          /* from the start, over everything that plays */
fm_synth_output_stop(&sound, CLOCK_SOUND_TICK);          /* -1: all sounds; the music goes on */
fm_synth_output_music(&sound, CLOCK_MUSIC_MORNING, 0);   /* at once */
fm_synth_output_music(&sound, CLOCK_MUSIC_NIGHT, 500);   /* the first fades out in 500 ms, the second comes in as long */
fm_synth_output_music(&sound, -1, 500);                  /* silence after a fade */
if (fm_synth_output_music_now(&sound) < 0) {
    /* no music: it has ended or was stopped */
}
```

A sound that is already playing starts again from its beginning. When all voices are taken, the one that started
first is replaced. A song asked for while it plays goes on and does not start again; to start it
again, stop it first. A song without `$` ends by itself, and `fm_synth_output_music_now()` then returns -1.

`fm_synth_output_t` can also be filled by the program: with a buzzer in place of a speaker, give functions of your own in
`play` and `stop` and leave the rest `NULL`. The code that plays sounds stays the same.

The functions of the mixer do the same and a little more. `fm_synth_mixer_play()` takes a volume of 0 to 255 for this
sound and a pan of -127 (left) to 127 (right):

```c
fm_synth_mixer_play(&mixer, CLOCK_SOUND_TICK, 128, -60); /* at half volume, to the left on a stereo output */
if (!fm_synth_mixer_busy(&mixer)) {
    /* no recorded sound plays */
}
```

The file of sounds also keeps the names of its files, without `.wav` and `.mml`. A program that learns the sound to play only
at run time, from a script or a setting, finds its number by the name:

```c
fm_synth_mixer_play(&mixer, fm_synth_sounds_find(&sounds, "tick", false), 255, 0); /* -1, no such sound: nothing */
int night = fm_synth_sounds_find(&sounds, "night", true); /* a music: CLOCK_MUSIC_NIGHT, or -1 */
if (night >= 0) fm_synth_mixer_music(&mixer, night, 500); /* -1 would stop the music */
if (!fm_synth_sounds_name(&sounds, 0, false)) {
    /* a file without names: made before 0.1.1 */
}
```

The names lie after everything else in the file. A file made before version 0.1.1 has none: `fm_synth_sounds_find()`
returns -1 and `fm_synth_sounds_name()` returns `NULL`. The rest of the file is the same as before, so DGX-GE reads the new
file as it read the old one.

## Volumes

```c
fm_synth_mixer_volume(&mixer, 80);                     /* of everything, 0..255 */
fm_synth_mixer_effects_volume(&mixer, 255);            /* of recorded sounds */
fm_synth_mixer_music_volume(&mixer, 160);              /* of the music */
fm_synth_output_music_level(&sound, 30, 500);          /* the music down to 30 percent in 500 ms */
fm_synth_output_music_level(&sound, 100, 500);         /* and back */
```

The first three suit the settings of the person who uses the device: they are independent, and the second and the
third are multiplied by the first. `music_level` is for the program itself, to make the music quieter under speech or an alarm.
It is applied on top of the volumes and leaves them as they were, and it stays for the next songs too.

## One mixer, to the end of the program

A program opens the sound once. There is no function that closes what `fm_synth_output_open()` opened, so `mixer` and `sounds`
must be `static` or live in memory that is never freed: the task reads them until the program ends.

A board has one speaker, so a second mixer would have nowhere to play. To close the sound, the task that takes samples
from the mixer would have to be stopped first, and it is usually blocked in a write to the hardware; how to
stop it depends on the board. When there is nothing to play, the task sends silence.

`fm_synth_mixer_free()` gives back the memory of a mixer. It is meant for a mixer that no task is filling, as in the program
[for the computer](#on-the-computer-with-make) below.

The lock below is one for the program for the same reason, so a second `fm_synth_output_open()` would share it with the first.

## The lock

The task of the speaker fills its buffer while the program starts and stops sounds, so both work with the same mixer from
different tasks. `fm_synth_output_open()` creates a FreeRTOS mutex and gives it to the mixer before the task starts. From
then on every function of the mixer and of the output takes the mutex itself, and they can be called from any task
without a lock around them. Do not hold `mixer.lock` around their calls: the mutex is not recursive, and the
second take would wait forever. They cannot be called from an interrupt.

A mixer you initialize yourself has no lock until you set the field `lock`.

## Stereo and a task of your own

`fm_synth_output_open()` makes a mono mixer. For stereo, do what it does by hand: open the sounds, make a mixer with two
channels, set the lock, start the task. This is a whole program for an I2S DAC or amplifier:

```c
#include "clock_sounds.h"
#include "driver/i2s_std.h"
#include "fm_synth_mixer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

enum { PIN_BCLK = 26, PIN_WS = 25, PIN_DATA = 22, RATE = 44100, FRAMES = 256 };

static fm_synth_mixer_t  mixer;
static fm_synth_sounds_t sounds;
static SemaphoreHandle_t guard;

static void mixer_lock(bool take)
{
    if (take) xSemaphoreTake(guard, portMAX_DELAY);
    else xSemaphoreGive(guard);
}

static void speaker_task(void *speaker)
{
    static int16_t samples[2 * FRAMES]; /* left, right, left, right... */
    for (;;) {
        fm_synth_mixer_fill(&mixer, samples, FRAMES);
        size_t written;
        i2s_channel_write(speaker, samples, sizeof(samples), &written, portMAX_DELAY); /* waits for room */
    }
}

void app_main(void)
{
    if (!fm_synth_sounds_open(&sounds, clock_sounds, clock_sounds_size)) return;
    if (!fm_synth_mixer_init(&mixer, &sounds, 4, RATE, 2)) return;
    fm_synth_mixer_volume(&mixer, 80);

    i2s_chan_handle_t       speaker;
    const i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    const i2s_std_config_t  std     = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED, .bclk = PIN_BCLK, .ws = PIN_WS, .dout = PIN_DATA, .din = I2S_GPIO_UNUSED},
    };
    ESP_ERROR_CHECK(i2s_new_channel(&channel, &speaker, NULL));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(speaker, &std));
    ESP_ERROR_CHECK(i2s_channel_enable(speaker));

    guard = xSemaphoreCreateMutex();
    if (!guard) return;
    mixer.lock = mixer_lock; /* before the task starts */
    if (xTaskCreate(speaker_task, "speaker", 4096, speaker, 5, NULL) != pdPASS) return;

    fm_synth_mixer_music(&mixer, CLOCK_MUSIC_MORNING, 2000); /* it comes in over two seconds */
}
```

The music is mono and is heard in the middle. A mono recording is placed by the pan of `fm_synth_mixer_play()`, a stereo
one plays as it is. `fm_synth_mixer_output(&mixer)` gives an output over such a mixer too, if the rest of the program plays through one.

The larger `RATE` is, the more the synthesizer computes: its work is proportional to the rate.

## The folder of sounds: fm_synth_sounds()

```cmake
idf_component_register(SRCS "clock.c")
fm_synth_sounds(sounds PREFIX CLOCK SYNTH fm)
```

The call goes after `idf_component_register()` in the `CMakeLists.txt` of a component that has sources. The path is counted from
this file, or is absolute.

- `*.wav` in the folder are sounds, `*.mml` are songs, `sets/*.mml` are your sets of instruments. Other files, hidden files and
  other folders are ignored.
- `PREFIX` begins every name in the header, capital letters, digits and `_`. Two folders of one program need different
  prefixes.
- `SYNTH` is the synthesizer of songs that have no `#synth`; `fm` if omitted.

For the prefix `CLOCK` the header is `clock_sounds.h`:

- `CLOCK_SOUND_TICK` and `CLOCK_MUSIC_MORNING`, the numbers of `tick.wav` and `morning.mml`. Each kind is
  numbered in the order of the names of the files, so a new file can shift the numbers: use the names, do not store the numbers.
- `CLOCK_SOUND_COUNT` and `CLOCK_MUSIC_COUNT`, how many there are.
- `clock_sounds` and `clock_sounds_size`, the file in flash.

Other components that require this one can include the header as well. A sound and a song may have the same name.

The build makes the file again when something in the folder changes. It detects changed contents by the time of the
file, so a file replaced by an older one with the same name needs a `touch`.

## Which synthesizers: fm_synth_use()

```cmake
fm_synth_use(chip fm)
```

It lists the synthesizers that go into the firmware: `fm`, `chip`, `nes`. Without this line there is only `fm`. It is used
once in the whole program, in `main/CMakeLists.txt` after `idf_component_register()`. A song for a synthesizer that was left
out does not play, `fm_synth_output_music_now()` returns -1, and the log has one line about it:

```
W (512) fm-synth: music 0: its synthesizer chip is not in this build (fm_synth_use): it plays nothing
```

When such a song is asked for with a fade while another one plays, this line is written later, from inside
`fm_synth_mixer_fill()`, on the stack of the task that sends the samples. Writing to the log takes much more stack than the
synthesizer, so leave room for it: the programs on I2S here and in the README give their task 4096 bytes. With
`jef-sure/boards` the size is `CONFIG_BOARD_SOUND_TASK_STACK`, 3072 bytes by default.

In C, `fm_synth_built(FM_SYNTH_IS_CHIP)` tells whether a synthesizer is in the firmware.

## Sounds that repeat, are stereo or have 8 bits

The folder is the short way: every recording in it becomes mono 4-bit ADPCM and plays once. For anything else, write
a small Python script with the class `Sounds`. For example `main/sounds.py`:

```python
import sys

sys.path.insert(0, "managed_components/jef-sure__fm-synthesizer/tools")
from fm_synth_sounds import Sounds

sounds = Sounds()
sounds.add_sound("tick", wav="main/tick.wav")
sounds.add_sound("hum", wav="main/hum.wav", loop=True, codec="pcm8")
sounds.add_sound("rain", wav="main/rain.wav", stereo=True, gain=0.5)
with open("main/morning.mml") as notes:
    sounds.add_music("morning", notes.read())
sounds.write("main/clock_sounds.bin", "main/clock_sounds.h", "CLOCK")
```

Run it from the folder of the project whenever a sound changes:

```sh
python3 -B main/sounds.py
```

ESP-IDF embeds the file, and the header is the same as from the folder:

```cmake
idf_component_register(SRCS "clock.c" INCLUDE_DIRS "." EMBED_FILES "clock_sounds.bin")
```

| argument of `add_sound` | what it does |
|---|---|
| `wav=` or `samples=`, `rate=` | a WAV file, or a list of 16-bit values and its rate; for stereo a list of pairs |
| `loop=True` | the sound loops until it is stopped |
| `codec="pcm8"` | 8 bits a sample; the default `"adpcm"` has 4 |
| `stereo=True` | keeps two channels, as the middle and the difference. The difference is stored at half the rate, `side=0` keeps the full rate, `side=None` stores left and right as they are |
| `gain=0.5` | the loudness relative to the recording |

`add_set(name, text)` adds a set of instruments and goes before the songs that use it. Sounds and songs are numbered in the order
they are added. The script needs only the standard library, so the Python of ESP-IDF is enough.

## The command line

What `fm_synth_sounds()` does in the build can be done by hand:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
python3 -B $T/fm_synth_sounds.py main/sounds -o clock_sounds.bin -H clock_sounds.h --prefix CLOCK
```

One song, into the compact form the synthesizer plays, and then into a WAV file. `make` builds the second tool from the C of the
component:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
python3 -B $T/fm_synth_music.py main/sounds/morning.mml morning.dgmu --sets main/sounds/sets
make -C $T/synth BUILD=$PWD/build/synth
build/synth/fm_synth_wav morning.dgmu morning.wav 22050 30
```

Both Python tools take `--synth chip`, the synthesizer for songs that do not name one. A looping song is cut after the
number of seconds given last.

## A song without the mixer

`fm_synth.h` plays one song with no mixer, sounds or board. The samples are the same as from the mixer at full
volume: mono, 16 bits.

```c
#include "fm_synth.h"

/* the first count samples of a song; what is left after its end is silence */
bool first_samples(const uint8_t *song, size_t size, int16_t *samples, size_t count)
{
    if (fm_synth_song_check(song, size) != 0) return false; /* 1: not a song, 2: its synthesizer is not in this build */
    fm_synth_song_player_t *player = fm_synth_song_player_new(song, size, 22050);
    if (!player) return false;
    fm_synth_song_render(player, samples, count); /* returns fewer than count when the song has ended */
    fm_synth_song_player_free(player);
    return true;
}
```

`fm_synth_song_render()` can be called again for the next samples. `fm_synth_music_render()` does all of this in one call. The song is
read in place, so its bytes must stay while the player exists.

## In the browser

The same C can be compiled to WebAssembly:

```
make -C managed_components/jef-sure__fm-synthesizer/tools/synth wasm BUILD=$PWD/build/synth
```

This needs `emcc` from [Emscripten](https://emscripten.org/docs/getting_started/downloads.html), which is not a part of ESP-IDF; the comment
at the top of [tools/synth/Makefile](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/tools/synth/Makefile) says how to
install it. The result is `fm_synth.wasm`, all three synthesizers with no JavaScript around them. In the page, `wasm`
is the bytes of this file and `dgmu` those of a song made by `fm_synth_music.py`:

```js
const module = await WebAssembly.compile(wasm);
const imports = {}; // if the module asks for anything, empty functions are enough
for (const i of WebAssembly.Module.imports(module)) (imports[i.module] ??= {})[i.name] = () => 0;
const e = (await WebAssembly.instantiate(module, imports)).exports;
if (e._initialize) e._initialize();

const song = e.malloc(dgmu.length);
new Uint8Array(e.memory.buffer, song, dgmu.length).set(dgmu);
const player = e.fm_synth_song_player_new(song, dgmu.length, 22050); // 0: not a song
const out = e.malloc(2 * 1024);
const given = e.fm_synth_song_render(player, out, 1024);             // fewer than 1024: the song has ended
const samples = new Int16Array(e.memory.buffer, out, 1024);          // mono, -32768..32767
e.fm_synth_song_player_free(player);
```

Its memory is 16 MB and does not grow, so `samples` stays valid. Play them in an `AudioContext` with the same sample rate.

## On the computer, with make

The mixer and the synthesizers are plain C, and a test or a tool of yours can build them without ESP-IDF.
`host/fm_synth_host.mk` gives the list of sources and the include path. It does not take `fm_synth_output_open()`, which needs FreeRTOS.

This program writes the first ten seconds of the music as samples. `host/listen.c`:

```c
#include <stdio.h>

#include "clock_sounds.h"
#include "fm_synth_mixer.h"

int main(void)
{
    fm_synth_sounds_t sounds;
    fm_synth_mixer_t  mixer;
    if (!fm_synth_sounds_open(&sounds, clock_sounds, clock_sounds_size)) return 1;
    if (!fm_synth_mixer_init(&mixer, &sounds, 4, 22050, 1)) return 1;
    fm_synth_mixer_music(&mixer, CLOCK_MUSIC_MORNING, 0);
    for (int i = 0; i < 10 * 50; ++i) {
        int16_t samples[22050 / 50];
        fm_synth_mixer_fill(&mixer, samples, 22050 / 50);
        fwrite(samples, sizeof(samples), 1, stdout);
    }
    fm_synth_mixer_free(&mixer);
    return 0;
}
```

The synthesizer writes one kind of message to the log, through ESP-IDF's `esp_log.h`. There is no such header on the computer,
so your build has to supply one. `host/esp_log.h`:

```c
#pragma once
#include <stdio.h>
#define ESP_LOGW(tag, format, ...) fprintf(stderr, "W (%s) " format "\n", tag, ##__VA_ARGS__)
```

And `host/Makefile`:

```makefile
FM_SYNTH := ../managed_components/jef-sure__fm-synthesizer
include $(FM_SYNTH)/host/fm_synth_host.mk

CFLAGS   ?= -O2
CPPFLAGS += -I. -Ibuild $(FM_SYNTH_HOST_CPPFLAGS) -DFM_SYNTH_FM=1

build/listen: listen.c build/clock_sounds.o $(FM_SYNTH_HOST_SRCS)
	$(CC) $(CPPFLAGS) $(CFLAGS) $^ -o $@

build/clock_sounds.o: $(wildcard ../main/sounds/*)
	mkdir -p build
	python3 -B $(FM_SYNTH)/tools/fm_synth_sounds.py ../main/sounds -o build/clock_sounds.bin -H build/clock_sounds.h --prefix CLOCK
	cd build && ld -r -b binary -z noexecstack clock_sounds.bin -o clock_sounds.o
```

On Linux with ALSA this plays it:

```
make -C host build/listen && host/build/listen | aplay -f S16_LE -r 22050
```

Here the synthesizers are chosen by definitions, `-DFM_SYNTH_FM=1`, `-DFM_SYNTH_CHIP=1`, `-DFM_SYNTH_NES=1`; with none of them there
is FM alone.

## Memory and time

Flash, for the ESP32 with ESP-IDF 6.0.1 and its default optimization, by `idf.py size-files`. The code and tables of the music
depend on `fm_synth_use()`:

| synthesizers | the music, bytes |
|---|---|
| `fm` | 8337 |
| `chip` | 4147 |
| `nes` | 4645 |
| `chip nes fm` | 10078 |

The mixer adds 2557 bytes and the start on FreeRTOS 235. In a song a note takes 2 or 3 bytes, an instrument 28 bytes on
`fm` (56 in a song that uses a setting the OPL2 does not have) and 10 on the other two. A recording takes 4 bits a sample in ADPCM, 8 in `pcm8`.

RAM, by the sizes of the structures on a 32-bit chip:

| what | bytes |
|---|---|
| the mixer, `fm_synth_mixer_t` | 28 |
| each voice | 60 |
| the music, with `fm` in the firmware | 84, and 76 for each channel of the largest song |
| the music, without `fm` | 68, and 36 for each channel |

Voices and the state of the music are allocated once, when the sound is opened. If the folder has no songs, nothing is allocated for the music.

Time for one sample of one channel. The instructions are an estimate from the compiled code, not a measurement on a chip.
The second column was measured on a desktop computer; it only shows how the synthesizers compare with each other.

| synthesizer | instructions, estimate | on a computer, ns |
|---|---|---|
| `chip` | 40 | 2.0 |
| `nes` | 40 | 2.5 |
| `fm` | 130, or 270 with vibrato and tremolo | 6.6, or 11.5 with vibrato and tremolo |

At 22050 Hz four channels are 3.5 million instructions a second on `chip` and `nes` and 11 million on `fm`. With one instruction a cycle
that is 1.5% and 5% of an ESP32 core at 240 MHz; waiting for the flash adds to it. Channels that are silent are not computed.

## A checkout in a project

To build a project with a clone of the repository in place of the version from the registry, make the folder
`components/jef-sure__fm-synthesizer` in the project, with a link to each part of the clone. These lines run in the project's folder,
beside which the clone lies:

```sh
mkdir -p components && mkdir components/jef-sure__fm-synthesizer &&
    (cd components/jef-sure__fm-synthesizer && ln -s ../../../esp32-component-fm-synthesizer/* .)
```

The name matters: by it ESP-IDF takes this folder over the registry's version. Under another name the build has two copies of the
component and does not say so.
