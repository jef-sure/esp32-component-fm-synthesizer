#pragma once
#include <stdio.h>

/* ESP-IDF's log, as much of it as the component says: a warning, to stderr. */
#define ESP_LOGW(tag, fmt, ...) fprintf(stderr, "W (%s) " fmt "\n", tag, ##__VA_ARGS__)
