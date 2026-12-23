# API

[In English](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-en.md)

Каждая функция подробно описана в заголовках, в папке
[include/](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/include). Здесь показано, как части
работают вместе.

- [От файлов до динамика](#от-файлов-до-динамика)
- [Как открыть звук](#как-открыть-звук)
- [Как играть](#как-играть)
- [Громкость](#громкость)
- [Один микшер до конца программы](#один-микшер-до-конца-программы)
- [Блокировка](#блокировка)
- [Стерео и своя задача](#стерео-и-своя-задача)
- [Папка звуков: fm_synth_sounds()](#папка-звуков-fm_synth_sounds)
- [Какие синтезаторы: fm_synth_use()](#какие-синтезаторы-fm_synth_use)
- [Звуки по кругу, стерео и 8 бит](#звуки-по-кругу-стерео-и-8-бит)
- [Командная строка](#командная-строка)
- [Мелодия без микшера](#мелодия-без-микшера)
- [В браузере](#в-браузере)
- [На компьютере, через make](#на-компьютере-через-make)
- [Память и время](#память-и-время)
- [Клон репозитория в проекте](#клон-репозитория-в-проекте)

## От файлов до динамика

| часть | заголовок | что это |
|---|---|---|
| звуки, `fm_synth_sounds_t` | `fm_synth_mixer.h` | файл во flash с записями и мелодиями, и те и другие нумеруются с 0. Читается на месте, в оперативную память не копируется |
| микшер, `fm_synth_mixer_t` | `fm_synth_mixer.h` | играет записи на голосах и рядом с ними одну мелодию, отдаёт сумму 16-битными отсчётами |
| выход, `fm_synth_output_t` | `fm_synth_output.h` | то, через что играет программа: небольшая структура с функциями поверх микшера |
| запуск, `fm_synth_output_open()` | `fm_synth_freertos.h` | открывает звуки и микшер, запускает задачу, которая отправляет отсчёты в динамик, и возвращает выход |

Голос - место для одного играющего звука. Сколько их будет, задаётся при запуске.

## Как открыть звук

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

С [jef-sure/boards](https://github.com/jef-sure/esp32-component-boards) вместо `speaker_start` берётся её функция
`board_sound_start`. `board_sound_init()` даёт частоту, а для некоторых плат и громкость в процентах, `mixer_volume`; 0 значит, что у
платы её нет, как у CYD, и громкость выбирает программа. Оба случая учтены в программе из
[README](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/README-ru.md). Там же есть полный
`speaker_start` для усилителя на I2S.

Задача просит 16-битные отсчёты моно. `rate_out` может быть `NULL`: `fm_synth_output_open()` передаёт именно `NULL`, частоту ей
уже сказали.

Если звука нет, все поля возвращённого выхода равны `NULL`. Так бывает, когда частота равна 0, функция запуска вернула `false`,
файл оказался не файлом звуков или не хватило памяти. С таким выходом функции ниже ничего не делают, поэтому программе для плат с
динамиком и без него проверки не нужны.

## Как играть

`sound` - выход, который вернула `fm_synth_output_open()`. Номера берутся из заголовка, сделанного при сборке.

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

Звук, который уже играет, начинается сначала. Если заняты все голоса, новый звук встаёт на место того, что начался раньше всех. Мелодия, которую
попросили ещё раз во время игры, продолжается, а не начинается заново; чтобы начать её заново, сперва остановите её. Мелодия
без `$` кончается сама, и `fm_synth_output_music_now()` после этого возвращает -1.

Программа может заполнить `fm_synth_output_t` и сама: если вместо динамика пищалка, поставьте в `play` и `stop` свои функции, а
остальное оставьте `NULL`. Код, который играет звуки, от этого не меняется.

Функции микшера делают то же и чуть больше. `fm_synth_mixer_play()` принимает громкость этого звука от 0 до 255 и его место между
левым и правым каналом, от -127 (слева) до 127 (справа):

```c
fm_synth_mixer_play(&mixer, CLOCK_SOUND_TICK, 128, -60); /* at half volume, to the left on a stereo output */
if (!fm_synth_mixer_busy(&mixer)) {
    /* no recorded sound plays */
}
```

Файл звуков хранит и имена своих файлов, без `.wav` и `.mml`. Если программа узнаёт, какой звук играть, только во время работы,
из скрипта или настройки, номер находится по имени:

```c
fm_synth_mixer_play(&mixer, fm_synth_sounds_find(&sounds, "tick", false), 255, 0); /* -1, no such sound: nothing */
int night = fm_synth_sounds_find(&sounds, "night", true); /* a music: CLOCK_MUSIC_NIGHT, or -1 */
if (night >= 0) fm_synth_mixer_music(&mixer, night, 500); /* -1 would stop the music */
if (!fm_synth_sounds_name(&sounds, 0, false)) {
    /* a file without names: made before 0.1.1 */
}
```

Имена лежат в файле после всего остального. В файле, сделанном до версии 0.1.1, их нет: `fm_synth_sounds_find()` возвращает -1,
а `fm_synth_sounds_name()` - `NULL`. Остальное в файле такое же, как раньше, поэтому DGX-GE читает новый файл так же, как старый.

## Громкость

```c
fm_synth_mixer_volume(&mixer, 80);                     /* of everything, 0..255 */
fm_synth_mixer_effects_volume(&mixer, 255);            /* of recorded sounds */
fm_synth_mixer_music_volume(&mixer, 160);              /* of the music */
fm_synth_output_music_level(&sound, 30, 500);          /* the music down to 30 percent in 500 ms */
fm_synth_output_music_level(&sound, 100, 500);         /* and back */
```

Первые три подходят для настроек, которые меняет хозяин прибора: они не зависят друг от друга, вторая и третья умножаются на
первую. `music_level` нужна самой программе, чтобы убавить музыку под речь или сигнал. Она действует поверх этих громкостей, не меняя
их, и остаётся в силе для следующих мелодий.

## Один микшер до конца программы

Программа открывает звук один раз. Функции, которая закрыла бы открытое через `fm_synth_output_open()`, нет, поэтому `mixer` и
`sounds` должны быть `static` или лежать в памяти, которую никто не освободит: задача читает их, пока программа работает.

Динамик у платы один, и второму микшеру играть было бы некуда. А чтобы закрыть звук, сначала пришлось бы остановить задачу, которая
берёт отсчёты у микшера; она почти всё время ждёт внутри записи в железо, и способ остановить её зависит от платы. Когда играть нечего,
задача отправляет тишину.

`fm_synth_mixer_free()` освобождает память микшера. Она нужна для микшера, который не заполняет никакая задача, как в программе
[для компьютера](#на-компьютере-через-make) ниже.

По той же причине одна на программу и блокировка, о которой ниже: второй вызов `fm_synth_output_open()` делил бы её с первым.

## Блокировка

Задача динамика заполняет буфер в то же время, когда программа запускает и останавливает звуки, то есть с одним микшером работают
разные задачи. `fm_synth_output_open()` создаёт мьютекс FreeRTOS и отдаёт его микшеру до запуска задачи. Дальше каждая функция микшера и
выхода берёт мьютекс сама, и звать их можно из любой задачи без своей блокировки. Не удерживайте `mixer.lock` вокруг таких вызовов:
мьютекс не рекурсивный, и второй захват ждал бы вечно. Из прерывания эти функции вызывать нельзя.

У микшера, который вы создали сами, блокировки нет, пока вы не заполните поле `lock`.

## Стерео и своя задача

`fm_synth_output_open()` делает микшер моно. Для стерео сделайте то же, что она, своими руками: откройте звуки, создайте микшер на два
канала, задайте блокировку, запустите задачу. Вот вся программа для ЦАП или усилителя на I2S:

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

Сама музыка моно и слышна посередине. Запись моно ставится на место, указанное в `fm_synth_mixer_play()`, запись стерео играет как
есть. Поверх такого микшера тоже можно получить выход, `fm_synth_mixer_output(&mixer)`, если остальная программа играет через него.

Чем больше `RATE`, тем больше считает синтезатор: его работа пропорциональна частоте.

## Папка звуков: fm_synth_sounds()

```cmake
idf_component_register(SRCS "clock.c")
fm_synth_sounds(sounds PREFIX CLOCK SYNTH fm)
```

Вызов пишется после `idf_component_register()` в `CMakeLists.txt` любого компонента, у которого есть исходники. Путь отсчитывается от
этого файла или задаётся полностью.

- `*.wav` в папке - звуки, `*.mml` - мелодии, `sets/*.mml` - ваши наборы инструментов. Остальные файлы, скрытые файлы и другие папки
  пропускаются.
- С `PREFIX` начинаются все имена в заголовке: заглавные латинские буквы, цифры и `_`. Двум папкам одной программы нужны разные
  префиксы.
- `SYNTH` - синтезатор для мелодий, в которых нет `#synth`; если не указать, это `fm`.

Для префикса `CLOCK` получится заголовок `clock_sounds.h`:

- `CLOCK_SOUND_TICK` и `CLOCK_MUSIC_MORNING` - номера файлов `tick.wav` и `morning.mml`. Звуки и мелодии нумеруются отдельно, по порядку
  имён файлов, поэтому от нового файла номера могут сдвинуться: пользуйтесь именами, а сами номера не сохраняйте.
- `CLOCK_SOUND_COUNT` и `CLOCK_MUSIC_COUNT` - сколько тех и других.
- `clock_sounds` и `clock_sounds_size` - сам файл во flash.

Заголовок доступен и компонентам, которые зависят от этого. Имена звука и мелодии могут совпадать.

Когда в папке что-то меняется, сборка делает файл заново. Об изменении содержимого она узнаёт по времени файла, поэтому после замены
файла более старым с тем же именем нужен `touch`.

## Какие синтезаторы: fm_synth_use()

```cmake
fm_synth_use(chip fm)
```

Здесь перечислены синтезаторы, которые попадут в прошивку: `fm`, `chip`, `nes`. Без этой строки будет только `fm`. Она пишется один раз на
всю программу, в `main/CMakeLists.txt` после `idf_component_register()`. Мелодия для синтезатора, которого в прошивке нет, не играет,
`fm_synth_output_music_now()` возвращает -1, а в журнале один раз появляется строка:

```
W (512) fm-synth: music 0: its synthesizer chip is not in this build (fm_synth_use): it plays nothing
```

Если такую мелодию попросить с затуханием, пока играет другая, эта строка появится позже, изнутри `fm_synth_mixer_fill()`, и
займёт стек задачи, которая отправляет отсчёты. Запись в журнал требует гораздо больше стека, чем синтезатор, поэтому оставьте для неё
запас: в программах для I2S здесь и в README у задачи 4096 байт. С `jef-sure/boards` размер задаёт
`CONFIG_BOARD_SOUND_TASK_STACK`, по умолчанию 3072 байта.

Из C узнать, есть ли синтезатор в прошивке, можно так: `fm_synth_built(FM_SYNTH_IS_CHIP)`.

## Звуки по кругу, стерео и 8 бит

Папка - короткий путь: любая запись в ней становится 4-битным ADPCM в моно и играет один раз. Для остального есть класс `Sounds` на
Python и небольшой скрипт с ним, например `main/sounds.py`:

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

Запускайте его из папки проекта, когда меняются звуки:

```sh
python3 -B main/sounds.py
```

Файл встраивает сама ESP-IDF, а заголовок получается такой же, как от папки:

```cmake
idf_component_register(SRCS "clock.c" INCLUDE_DIRS "." EMBED_FILES "clock_sounds.bin")
```

| аргумент `add_sound` | что делает |
|---|---|
| `wav=` или `samples=`, `rate=` | файл WAV или список 16-битных значений и их частота; для стерео - список пар |
| `loop=True` | звук идёт по кругу, пока его не остановят |
| `codec="pcm8"` | 8 бит на отсчёт; по умолчанию `"adpcm"`, 4 бита |
| `stereo=True` | сохраняет два канала в виде середины и разности. Разность хранится с половинной частотой, `side=0` оставляет полную, а с `side=None` левый и правый каналы хранятся как есть |
| `gain=0.5` | громкость относительно записи |

`add_set(name, text)` добавляет набор инструментов, его вызывают раньше мелодий, которым набор нужен. Звуки и мелодии нумеруются в том
порядке, в котором добавлены. Скрипту хватает стандартной библиотеки, то есть годится Python из ESP-IDF.

## Командная строка

То, что `fm_synth_sounds()` делает при сборке, можно сделать руками:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
python3 -B $T/fm_synth_sounds.py main/sounds -o clock_sounds.bin -H clock_sounds.h --prefix CLOCK
```

Одну мелодию можно перевести в компактный вид, который играет синтезатор, а его - в файл WAV. Вторую программу `make` собирает из кода
компонента:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
python3 -B $T/fm_synth_music.py main/sounds/morning.mml morning.dgmu --sets main/sounds/sets
make -C $T/synth BUILD=$PWD/build/synth
build/synth/fm_synth_wav morning.dgmu morning.wav 22050 30
```

Обе программы на Python понимают `--synth chip`, синтезатор для мелодий, в которых он не назван. Мелодия, идущая по кругу, обрезается
на последнем числе, это секунды.

## Мелодия без микшера

`fm_synth.h` играет одну мелодию без микшера, файла звуков и платы. Отсчёты те же, что даёт микшер на полной громкости: моно, 16 бит.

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

`fm_synth_song_render()` можно вызывать снова и снова за следующими отсчётами. `fm_synth_music_render()` делает всё это одним вызовом.
Мелодия читается на месте, поэтому её байты должны оставаться в памяти, пока существует проигрыватель.

## В браузере

Тот же код на C собирается в WebAssembly:

```
make -C managed_components/jef-sure__fm-synthesizer/tools/synth wasm BUILD=$PWD/build/synth
```

Для этого нужен `emcc` из [Emscripten](https://emscripten.org/docs/getting_started/downloads.html), в ESP-IDF его нет; как его
поставить, сказано в начале
[tools/synth/Makefile](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/tools/synth/Makefile). Получается файл
`fm_synth.wasm`, в нём все три синтезатора и никакого JavaScript. На странице `wasm` - байты этого файла, `dgmu` - байты мелодии,
которую сделал `fm_synth_music.py`:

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

Память модуля - 16 МБ и не растёт, поэтому `samples` остаётся действительным. Играйте отсчёты в `AudioContext` с той же частотой.

## На компьютере, через make

Микшер и синтезаторы написаны на обычном C, и ваш тест или утилита может собрать их без ESP-IDF. Список исходников и путь к
заголовкам даёт `host/fm_synth_host.mk`. `fm_synth_output_open()` туда не входит, ей нужна FreeRTOS.

Эта программа выводит отсчёты первых десяти секунд музыки. Файл `host/listen.c`:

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

Синтезатор пишет в журнал один вид сообщений через `esp_log.h` из ESP-IDF. На компьютере такого заголовка нет, его должна дать ваша
сборка. Файл `host/esp_log.h`:

```c
#pragma once
#include <stdio.h>
#define ESP_LOGW(tag, format, ...) fprintf(stderr, "W (%s) " format "\n", tag, ##__VA_ARGS__)
```

И `host/Makefile`:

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

В Linux с ALSA послушать можно так:

```
make -C host build/listen && host/build/listen | aplay -f S16_LE -r 22050
```

Синтезаторы здесь выбираются определениями `-DFM_SYNTH_FM=1`, `-DFM_SYNTH_CHIP=1`, `-DFM_SYNTH_NES=1`; если нет ни одного, будет
только FM.

## Память и время

Flash для ESP32, сборка ESP-IDF 6.0.1 с оптимизацией по умолчанию, размеры показала `idf.py size-files`. Код и таблицы музыки зависят от
`fm_synth_use()`:

| синтезаторы | музыка, байт |
|---|---|
| `fm` | 8337 |
| `chip` | 4147 |
| `nes` | 4645 |
| `chip nes fm` | 10078 |

К ним микшер, 2557 байт, и запуск на FreeRTOS, 235. Нота в мелодии занимает 2 или 3 байта, инструмент - 28 байт на `fm`
(56, если в мелодии есть настройка, которой нет у OPL2) и 10 на двух других.
Запись занимает 4 бита на отсчёт в ADPCM и 8 в `pcm8`.

Оперативная память, по размерам структур на 32-битном чипе:

| что | байт |
|---|---|
| микшер, `fm_synth_mixer_t` | 28 |
| каждый голос | 60 |
| музыка, если в прошивке есть `fm` | 84 и ещё 76 на каждый канал самой большой мелодии |
| музыка без `fm` | 68 и ещё 36 на каждый канал |

Память под голоса и музыку выделяется один раз, при открытии звука. Если в папке нет мелодий, на музыку не выделяется ничего.

Время на один отсчёт одного канала. Число команд - оценка по скомпилированному коду, а не измерение на чипе. Второй столбец измерен
на настольном компьютере и показывает только, как синтезаторы соотносятся между собой.

| синтезатор | команд, оценка | на компьютере, нс |
|---|---|---|
| `chip` | 40 | 2,0 |
| `nes` | 40 | 2,5 |
| `fm` | 130 или 270 с вибрато и тремоло | 6,6 или 11,5 с вибрато и тремоло |

При 22050 Гц четыре канала - это 3,5 миллиона команд в секунду у `chip` и `nes` и 11 миллионов у `fm`. Если считать команду за такт,
выходит 1,5% и 5% ядра ESP32 на 240 МГц; ожидание flash к этому добавляется. Каналы, которые молчат, не вычисляются.

## Клон репозитория в проекте

Чтобы собрать проект с клоном репозитория, а не с версией из реестра, создайте в проекте папку
`components/jef-sure__fm-synthesizer` со ссылками на каждую часть клона. Эти строки выполняются в папке проекта, а клон лежит
рядом с ней:

```sh
mkdir -p components && mkdir components/jef-sure__fm-synthesizer &&
    (cd components/jef-sure__fm-synthesizer && ln -s ../../../esp32-component-fm-synthesizer/* .)
```

Имя папки важно: по нему ESP-IDF берёт её вместо версии из реестра. Под другим именем в сборку попадут две копии компонента, и
никакого сообщения об этом не будет.
