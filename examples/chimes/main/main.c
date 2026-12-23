/*
 * A clock heard and not seen: a melody by notes goes round, a quiet tick comes every second, and the first button of the
 * board (BOOT on the CYD; the key B in the window on the computer) strikes a bell over the music.
 *
 * The sounds are the folder sounds/, put into the firmware by a line of CMakeLists.txt; chimes_sounds.h has their numbers.
 */
#include "boards.h"
#include "chimes_sounds.h"
#include "esp_log.h"
#include "fm_synth_freertos.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "chimes";

/* What the clock plays through: the mixer over the board's speaker; no play in it when the board has no sound. */
static fm_synth_output_t sound_open(void)
{
    static fm_synth_mixer_t  mixer; /* it plays as long as the program runs */
    static fm_synth_sounds_t sounds;

    board_sound_t speaker;
    if (!board_sound_init(&speaker)) return (fm_synth_output_t){0};
    const uint8_t volume = speaker.mixer_volume ? speaker.mixer_volume * 255 / 100 : 80; /* of 255 */
    return fm_synth_output_open(&mixer, &sounds, chimes_sounds, chimes_sounds_size, 4, speaker.rate, volume, board_sound_start);
}

void app_main(void)
{
#if CONFIG_IDF_TARGET_LINUX
    board_display_t window; /* on the computer the button is a key, and keys go to a window */
    board_display_init(&window);
#endif

    const fm_synth_output_t sound = sound_open();
    if (!sound.play) {
        ESP_LOGW(TAG, "%s: no sound on this board, nothing to hear", board_info()->title);
        return;
    }
    fm_synth_output_music(&sound, CHIMES_MUSIC_HOURS, 0);
    ESP_LOGI(TAG, "the melody starts");

    bool       held = false;
    TickType_t next = xTaskGetTickCount(); /* when the clock ticks */
    for (;;) {
        if ((int32_t)(xTaskGetTickCount() - next) >= 0) {
            fm_synth_output_play(&sound, CHIMES_SOUND_TICK);
            next += pdMS_TO_TICKS(1000);
        }

        bool pressed = false; /* and stays so on a board without a button */
        board_button(&pressed);
        if (pressed && !held) {
            fm_synth_output_play(&sound, CHIMES_SOUND_BELL);
            ESP_LOGI(TAG, "the button: the bell");
        }
        held = pressed;
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
