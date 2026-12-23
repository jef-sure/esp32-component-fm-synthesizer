#include "fm_synth_freertos.h"

#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

/* the mixer's lock: the board's task fills while the program plays and stops */
static SemaphoreHandle_t sound_lock;

static void sound_guard(bool take)
{
    if (take) xSemaphoreTake(sound_lock, portMAX_DELAY);
    else xSemaphoreGive(sound_lock);
}

/* the board's task takes the mixer's next samples: mono, a sample a frame */
static void sound_source(void *mixer, int16_t *samples, size_t count)
{
    fm_synth_mixer_fill(mixer, samples, (int)count);
}

fm_synth_output_t fm_synth_output_open(fm_synth_mixer_t *mixer, fm_synth_sounds_t *sounds, const void *blob, size_t size, int voices,
                                       uint32_t rate, uint8_t volume, fm_synth_start_t start)
{
    const fm_synth_output_t none = {0};
    if (!fm_synth_sounds_open(sounds, blob, size) || !fm_synth_mixer_init(mixer, sounds, voices, rate, 1)) return none; /* a rate of 0: none */
    if (!sound_lock) sound_lock = xSemaphoreCreateMutex();
    if (sound_lock) mixer->lock = sound_guard; /* before the task: from its first fill on */
    if (!sound_lock || !start || !start(sound_source, mixer, NULL)) {
        fm_synth_mixer_free(mixer);
        mixer->lock = NULL; /* no task fills it */
        return none;
    }
    fm_synth_mixer_volume(mixer, volume);
    return fm_synth_mixer_output(mixer);
}
