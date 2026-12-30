#include "../src/ota_boot_gate.h"
#include <cassert>

int main() {
    OtaBootGate startup;
    assert(!startup.consume(0, false));
    assert(startup.consume(1000, true));
    assert(!startup.consume(2000, true));
    assert(!startup.consume(60000, false));
    assert(!startup.consume(120000, true));

    OtaBootGate noNetwork;
    assert(!noNetwork.consume(59999, false));
    assert(!noNetwork.consume(60000, true));
    assert(!noNetwork.consume(61000, true));
    assert(!noNetwork.consume(0, true)); // millis rollover cannot reopen gate.

    OtaBootGate delayedNetwork;
    assert(delayedNetwork.consume(59999, true));
    assert(!delayedNetwork.consume(60000, true));

    OtaBootGate reboot;
    assert(reboot.consume(0, true));
    assert(!reboot.consume(1, true));
}
