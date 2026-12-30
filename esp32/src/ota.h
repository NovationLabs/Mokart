#pragma once

#include <Arduino.h>

#ifndef MOKART_OTA_VERSION
#define MOKART_OTA_VERSION 10
#endif

using OtaProgress = void (*)(uint32_t version, uint8_t percent);

// Returns the installed version, or zero if nothing was applied.
uint32_t checkForFirmware(const String &base, OtaProgress progress = nullptr);
