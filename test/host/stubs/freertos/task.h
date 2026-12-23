#pragma once
/* The start of a task of FreeRTOS, for the documents' programs, which are only compiled. */
#include "freertos/FreeRTOS.h"

#define pdPASS pdTRUE

BaseType_t xTaskCreate(void (*task)(void *arg), const char *name, uint32_t stack, void *arg, unsigned priority, void *handle);
