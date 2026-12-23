#pragma once

/*
 * A program's sound on FreeRTOS, whatever its board: the mixer under a lock, filled by a task of the board while the
 * program plays (on the computer, the linux target, a task too). The board itself is the hardware: jef-sure/boards
 * (boards.h), or the program's own.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "fm_synth_mixer.h"
#include "fm_synth_output.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Where a board's task takes its next samples: count of them (16 bits, mono) into samples; ctx as the task was given it. */
typedef void (*fm_synth_source_t)(void *ctx, int16_t *samples, size_t count);

/*
 * What starts the board's task over a source, as jef-sure/boards' board_sound_start is: false when the board has no
 * sound or it could not start; its rate into rate_out, when that is not NULL (the component gives NULL: it was told the
 * rate).
 */
typedef bool (*fm_synth_start_t)(fm_synth_source_t source, void *ctx, uint32_t *rate_out);

/*
 * The sound, as a program starts it: a mixer of the blob SOUNDS (blob, size: in the program's flash) opened into
 * sounds, of voices voices, at the board's rate, given a lock of FreeRTOS (the mixer's lock: the program calls the
 * mixer, and its output, as it likes) and started as the source of the board's task (start), at volume (of the mixer,
 * 1..255, with the sound on: the board's speaker, a room; jef-sure/boards gives the level in percent of full scale,
 * mixer_volume, 0 when it knows none); its output, what the program plays through (fm_synth_output_play). It goes on
 * until the firmware stops: the mixer lives as long. None, play NULL, so that nothing sounds and nothing is kept, on a
 * board without sound (a rate of 0, or start false), with no blob or one that is not SOUNDS, or no room for the voices.
 * One a program: the lock is one. On jef-sure/boards:
 *     board_sound_t speaker;
 *     if (board_sound_init(&speaker))
 *         sound = fm_synth_output_open(&mixer, &sounds, blob, size, voices, speaker.rate,
 *                                      speaker.mixer_volume ? speaker.mixer_volume * 255 / 100 : 32, board_sound_start);
 */
fm_synth_output_t fm_synth_output_open(fm_synth_mixer_t *mixer, fm_synth_sounds_t *sounds, const void *blob, size_t size, int voices,
                                       uint32_t rate, uint8_t volume, fm_synth_start_t start);

#ifdef __cplusplus
}
#endif
