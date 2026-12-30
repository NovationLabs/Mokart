#include "ota.h"
#include "ota_key.h"
#include "ota_momo_key.h"

#include <HTTPClient.h>
#include <NetworkClientSecure.h>
#include <SHA2Builder.h>
#include <Update.h>
#include <WiFi.h>
#include <esp_ota_ops.h>
#include <mbedtls/base64.h>
#include <mbedtls/pk.h>

namespace {
constexpr int MAX_MANIFEST_SIZE = 256;

struct Manifest {
    unsigned long version;
    unsigned long size;
    char digest[65];
};

bool beginRequest(HTTPClient &http, NetworkClientSecure &tls, const String &url) {
    http.useHTTP10(true);
    http.setConnectTimeout(3000);
    http.setTimeout(5000);
    if (url.startsWith("https://")) {
        tls.useBuiltinCACertBundle();
        tls.setHandshakeTimeout(5);
        return http.begin(tls, url);
    }
    return false;
}

bool readExact(NetworkClient &stream, uint8_t *buffer, size_t length) {
    size_t received = 0;
    unsigned long lastProgress = millis();
    while (received < length) {
        const int available = stream.available();
        if (available > 0) {
            const size_t count = min(length - received, static_cast<size_t>(available));
            const int got = stream.read(buffer + received, count);
            if (got > 0) {
                received += got;
                lastProgress = millis();
                continue;
            }
        }
        if (!stream.connected() || millis() - lastProgress >= 5000) {
            return false;
        }
        delay(2);
    }
    return true;
}

bool verifySignature(const char *publicKey, size_t publicKeySize,
                     const unsigned char *digest, const unsigned char *signature,
                     size_t signatureSize) {
    if (publicKey[0] == '\0') {
        return false; // A fresh checkout has no delegated trust yet.
    }
    mbedtls_pk_context key;
    mbedtls_pk_init(&key);
    const bool valid = mbedtls_pk_parse_public_key(
                           &key, reinterpret_cast<const unsigned char *>(publicKey), publicKeySize) == 0 &&
                       mbedtls_pk_verify(&key, MBEDTLS_MD_SHA256, digest, 32, signature, signatureSize) == 0;
    mbedtls_pk_free(&key);
    return valid;
}

bool readManifest(const String &base, Manifest &manifest) {
    NetworkClientSecure tls;
    HTTPClient http;
    if (!beginRequest(http, tls, base + "/manifest") || http.GET() != HTTP_CODE_OK) {
        return false;
    }
    const int length = http.getSize();
    if (length <= 0 || length > MAX_MANIFEST_SIZE) {
        return false;
    }
    char body[MAX_MANIFEST_SIZE + 1]{};
    auto *stream = http.getStreamPtr();
    if (stream == nullptr || !readExact(*stream, reinterpret_cast<uint8_t *>(body), length)) {
        return false;
    }

    if (memchr(body, '\0', length) != nullptr) {
        return false;
    }
    char *separator = strchr(body, '\n');
    if (separator == nullptr) {
        return false;
    }
    *separator = '\0';
    char *encoded = separator + 1;
    char *end = strchr(encoded, '\n');
    if (end != nullptr) {
        *end = '\0';
    }
    unsigned char signature[80];
    size_t signatureSize = 0;
    if (mbedtls_base64_decode(signature, sizeof(signature), &signatureSize,
                             reinterpret_cast<const unsigned char *>(encoded), (end ? end : body + length) - encoded) != 0) {
        return false;
    }

    SHA256Builder hash;
    unsigned char digest[32];
    hash.begin();
    hash.add(reinterpret_cast<const uint8_t *>(body), separator - body);
    hash.calculate();
    hash.getBytes(digest);

    // Preserve the original owner trust anchor. The optional delegate is accepted
    // only after an owner-signed migration has installed its actual public key.
    const bool valid = verifySignature(OTA_PUBLIC_KEY, sizeof(OTA_PUBLIC_KEY), digest, signature, signatureSize) ||
                      verifySignature(OTA_MOMO_PUBLIC_KEY, sizeof(OTA_MOMO_PUBLIC_KEY), digest, signature, signatureSize);
    if (!valid) {
        Serial.println("OTA MANIFEST SIGNATURE INVALID");
        return false;
    }

    int consumed = 0;
    return sscanf(body, "mokart-esp32-v1 %lu %lu %64[0-9a-f]%n",
                  &manifest.version, &manifest.size, manifest.digest, &consumed) == 3 &&
           strnlen(manifest.digest, sizeof(manifest.digest)) == 64 && body[consumed] == '\0' &&
           manifest.version > MOKART_OTA_VERSION;
}

bool installFirmware(const String &base, const Manifest &manifest, OtaProgress progress) {
    const auto *slot = esp_ota_get_next_update_partition(nullptr);
    if (slot == nullptr || manifest.size == 0 || manifest.size > slot->size) {
        Serial.println("OTA IMAGE DOES NOT FIT");
        return false;
    }

    NetworkClientSecure tls;
    HTTPClient http;
    if (!beginRequest(http, tls, base + "/" + String(manifest.version) + ".bin")) {
        Serial.println("OTA IMAGE REQUEST FAILED");
        return false;
    }
    const int status = http.GET();
    if (status != HTTP_CODE_OK || http.getSize() != static_cast<int>(manifest.size)) {
        Serial.printf("OTA IMAGE HTTP %d SIZE %d EXPECTED %lu\n", status, http.getSize(), manifest.size);
        return false;
    }
    auto *stream = http.getStreamPtr();
    if (stream == nullptr || !Update.begin(manifest.size, U_FLASH)) {
        Serial.printf("OTA FLASH BEGIN ERROR %u\n", Update.getError());
        return false;
    }
    SHA256Builder hash;
    hash.begin();
    uint8_t buffer[1024];
    unsigned long remaining = manifest.size;
    uint8_t lastPercent = 0;
    if (progress) progress(manifest.version, 0);
    while (remaining > 0) {
        const size_t chunk = min(remaining, static_cast<unsigned long>(sizeof(buffer)));
        if (!readExact(*stream, buffer, chunk)) {
            Serial.printf("OTA IMAGE READ FAILED AT %lu\n", manifest.size - remaining);
            Update.abort();
            return false;
        }
        if (Update.write(buffer, chunk) != chunk) {
            Serial.printf("OTA FLASH WRITE ERROR %u\n", Update.getError());
            Update.abort();
            return false;
        }
        hash.add(buffer, chunk);
        remaining -= chunk;
        const uint8_t percent = min(99UL, (manifest.size - remaining) * 100UL / manifest.size);
        if (progress && (percent >= lastPercent + 5 || (percent == 99 && lastPercent != 99))) {
            progress(manifest.version, percent);
            lastPercent = percent;
        }
    }
    hash.calculate();
    if (hash.toString() != manifest.digest) {
        Serial.println("OTA IMAGE DIGEST INVALID");
        Update.abort();
        return false;
    }
    if (!Update.end()) {
        Serial.printf("OTA FLASH END ERROR %u\n", Update.getError());
        return false;
    }
    if (progress) progress(manifest.version, 100);
    return true;
}
}

uint32_t checkForFirmware(const String &base, OtaProgress progress) {
    Manifest manifest{};
    if (!readManifest(base, manifest)) {
        return 0;
    }
    Serial.printf("OTA DOWNLOADING %lu\n", manifest.version);
    if (!installFirmware(base, manifest, progress)) {
        Serial.println("OTA INSTALL FAILED");
        return 0;
    }
    return manifest.version;
}
