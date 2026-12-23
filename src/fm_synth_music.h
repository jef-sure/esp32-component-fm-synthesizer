#pragma once

/*
 * Music by notes inside the mixer: its state, made by fm_synth_mixer_init when the sounds have music, and the sample
 * the mixer adds of it each frame of its stream. Inside the component only.
 */
#include <stdint.h>

#include "fm_synth_mixer.h"

/* The state of the music of a mixer, for as many channels as the most a music of its sounds has (NULL: they have none); false when there is no room. */
bool fm_synth_music_new(const fm_synth_sounds_t *sounds, uint32_t rate, struct fm_synth_music **music);

/* The next sample of the music (its volume in it), on from it by one; 0 when none plays. Under the mixer's lock. */
int32_t fm_synth_music_next(struct fm_synth_music *music);

/* Whether a blob of sounds holds together as music: its musics' entries and their songs' heads (fm_synth_sounds_open). */
bool fm_synth_music_check(const uint8_t *blob, size_t size, size_t at, uint16_t musics);
