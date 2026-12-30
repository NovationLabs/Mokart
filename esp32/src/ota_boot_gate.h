#pragma once

#include <stdint.h>

// Consume at most one OTA attempt per boot, within the startup window.
// Never reopen after a Wi-Fi reconnect, serial command or failed request.
class OtaBootGate {
public:
    static constexpr uint32_t STARTUP_WINDOW_MS = 60000;

    bool consume(uint32_t uptimeMs, bool ready) {
        if (closed_) return false;
        if (uptimeMs >= STARTUP_WINDOW_MS) {
            closed_ = true;
            return false;
        }
        if (!ready) return false;
        closed_ = true;
        return true;
    }

private:
    bool closed_ = false;
};
