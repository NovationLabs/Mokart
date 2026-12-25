#include "ota.h"
#include "ota_key.h"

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

bool beginRequest(HTTPClient &http, NetworkClientSecure &tls, WiFiClient &lan, const String &url) {
    http.useHTTP10(true);
    http.setConnectTimeout(3000);
    http.setTimeout(5000);
    if (url.startsWith("https://")) {
        tls.useBuiltinCACertBundle();
        tls.setHandshakeTimeout(5);
        return http.begin(tls, url);
    }
    return url.startsWith("http://") && http.begin(lan, url);
}

bool readManifest(const String &base, Manifest &manifest) {
    NetworkClientSecure tls;
    WiFiClient lan;
    HTTPClient http;
    if (!beginRequest(http, tls, lan, base + "/manifest") || http.GET() != HTTP_CODE_OK) {
        return false;
    }
    const int length = http.getSize();
    if (length <= 0 || length > MAX_MANIFEST_SIZE) {
        return false;
    }
    char body[MAX_MANIFEST_SIZE + 1]{};
    if (http.getStream().readBytes(body, length) != static_cast<size_t>(length)) {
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
                             reinterpret_cast<const unsigned char *>(encoded), strlen(encoded)) != 0) {
        return false;
    }

    SHA256Builder hash;
    unsigned char digest[32];
    hash.begin();
    hash.add(reinterpret_cast<const uint8_t *>(body), strlen(body));
    hash.calculate();
    hash.getBytes(digest);

    mbedtls_pk_context key;
    mbedtls_pk_init(&key);
    const bool valid = mbedtls_pk_parse_public_key(
                           &key, reinterpret_cast<const unsigned char *>(OTA_PUBLIC_KEY), sizeof(OTA_PUBLIC_KEY)) == 0 &&
                       mbedtls_pk_verify(&key, MBEDTLS_MD_SHA256, digest, sizeof(digest), signature, signatureSize) == 0;
    mbedtls_pk_free(&key);
    if (!valid) {
        Serial.println("OTA MANIFEST SIGNATURE INVALID");
        return false;
    }

    int consumed = 0;
    return sscanf(body, "mokart-esp32-v1 %lu %lu %64[0-9a-f]%n",
                  &manifest.version, &manifest.size, manifest.digest, &consumed) == 3 &&
           strlen(manifest.digest) == 64 && body[consumed] == '\0' &&
           manifest.version > MOKART_OTA_VERSION;
}

bool installFirmware(const String &base, const Manifest &manifest) {
    const auto *slot = esp_ota_get_next_update_partition(nullptr);
    if (slot == nullptr || manifest.size == 0 || manifest.size > slot->size) {
        Serial.println("OTA IMAGE DOES NOT FIT");
        return false;
    }

    NetworkClientSecure tls;
    WiFiClient lan;
    HTTPClient http;
    if (!beginRequest(http, tls, lan, base + "/" + String(manifest.version) + ".bin") ||
        http.GET() != HTTP_CODE_OK || http.getSize() != static_cast<int>(manifest.size) ||
        !Update.begin(manifest.size, U_FLASH)) {
        return false;
    }
    SHA256Builder hash;
    hash.begin();
    uint8_t buffer[1024];
    unsigned long remaining = manifest.size;
    while (remaining > 0) {
        const size_t chunk = min(remaining, static_cast<unsigned long>(sizeof(buffer)));
        if (http.getStream().readBytes(buffer, chunk) != chunk || Update.write(buffer, chunk) != chunk) {
            Update.abort();
            return false;
        }
        hash.add(buffer, chunk);
        remaining -= chunk;
    }
    hash.calculate();
    if (hash.toString() != manifest.digest) {
        Serial.println("OTA IMAGE DIGEST INVALID");
        Update.abort();
        return false;
    }
    return Update.end();
}
}

uint32_t checkForFirmware(const String &base) {
    Manifest manifest{};
    if (!readManifest(base, manifest)) {
        return 0;
    }
    Serial.printf("OTA DOWNLOADING %lu\n", manifest.version);
    if (!installFirmware(base, manifest)) {
        Serial.println("OTA INSTALL FAILED");
        return 0;
    }
    return manifest.version;
}
