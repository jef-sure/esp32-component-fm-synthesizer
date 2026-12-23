#pragma once
/* The sound of jef-sure/boards, as much of it as the documents call. */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct board_sound {
    uint32_t    rate;
    int         mixer_volume;
    const char *name;
    int         index;
} board_sound_t;
typedef void (*board_sound_source_t)(void *ctx, int16_t *samples, size_t count);

bool board_sound_init(board_sound_t *out);
bool board_sound_start(board_sound_source_t source, void *ctx, uint32_t *rate_out);
