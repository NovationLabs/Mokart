#pragma once

#include <Arduino.h>

#ifndef MOKART_OTA_VERSION
#define MOKART_OTA_VERSION 1
#endif

// Returns the installed version, or zero if nothing was applied.
uint32_t checkForFirmware(const String &base);
