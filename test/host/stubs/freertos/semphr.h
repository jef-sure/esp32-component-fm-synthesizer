#pragma once
/* A mutex of FreeRTOS as a mutex of the computer: the lock of the sound, as a board's task and the program take it. */
#include <pthread.h>
#include <stdlib.h>

#include "freertos/FreeRTOS.h"

typedef pthread_mutex_t *SemaphoreHandle_t;

static inline SemaphoreHandle_t xSemaphoreCreateMutex(void)
{
    SemaphoreHandle_t s = calloc(1, sizeof *s);
    if (s && pthread_mutex_init(s, NULL) != 0) free(s), s = NULL;
    return s;
}

static inline BaseType_t xSemaphoreGive(SemaphoreHandle_t s)
{
    return pthread_mutex_unlock(s) == 0 ? pdTRUE : pdFALSE;
}

static inline BaseType_t xSemaphoreTake(SemaphoreHandle_t s, uint32_t ticks)
{
    (void)ticks;
    return pthread_mutex_lock(s) == 0 ? pdTRUE : pdFALSE;
}
