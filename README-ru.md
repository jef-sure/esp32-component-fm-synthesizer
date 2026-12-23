# fm-synthesizer

[In English](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/README.md)

fm-synthesizer - звук для программ на ESP-IDF. Главное в нём - FM-синтезатор по образцу OPL2, микросхемы
звуковой карты AdLib. Он играет музыку, записанную нотами в текстовом файле. Рядом с ним два синтезатора
проще, `chip` (прямоугольник, треугольник, шум) и `nes` (звук приставки NES, она же Dendy), и
микшер, который играет записанные звуки поверх музыки.

Вот мелодия, три канала на FM:

```mml
; morning.mml: a tune, chords under it and a bass, in a loop
#synth fm
#set msx-music
A t126 o5 l8 @vibraphone v13 $ e g > c4 < b g e4   f a > c4 < a f d4   e g > c4 d c < b g   a4 b4 > c2
B o4 l8 @guitar v8 $ [c e g e]2   [< a > c f c]2   [c e g e]2   < f a > c < a > c e g e
C o2 l4 @acoustic-bass v12 $ c g c g   f > c < f > c <   c g c g   f g > c < c
```

Файл с ней лежит в папке `main/sounds`. Одна строка в `main/CMakeLists.txt` кладёт папку в прошивку и делает
заголовок с номерами всего, что в ней есть:

```cmake
fm_synth_sounds(sounds PREFIX CLOCK)
```

А это вся программа, которая играет мелодию:

```c
#include "boards.h"
#include "clock_sounds.h"
#include "fm_synth_freertos.h"

static fm_synth_mixer_t  mixer; /* it plays as long as the program runs */
static fm_synth_sounds_t sounds;

void app_main(void)
{
    board_sound_t speaker;
    if (!board_sound_init(&speaker)) return; /* a board without sound */
    const uint8_t volume = speaker.mixer_volume ? speaker.mixer_volume * 255 / 100 : 80; /* of 255 */

    const fm_synth_output_t sound = fm_synth_output_open(&mixer, &sounds, clock_sounds, clock_sounds_size, 4,
                                                         speaker.rate, volume, board_sound_start);
    fm_synth_output_music(&sound, CLOCK_MUSIC_MORNING, 0);
}
```

Динамик здесь запускает [jef-sure/boards](https://components.espressif.com/components/jef-sure/boards):
в нём описано, как устроен звук на выбранной плате. Можно обойтись и без него,
[усилитель на I2S](#усилитель-на-i2s-без-boards) - это ещё страница кода на C.

## Почему ноты

Эта мелодия занимает во flash 280 байт, а один её круг длится 7,6 секунды. Запись тех же 7,6 секунды с частотой
22050 Гц заняла бы 336 КБ при 16 битах или 84 КБ в 4-битном ADPCM, в котором этот компонент хранит записи.
Мелодия на несколько минут - это всё равно несколько килобайт. Поэтому музыку удобно держать нотами, а
записывать - короткие звуки: тиканье, удар колокола, слово.

Взамен отсчёты приходится вычислять прямо во время игры. FM-синтезу для этого нужно совсем немного памяти. В
канале два оператора, каждый - волна со своей огибающей. Один из них, модулятор, сдвигает фазу другого, и тембр
зависит от того, как относятся их частоты и насколько глубок сдвиг. Колокол, рояль или труба описываются
десятком чисел в одной строке текста. `chip` и `nes` обходятся примерно втрое меньшим числом команд, но форма
волны у них неизменна, и по ходу ноты меняется только громкость.

Синтезаторам `fm`, `chip` и `nes` хватает целочисленной арифметики, поэтому они работают и на чипах без FPU, например
на ESP32-C3. А ещё мелодия звучит везде одинаково: при одной и той же частоте дискретизации любой чип и компьютер
получают одни и те же отсчёты. Так что её можно [послушать на компьютере](#послушать-на-компьютере), прежде чем
прошивать плату.

Синтезаторы и микшер я написал для своего игрового движка [DGX-GE](https://github.com/jef-sure/esp32-component-dgx-ge).
Но музыка и сигналы нужны не только играм, а часам или прибору пришлось бы ради них брать весь движок. Поэтому
теперь это отдельный компонент, и зависит он только от ESP-IDF.

## Быстрый старт

От пустой папки до мелодии на плате. Нужен терминал с активированной ESP-IDF 6; сам компонент работает начиная
с 5.3.

```sh
idf.py create-project clock
cd clock
idf.py add-dependency "jef-sure/fm-synthesizer^0.1.0"
idf.py add-dependency "jef-sure/boards^0.2.10"
mkdir main/sounds
```

1. Сохраните мелодию из начала страницы в `main/sounds/morning.mml`.
2. Замените `main/clock.c` программой из начала страницы.
3. Замените `main/CMakeLists.txt` этими двумя строками. Порядок важен: `fm_synth_sounds()` пишется после
   `idf_component_register()`.

   ```cmake
   idf_component_register(SRCS "clock.c")
   fm_synth_sounds(sounds PREFIX CLOCK)
   ```

4. Скачайте зависимости и выберите плату. Для примера я использую Cheap Yellow Display (CYD, ESP32-2432S028R). На ней
   есть усилитель и разъём для динамика, так что нужен только сам динамик. В boards она называется `cyd_s028r`. Если у
   вас другая плата со звуком, подставьте её имя из [таблицы boards](https://github.com/jef-sure/esp32-component-boards/blob/main/README.ru.md#платы):

   ```sh
   idf.py reconfigure
   python3 managed_components/jef-sure__boards/tools/board_select.py cyd_s028r .
   ```

   Команда сама запишет в проект настройки чипа, памяти и flash этой платы.

5. Подключите динамик и плату, затем:

   ```sh
   idf.py build flash monitor
   ```

Плату можно сменить и потом: повторите `board_select.py` с другим именем, программа останется прежней. Если вашей
платы в таблице нет, опишите её в самом проекте: как это сделать, рассказано в разделе
[«Собственная плата вне компонента»](https://github.com/jef-sure/esp32-component-boards/blob/main/docs/ru/adding-a-board.md#собственная-плата-вне-компонента).
О нескольких платах в одном проекте - в разделе
[«Несколько плат»](https://github.com/jef-sure/esp32-component-boards/blob/main/docs/ru/choosing-a-board.md#несколько-плат).

## Записанные звуки

Положите в ту же папку файлы WAV: PCM, 8 или 16 бит, любая частота до 65535 Гц. При следующей сборке
`main/sounds/tick.wav` попадёт в прошивку в виде моно ADPCM, это 11 КБ на секунду при 22050 Гц, и программа сыграет
его поверх музыки по номеру:

```c
fm_synth_output_play(&sound, CLOCK_SOUND_TICK);
```

Имена файлов становятся именами в C, поэтому в них годятся латинские буквы, цифры и `_`, и первой не может быть
цифра. На файле `my beep.wav` сборка остановится и назовёт его.

Число 4 в `fm_synth_output_open()` - сколько звуков может играть сразу. Если свободного места нет, обрывается самый
старый звук. У музыки место отдельное, звуки её не прерывают.

Звук, записанный с другой частотой, играет в правильном тоне, но микшер, подгоняя частоту, просто повторяет или
пропускает отсчёты и ничего между ними не сглаживает. Чище всего звучит файл с частотой выхода, на CYD это 22050 Гц.

В примере [chimes](https://github.com/jef-sure/esp32-component-fm-synthesizer/tree/main/examples/chimes) всё это
вместе: мелодия идёт по кругу, раз в секунду тикают часы, а кнопка BOOT на CYD бьёт в колокол. Пример собирается
для CYD и для компьютера с Linux.

## Усилитель на I2S, без boards

Этой программе нужны только ESP-IDF и этот компонент. Она играет через усилитель на I2S, например MAX98357A, выводы
перечислены в `enum` в её начале. Задача берёт отсчёты у микшера и пишет их в I2S, а `fm_synth_output_open()` получает
функцию, которая эту задачу запускает.

Проект создаётся как в [быстром старте](#быстрый-старт), только без зависимости от `jef-sure/boards` и без
четвёртого шага, выбора платы. Мелодия кладётся в `main/sounds/morning.mml`, эта программа - в `main/clock.c`. Выводы здесь указаны для
ESP32, поставьте те, к которым подключён ваш усилитель. Для другого чипа перед сборкой выполните, например,
`idf.py set-target esp32s3`.

```c
#include "clock_sounds.h"
#include "driver/i2s_std.h"
#include "fm_synth_freertos.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

enum { PIN_BCLK = 26, PIN_WS = 25, PIN_DATA = 22, RATE = 22050, FRAMES = 256 };

static i2s_chan_handle_t speaker;
static fm_synth_source_t source; /* gives the next samples: fm_synth_mixer_fill() inside */
static void             *source_ctx;

static void speaker_task(void *arg)
{
    static int16_t mono[FRAMES], both[2 * FRAMES];
    for (;;) {
        source(source_ctx, mono, FRAMES);
        for (int i = 0; i < FRAMES; ++i) both[2 * i] = both[2 * i + 1] = mono[i];
        size_t written;
        i2s_channel_write(speaker, both, sizeof(both), &written, portMAX_DELAY); /* waits for room: this sets the pace */
    }
}

static bool speaker_start(fm_synth_source_t from, void *ctx, uint32_t *rate_out)
{
    const i2s_chan_config_t channel = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    const i2s_std_config_t  std     = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED, .bclk = PIN_BCLK, .ws = PIN_WS, .dout = PIN_DATA, .din = I2S_GPIO_UNUSED},
    };
    if (i2s_new_channel(&channel, &speaker, NULL) != ESP_OK) return false;
    if (i2s_channel_init_std_mode(speaker, &std) != ESP_OK || i2s_channel_enable(speaker) != ESP_OK) return false;
    source = from, source_ctx = ctx;
    if (rate_out) *rate_out = RATE;
    return xTaskCreate(speaker_task, "speaker", 4096, NULL, 5, NULL) == pdPASS;
}

void app_main(void)
{
    static fm_synth_mixer_t  mixer; /* it plays as long as the program runs */
    static fm_synth_sounds_t sounds;

    const fm_synth_output_t sound = fm_synth_output_open(&mixer, &sounds, clock_sounds, clock_sounds_size, 4,
                                                         RATE, 80, speaker_start);
    fm_synth_output_music(&sound, CLOCK_MUSIC_MORNING, 0);
}
```

В `main/CMakeLists.txt` к строкам из быстрого старта добавляется драйвер I2S, `esp_driver_i2s`:

```cmake
idf_component_register(SRCS "clock.c" PRIV_REQUIRES esp_driver_i2s)
fm_synth_sounds(sounds PREFIX CLOCK)
```

Отсчёты моно пишутся в оба канала: в режиме 16-битного моно ESP32 меняет соседние отсчёты местами, а в стерео -
нет. Программа с настоящим стерео, где задача сама вызывает `fm_synth_mixer_fill()`, есть
[в описании API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-ru.md#стерео-и-своя-задача).

## Послушать на компьютере

Мелодию можно превратить в файл WAV тем же кодом на C, который работает на чипе. Понадобятся `make`, компилятор C и
Python. В папке проекта, после первой сборки:

```sh
T=managed_components/jef-sure__fm-synthesizer/tools
make -C $T/synth BUILD=$PWD/build/synth
python3 -B $T/fm_synth_music.py main/sounds/morning.mml build/morning.dgmu
build/synth/fm_synth_wav build/morning.dgmu build/morning.wav 22050 30
```

Последние два числа - частота дискретизации и длина в секундах, на которой обрезается мелодия, идущая по кругу.

Если `make` остановится с ошибкой `ld: unrecognised emulation mode: elf_x86_64`, выполните эти команды в новом терминале, где ESP-IDF не
активирована: в активированном компоновщик чипа находится раньше компоновщика компьютера.

## Сколько это стоит

Код и таблицы во flash для ESP32, сборка ESP-IDF 6.0.1 с оптимизацией по умолчанию, размеры показала команда
`idf.py size-components`. Размер зависит от того, какие синтезаторы есть в прошивке. Если ничего не указывать, есть
только FM; другой набор задаётся в `main/CMakeLists.txt` после `idf_component_register()`, например `fm_synth_use(chip fm)`.

| синтезаторы | весь компонент, байт |
|---|---|
| `fm` | 11129 |
| `chip` | 6939 |
| `nes` | 7437 |
| `chip nes fm` | 12870 |

Из них 2,5 КБ - микшер. Прошивка примера chimes занимает 204 КБ, и почти всё это сама ESP-IDF; 10,5 КБ - два записанных
звука и мелодия, причём на мелодию длиной 24 секунды приходится 518 байт.

Оперативная память: 28 байт на микшер, 60 на каждый звук, который может играть одновременно с другими, а на музыку 84 байта и
ещё 76 на каждый канал самой большой мелодии. Для программы из начала страницы это 580 байт, и к ним мьютекс FreeRTOS, стек и
буферы задачи, которая отправляет отсчёты. Если `fm` в прошивке нет, музыка занимает 68 байт и 36 на канал.

Процессорное время - оценка по числу команд, а не измерение на чипе: около 130 команд на отсчёт одного канала `fm`,
до 270 с вибрато и тремоло, и около 40 у `chip` и `nes`. Четыре канала `fm` при 22050 Гц - это 11 миллионов команд в секунду, 5% одного ядра на 240 МГц, если
считать команду за такт. Ожидание flash к этому добавляется.

## Чего здесь нет

- Микшер в программе один. Он открывается один раз и работает до конца программы, функции, которая закрывала бы звук, нет. Динамик у платы
  один, а чтобы безопасно закрыть микшер, сначала пришлось бы остановить задачу, которая берёт у него отсчёты. Для тишины
  есть `fm_synth_output_stop(&sound, -1)` для звуков и `fm_synth_output_music(&sound, -1, 0)` для музыки.
- `fm_synth_output_open()` даёт моно. Для стерео нужно ещё несколько строк и
  [своя задача](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-ru.md#стерео-и-своя-задача),
  музыка в нём звучит посередине.
- Одновременно играет одна мелодия, в ней до восьми каналов. Сменить её можно сразу или с затуханием.
- Нет MIDI, ни файлов, ни входа. Мелодия пишется текстом и собирается вместе с прошивкой.
- Нет записи с микрофона, нет MP3 и других сжатых форматов, кроме своего ADPCM.
- FM устроен по образцу OPL2, но это не эмулятор: записи регистров микросхемы и файлы инструментов для неё он не читает.

## Если что-то не так

- **`Unknown CMake command "fm_synth_sounds"`**: строка стоит раньше `idf_component_register()` или в зависимостях
  `main/idf_component.yml` нет `jef-sure/fm-synthesizer`.
- **Файл заменён, а звук прежний**: сборка сравнивает время файлов. Если новый `tick.wav` старше последней сборки,
  например после `mv` или `cp -p`, она его не заметит. Выполните `touch main/sounds/tick.wav` и соберите снова.
  Добавленный, удалённый или переименованный файл она видит и так.
- **`fm-synth: music 0: its synthesizer chip is not in this build`** в журнале, и музыки нет: в мелодии указано
  `#synth chip`, а в прошивке только `fm`. Добавьте `fm_synth_use(chip fm)` после `idf_component_register()`.
- **Ошибка в нотах** останавливает сборку, в сообщении есть файл, строка и столбец.

## Документация

- [Музыка нотами](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/music-ru.md): язык,
  инструменты, три синтезатора, готовые наборы инструментов.
- [API](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/docs/api-ru.md): выход, микшер, блокировка, громкость,
  звуки по кругу и стерео, командная строка, мелодия без микшера, браузер, сборка на компьютере через make.
- [CHANGES.md](https://github.com/jef-sure/esp32-component-fm-synthesizer/blob/main/CHANGES.md), на английском.

Лицензия: MIT.
