#pragma once
// Momo delegated OTA ECDSA P-256 public key (not a secret).
// Intentionally provisioned and trusted by default on Mokart ESP32 builds;
// see esp32/OTA-MOMO.md for rotation and revocation via owner-signed OTA.
constexpr char OTA_MOMO_PUBLIC_KEY[] = R"PEM(-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEiU104hUQ7aX1OmitWFkqKKmtZdfC
asRsM1D/LumW5XlSfAeoPWv6MyuNQYHmB1uJzvGVHjfnfC4PsJPYjq6DWA==
-----END PUBLIC KEY-----
)PEM";
