#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <Wire.h>
#include <NetworkClientSecure.h>
#include <time.h>
#include "ota.h"
#include "ota_boot_gate.h"

namespace {
constexpr uint8_t BLUE_LED = 2;
constexpr unsigned long CHECK_INTERVAL_MS = 5000;
constexpr unsigned long RECONNECT_INTERVAL_MS = 10000;
constexpr unsigned long SEND_INTERVAL_MS = 2000;
constexpr unsigned long IMU_INTERVAL_MS = 1000;
// The MPU-6050 and SSD1306 share the same physical I2C bus.
constexpr uint8_t I2C_SDA = 19;
constexpr uint8_t I2C_SCL = 18;
constexpr uint32_t I2C_CLOCK_HZ = 100000;
constexpr uint8_t OLED_ADDRESS = 0x3C;
constexpr unsigned long OLED_RETRY_INTERVAL_MS = 5000;
constexpr uint8_t IMU_WHO_AM_I = 0x75;
constexpr uint8_t IMU_ACCEL_OUT = 0x3B;
constexpr unsigned long HOTSPOT_CHECK_INTERVAL_MS = 60000;
constexpr char OTA_URL[] = "https://api-dev.mokart.fr/esp32-ota";
constexpr char TELEMETRY_URL[] = "https://api-dev.mokart.fr/esp32-test/data";
constexpr char CHECK_URL[] = "https://connectivitycheck.gstatic.com/generate_204";

struct Credentials {
    char ssid[33];
    char password[65];
};

struct ImuSample {
    float ax, ay, az;
    float gx, gy, gz;
    float temperature;
};

Preferences preferences;
constexpr const char *WIFI_PROFILE_KEYS[] = {"wifi", "wifi2", "wifi3"};
constexpr size_t WIFI_PROFILE_COUNT = sizeof(WIFI_PROFILE_KEYS) / sizeof(WIFI_PROFILE_KEYS[0]);
Credentials wifiProfiles[WIFI_PROFILE_COUNT]{};
constexpr size_t HOTSPOT_SLOT = 2;
constexpr size_t WIFI_ORDER[WIFI_PROFILE_COUNT] = {HOTSPOT_SLOT, 0, 1};
size_t wifiOrderPosition = 0;
size_t wifiSlot = WIFI_ORDER[wifiOrderPosition];
bool internetConnected = false;
bool wifiConnected = false;
unsigned long lastCheck = 0;
unsigned long lastAttempt = 0;
unsigned long lastHotspotCheck = 0;
unsigned long lastSend = 0;
String accessKey;
String otaLocal;
OtaBootGate otaBootGate;
uint8_t imuAddress = 0;
ImuSample imuSample{};
bool imuAvailable = false;
unsigned long lastImuRead = 0;

// SSD1306 128x64, fixed-width text only. Sending one 128-byte page at a
// time avoids a graphics library and framebuffer, keeping the OTA image small.
bool oledAvailable = false;
unsigned long lastOledProbe = 0;
uint8_t lastOledState = 0xFF;
// Mirror only successfully transmitted SSD1306 pages (8 pages x 128 columns).
uint8_t oledFrame[8][128]{};

void sendTelemetry(bool duringOta = false);

constexpr uint8_t DIGITS[10][5] = {
    {0x3E,0x51,0x49,0x45,0x3E}, {0x00,0x42,0x7F,0x40,0x00},
    {0x42,0x61,0x51,0x49,0x46}, {0x21,0x41,0x45,0x4B,0x31},
    {0x18,0x14,0x12,0x7F,0x10}, {0x27,0x45,0x45,0x45,0x39},
    {0x3C,0x4A,0x49,0x49,0x30}, {0x01,0x71,0x09,0x05,0x03},
    {0x36,0x49,0x49,0x49,0x36}, {0x06,0x49,0x49,0x29,0x1E}
};
constexpr uint8_t LETTERS[26][5] = {
    {0x7E,0x11,0x11,0x11,0x7E}, {0x7F,0x49,0x49,0x49,0x36},
    {0x3E,0x41,0x41,0x41,0x22}, {0x7F,0x41,0x41,0x22,0x1C},
    {0x7F,0x49,0x49,0x49,0x41}, {0x7F,0x09,0x09,0x09,0x01},
    {0x3E,0x41,0x49,0x49,0x7A}, {0x7F,0x08,0x08,0x08,0x7F},
    {0x00,0x41,0x7F,0x41,0x00}, {0x20,0x40,0x41,0x3F,0x01},
    {0x7F,0x08,0x14,0x22,0x41}, {0x7F,0x40,0x40,0x40,0x40},
    {0x7F,0x02,0x0C,0x02,0x7F}, {0x7F,0x04,0x08,0x10,0x7F},
    {0x3E,0x41,0x41,0x41,0x3E}, {0x7F,0x09,0x09,0x09,0x06},
    {0x3E,0x41,0x51,0x21,0x5E}, {0x7F,0x09,0x19,0x29,0x46},
    {0x46,0x49,0x49,0x49,0x31}, {0x01,0x01,0x7F,0x01,0x01},
    {0x3F,0x40,0x40,0x40,0x3F}, {0x1F,0x20,0x40,0x20,0x1F},
    {0x3F,0x40,0x38,0x40,0x3F}, {0x63,0x14,0x08,0x14,0x63},
    {0x07,0x08,0x70,0x08,0x07}, {0x61,0x51,0x49,0x45,0x43}
};
constexpr uint8_t COLON[5] = {0,0x36,0x36,0,0};
constexpr uint8_t PERCENT[5] = {0x63,0x13,0x08,0x64,0x63};
constexpr uint8_t BLANK[5] = {0,0,0,0,0};

const uint8_t *oledGlyph(char character) {
    if (character >= 'A' && character <= 'Z') {
        return LETTERS[character - 'A'];
    }
    if (character >= '0' && character <= '9') {
        return DIGITS[character - '0'];
    }
    return character == '%' ? PERCENT : (character == ':' ? COLON : BLANK);
}

bool oledTransfer(uint8_t control, const uint8_t *data, size_t size) {
    Wire.beginTransmission(OLED_ADDRESS);
    const bool wrote = Wire.write(control) == 1 && Wire.write(data, size) == size;
    const uint8_t error = Wire.endTransmission();
    return wrote && error == 0;
}

bool probeOled() {
    Wire.beginTransmission(OLED_ADDRESS);
    return Wire.endTransmission() == 0;
}

bool initializeOled() {
    // SSD1306 page addressing, 1/64 duty, internal charge pump, normal display.
    constexpr uint8_t commands[] = {
        0xAE,0xD5,0x80,0xA8,0x3F,0xD3,0x00,0x40,0x8D,0x14,
        0x20,0x02,0xA1,0xC8,0xDA,0x12,0x81,0x7F,0xD9,0xF1,
        0xDB,0x40,0xA4,0xA6,0xAF
    };
    return oledTransfer(0x00, commands, sizeof(commands));
}

bool drawOledPage(uint8_t page, const uint8_t (&pixels)[128]) {
    const uint8_t address[] = {static_cast<uint8_t>(0xB0 | page), 0x00, 0x10};
    if (!oledTransfer(0x00, address, sizeof(address))) {
        return false;
    }
    // Stay below even a 32-byte Wire transmit buffer (control byte included).
    for (size_t offset = 0; offset < sizeof(pixels); offset += 16) {
        if (!oledTransfer(0x40, pixels + offset, 16)) {
            return false;
        }
    }
    memcpy(oledFrame[page], pixels, sizeof(pixels));
    return true;
}

bool drawOledRow(uint8_t page, const char *text) {
    uint8_t pixels[128]{};
    const size_t width = min(strlen(text), static_cast<size_t>(21)) * 6;
    for (size_t col = (sizeof(pixels) - width) / 2;
         col + 5 < sizeof(pixels) && *text != '\0'; col += 6, ++text) {
        const auto *glyph = oledGlyph(*text);
        for (size_t i = 0; i < 5; ++i) {
            pixels[col + i] = glyph[i];
        }
    }
    return drawOledPage(page, pixels);
}

void updateOled(bool force = false) {
    const unsigned long now = millis();
    if (force || now - lastOledProbe >= OLED_RETRY_INTERVAL_MS) {
        lastOledProbe = now;
        if (!probeOled()) {
            if (oledAvailable) {
                Serial.println("OLED DISCONNECTED");
            }
            oledAvailable = false;
            return;
        }
        if (!oledAvailable) {
            oledAvailable = initializeOled();
            if (!oledAvailable) {
                Serial.println("OLED INIT ERROR");
                return;
            }
            Serial.println("OLED DETECTED AT 0x3C");
            lastOledState = 0xFF;
        }
    }
    if (!oledAvailable || lastOledState == 0) {
        return;
    }
    char version[12]; // V + up to ten decimal digits + NUL.
    snprintf(version, sizeof(version), "V%u", static_cast<unsigned>(MOKART_OTA_VERSION));
    const size_t length = strlen(version);
    const size_t scale = min(static_cast<size_t>(3), 128 / (length * 6));
    const size_t left = (128 - length * 6 * scale) / 2;
    const size_t top = (64 - 7 * scale) / 2;
    for (uint8_t page = 0; page < 8; ++page) {
        uint8_t pixels[128]{};
        for (size_t character = 0; character < length; ++character) {
            const auto *glyph = oledGlyph(version[character]);
            for (size_t x = 0; x < 5 * scale; ++x) {
                for (uint8_t bit = 0; bit < 8; ++bit) {
                    const size_t y = page * 8 + bit;
                    if (y >= top && y < top + 7 * scale &&
                        (glyph[x / scale] & (1U << ((y - top) / scale)))) {
                        pixels[left + character * 6 * scale + x] |= 1U << bit;
                    }
                }
            }
        }
        if (!drawOledPage(page, pixels)) {
            oledAvailable = false;
            Serial.println("OLED WRITE ERROR");
            return;
        }
    }
    lastOledState = 0;
}

// Called only for a newer, verified manifest; percent reflects bytes accepted
// by Update.write. 100 is reserved for a successful digest and Update.end().
void showOtaProgress(uint32_t version, uint8_t percent) {
    if (!oledAvailable) {
        return;
    }
    lastOledState = 0xFF; // Restore the normal screen if installation fails.
    if (percent == 0) {
        char title[22];
        snprintf(title, sizeof(title), "UPDATE V%u", static_cast<unsigned>(version));
        for (uint8_t page = 0; page < 8; ++page) {
            if (!drawOledRow(page, page == 2 ? title : "")) {
                oledAvailable = false;
                return;
            }
        }
    }
    char status[16];
    snprintf(status, sizeof(status), "%u%%", static_cast<unsigned>(percent));
    uint8_t bar[128]{};
    for (size_t col = 8; col < 120; ++col) {
        const bool edge = col == 8 || col == 119;
        const bool filled = col - 9 < (110U * percent) / 100U;
        bar[col] = (edge || filled) ? 0xFF : 0x81;
    }
    if (!drawOledRow(4, status) || !drawOledPage(5, bar)) {
        oledAvailable = false;
        return;
    }
    // Samples are best-effort during download: never allocate a second TLS
    // connection when there is insufficient heap, and throttle to 2 seconds.
    if (percent < 100 && internetConnected && !accessKey.isEmpty() &&
        ESP.getFreeHeap() >= 100000 && millis() - lastSend >= SEND_INTERVAL_MS) {
        lastSend = millis();
        sendTelemetry(true);
    }
}

bool readImuRegisters(uint8_t address, uint8_t reg, uint8_t *buffer, size_t length) {
    Wire.beginTransmission(address);
    Wire.write(reg);
    if (Wire.endTransmission(false) != 0 || Wire.requestFrom(address, length) != length) {
        return false;
    }
    for (size_t i = 0; i < length; ++i) {
        buffer[i] = Wire.read();
    }
    return true;
}

bool writeImuRegister(uint8_t address, uint8_t reg, uint8_t value) {
    Wire.beginTransmission(address);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}

bool initializeImu() {
    for (uint8_t address : {0x68, 0x69}) {
        uint8_t identity = 0;
        if (!readImuRegisters(address, IMU_WHO_AM_I, &identity, 1) || identity != 0x68) {
            continue;
        }
        // Wake the sensor, select the PLL, low-pass filter, ±4 g and ±500 °/s ranges.
        if (writeImuRegister(address, 0x6B, 0x01) &&
            writeImuRegister(address, 0x1A, 0x03) &&
            writeImuRegister(address, 0x1B, 0x08) &&
            writeImuRegister(address, 0x1C, 0x08)) {
            imuAddress = address;
            Serial.printf("MPU6050 DETECTED AT 0x%02X\n", address);
            return true;
        }
    }
    return false;
}

int16_t readSignedWord(const uint8_t *bytes) {
    return static_cast<int16_t>((static_cast<uint16_t>(bytes[0]) << 8) | bytes[1]);
}

void updateImu() {
    if (imuAddress == 0 && !initializeImu()) {
        imuAvailable = false;
        Serial.println("MPU6050 NOT DETECTED");
        return;
    }
    uint8_t bytes[14];
    if (!readImuRegisters(imuAddress, IMU_ACCEL_OUT, bytes, sizeof(bytes))) {
        imuAddress = 0;
        imuAvailable = false;
        Serial.println("MPU6050 READ ERROR");
        return;
    }
    imuSample = {
        readSignedWord(bytes) / 8192.0f,
        readSignedWord(bytes + 2) / 8192.0f,
        readSignedWord(bytes + 4) / 8192.0f,
        readSignedWord(bytes + 8) / 65.5f,
        readSignedWord(bytes + 10) / 65.5f,
        readSignedWord(bytes + 12) / 65.5f,
        readSignedWord(bytes + 6) / 340.0f + 36.53f,
    };
    imuAvailable = true;
    Serial.printf("IMU ACC %.3f %.3f %.3f g GYRO %.2f %.2f %.2f dps TEMP %.1f C\n",
                  imuSample.ax, imuSample.ay, imuSample.az,
                  imuSample.gx, imuSample.gy, imuSample.gz, imuSample.temperature);
}

void setInternetConnected(bool connected) {
    digitalWrite(BLUE_LED, connected ? HIGH : LOW);
    if (connected != internetConnected) {
        Serial.println(connected ? "INTERNET CONNECTED" : "INTERNET DISCONNECTED");
        internetConnected = connected;
    }
}

void scanI2c() {
    Serial.println("I2C SCAN START");
    for (uint8_t address = 0x08; address <= 0x77; ++address) {
        Wire.beginTransmission(address);
        if (Wire.endTransmission() == 0) {
            Serial.printf("I2C FOUND 0x%02X\n", static_cast<unsigned>(address));
        }
    }
    Serial.println("I2C SCAN END");
}

void scanNearbyWifi() {
    const int16_t found = WiFi.scanNetworks(false, true, false);
    Serial.printf("WIFI SCAN COUNT %d\n", found);
    for (int16_t i = 0; i < found; ++i) {
        Serial.printf("WIFI SCAN SSID [%s] CHANNEL %ld RSSI %ld AUTH %d\n",
                      WiFi.SSID(i).c_str(), static_cast<long>(WiFi.channel(i)),
                      static_cast<long>(WiFi.RSSI(i)), static_cast<int>(WiFi.encryptionType(i)));
    }
    WiFi.scanDelete();
}

void connectWifi(size_t firstPosition) {
    setInternetConnected(false);
    wifiConnected = false;
    lastAttempt = millis();
    WiFi.disconnect();
    for (size_t i = 0; i < WIFI_PROFILE_COUNT; ++i) {
        const size_t position = (firstPosition + i) % WIFI_PROFILE_COUNT;
        const size_t slot = WIFI_ORDER[position];
        const Credentials &profile = wifiProfiles[slot];
        if (profile.ssid[0] != '\0') {
            wifiOrderPosition = position;
            wifiSlot = slot;
            Serial.printf("WIFI CONNECTING PROFILE %u\n", static_cast<unsigned>(slot + 1));
            WiFi.begin(profile.ssid, profile.password);
            return;
        }
    }
}

bool checkInternet() {
    NetworkClientSecure client;
    client.useBuiltinCACertBundle();
    client.setHandshakeTimeout(5);
    HTTPClient http;
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    if (!http.begin(client, CHECK_URL)) {
        return false;
    }
    int status = http.GET();
    http.end();
    return status == HTTP_CODE_NO_CONTENT;
}

void sendTelemetry(bool duringOta) {
    time_t now = time(nullptr);
    if (now < 1700000000) {
        Serial.println("WAITING FOR CLOCK SYNC");
        return;
    }
    struct tm utc;
    gmtime_r(&now, &utc);
    char timestamp[25];
    strftime(timestamp, sizeof(timestamp), "%Y-%m-%dT%H:%M:%SZ", &utc);
    char imuJson[256] = "null";
    if (imuAvailable) {
        snprintf(imuJson, sizeof(imuJson),
                 "{\"ax_g\":%.3f,\"ay_g\":%.3f,\"az_g\":%.3f,"
                 "\"gx_dps\":%.2f,\"gy_dps\":%.2f,\"gz_dps\":%.2f,\"temperature_c\":%.1f}",
                 imuSample.ax, imuSample.ay, imuSample.az,
                 imuSample.gx, imuSample.gy, imuSample.gz, imuSample.temperature);
    }
    // Report the actual Wi-Fi hostname and interface IP; no MAC, SSID or WAN IP.
    char hostnameJson[66] = "null";
    const char *hostname = WiFi.getHostname();
    if (hostname != nullptr) {
        const size_t length = strnlen(hostname, 64);
        bool valid = length > 0 && length < 64;
        for (size_t i = 0; valid && i < length; ++i) {
            const char c = hostname[i];
            valid = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                    (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.';
        }
        if (valid) snprintf(hostnameJson, sizeof(hostnameJson), "\"%s\"", hostname);
    }
    const IPAddress ip = WiFi.localIP();
    char ipJson[18] = "null";
    // Publish only private, link-local or CGNAT interface addresses on the test page.
    if (ip[0] == 10 || (ip[0] == 172 && ip[1] >= 16 && ip[1] <= 31) ||
        (ip[0] == 192 && ip[1] == 168) || (ip[0] == 169 && ip[1] == 254) ||
        (ip[0] == 100 && ip[1] >= 64 && ip[1] <= 127)) {
        snprintf(ipJson, sizeof(ipJson), "\"%u.%u.%u.%u\"",
                 static_cast<unsigned>(ip[0]), static_cast<unsigned>(ip[1]),
                 static_cast<unsigned>(ip[2]), static_cast<unsigned>(ip[3]));
    }
    static char payload[2700];
    const int used = snprintf(payload, sizeof(payload),
             "{\"device_time\":\"%s\",\"rssi_dbm\":%d,\"uptime_s\":%lu,\"firmware_version\":%u,\"imu\":%s,\"hostname\":%s,\"local_ip\":%s,\"oled_connected\":%s,\"oled_frame\":",
             timestamp, WiFi.RSSI(), millis() / 1000, static_cast<unsigned>(MOKART_OTA_VERSION),
             imuJson, hostnameJson, ipJson, oledAvailable ? "true" : "false");
    if (used < 0 || static_cast<size_t>(used) + 2052 >= sizeof(payload)) {
        return;
    }
    char *out = payload + used;
    if (oledAvailable) {
        constexpr char hex[] = "0123456789abcdef";
        *out++ = '"';
        for (const auto &page : oledFrame) {
            for (const uint8_t pixel : page) {
                *out++ = hex[pixel >> 4];
                *out++ = hex[pixel & 15];
            }
        }
        *out++ = '"';
        *out++ = '}';
        *out = '\0';
    } else {
        strcpy(out, "null}");
    }

    NetworkClientSecure client;
    client.useBuiltinCACertBundle();
    client.setHandshakeTimeout(duringOta ? 1 : 5);
    HTTPClient http;
    http.setConnectTimeout(duringOta ? 1000 : 3000);
    http.setTimeout(duringOta ? 1000 : 3000);
    if (!http.begin(client, TELEMETRY_URL)) {
        return;
    }
    http.addHeader("Content-Type", "application/json");
    http.addHeader("Authorization", "Bearer " + accessKey);
    int status = http.POST(reinterpret_cast<uint8_t *>(payload), strlen(payload));
    http.end();
    Serial.printf("TELEMETRY HTTP %d\n", status);
    if (status == HTTP_CODE_OK && internetConnected) {
        digitalWrite(BLUE_LED, LOW);
        delay(100);
        digitalWrite(BLUE_LED, HIGH);
    }
}

void configureWifi(size_t slot, const String &ssid, const String &password) {
    if (ssid.isEmpty() || ssid.length() > 32 || password.length() < 8 || password.length() > 63) {
        Serial.println("CONFIG ERROR: expected SSID and 8-63 byte password");
        return;
    }
    Credentials updated{};
    ssid.toCharArray(updated.ssid, sizeof(updated.ssid));
    password.toCharArray(updated.password, sizeof(updated.password));
    if (preferences.putBytes(WIFI_PROFILE_KEYS[slot], &updated, sizeof(updated)) != sizeof(updated)) {
        Serial.println("CONFIG ERROR: could not save credentials");
        return;
    }
    wifiProfiles[slot] = updated;
    Serial.println("CONFIG SAVED");
    if (!wifiConnected || wifiSlot == slot) {
        connectWifi(0);
    }
}

// USB serial: CONFIG, CONFIG2 or CONFIG3 followed by SSID/password.
void handleSerial() {
    static String line;
    static String ssid;
    static uint8_t field = 0;
    static size_t configSlot = 0;
    while (Serial.available()) {
        const char character = Serial.read();
        if (character == '\r') {
            continue;
        }
        if (character != '\n') {
            if (line.length() < 100) {
                line += character;
            }
            continue;
        }
        if (field == 0 && (line == "CONFIG" || line == "CONFIG2" || line == "CONFIG3")) {
            configSlot = line == "CONFIG" ? 0 : line[6] - '1';
            field = 1;
        } else if (field == 0 && line == "I2C_SCAN") {
            scanI2c();
        } else if (field == 0 && line == "SCAN") {
            WiFi.disconnect();
            scanNearbyWifi();
            connectWifi(0);
        } else if (field == 0 && line == "OTA_LOCAL") {
            field = 4;
        } else if (field == 4) {
            if (line.isEmpty() || (line.startsWith("https://") && !line.endsWith("/"))) {
                // Persist a new target for the next boot, not this session.
                if (line.isEmpty()) {
                    preferences.remove("ota_local");
                } else {
                    preferences.putString("ota_local", line);
                }
                Serial.println("OTA LOCAL SAVED FOR NEXT BOOT");
            } else {
                Serial.println("OTA LOCAL ERROR");
            }
            field = 0;
        } else if (field == 0 && line == "KEY") {
            field = 3;
        } else if (field == 3) {
            if (line.length() == 48 && preferences.putString("api_key", line) == line.length()) {
                accessKey = line;
                Serial.println("KEY SAVED");
            } else {
                Serial.println("KEY ERROR");
            }
            field = 0;
        } else if (field == 1) {
            ssid = line;
            field = 2;
        } else if (field == 2) {
            configureWifi(configSlot, ssid, line);
            ssid = "";
            field = 0;
        }
        line = "";
    }
}
}

void setup() {
    pinMode(BLUE_LED, OUTPUT);
    digitalWrite(BLUE_LED, LOW);
    Serial.begin(115200);
    Wire.begin(I2C_SDA, I2C_SCL, I2C_CLOCK_HZ);
    scanI2c();
    updateOled(true);
    preferences.begin("mokart", false);
    for (size_t slot = 0; slot < WIFI_PROFILE_COUNT; ++slot) {
        auto &profile = wifiProfiles[slot];
        if (preferences.getBytesLength(WIFI_PROFILE_KEYS[slot]) == sizeof(profile)) {
            preferences.getBytes(WIFI_PROFILE_KEYS[slot], &profile, sizeof(profile));
            profile.ssid[sizeof(profile.ssid) - 1] = '\0';
            profile.password[sizeof(profile.password) - 1] = '\0';
        }
    }
    accessKey = preferences.getString("api_key", "");
    otaLocal = preferences.getString("ota_local", "");
    if (!otaLocal.startsWith("https://")) {
        otaLocal = "";
    }
    Serial.printf("FIRMWARE %u\n", static_cast<unsigned>(MOKART_OTA_VERSION));
    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(false);
    WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
        Serial.printf("WIFI DISCONNECT REASON %u\n", info.wifi_sta_disconnected.reason);
    }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    configTime(0, 0, "time.cloudflare.com", "pool.ntp.org");
    Serial.println("MOKART ESP32 READY");
    connectWifi(0);
}

void loop() {
    handleSerial();
    unsigned long now = millis();
    if (now - lastImuRead >= IMU_INTERVAL_MS) {
        lastImuRead = now;
        updateImu();
    }
    if (WiFi.status() != WL_CONNECTED) {
        if (wifiConnected || now - lastAttempt >= RECONNECT_INTERVAL_MS) {
            if (wifiConnected) {
                Serial.println("WIFI DISCONNECTED");
            }
            // After a lost connection, try the iPhone first. On timeout, try the next saved network.
            connectWifi(wifiConnected ? 0 : wifiOrderPosition + 1);
        }
    } else if (!wifiConnected || now - lastCheck >= CHECK_INTERVAL_MS) {
        if (!wifiConnected) {
            Serial.print("WIFI CONNECTED ");
            Serial.println(WiFi.localIP());
            Serial.printf("WIFI CONNECTED PROFILE %u\n", static_cast<unsigned>(wifiSlot + 1));
            wifiConnected = true;
            lastHotspotCheck = millis();
        }
        bool reachable = checkInternet();
        setInternetConnected(reachable && WiFi.status() == WL_CONNECTED);
        lastCheck = millis();
    }
    if (internetConnected && !accessKey.isEmpty() && millis() - lastSend >= SEND_INTERVAL_MS) {
        lastSend = millis();
        sendTelemetry();
    }
    const bool otaReady = wifiConnected && WiFi.status() == WL_CONNECTED &&
                          time(nullptr) >= 1700000000 &&
                          (!otaLocal.isEmpty() || internetConnected);
    if (otaBootGate.consume(millis(), otaReady)) {
        const bool local = !otaLocal.isEmpty();
        const uint32_t installed = checkForFirmware(local ? otaLocal : OTA_URL, showOtaProgress);
        if (installed != 0) {
            if (local) {
                preferences.remove("ota_local");
            }
            Serial.printf("OTA INSTALLED %u\n", static_cast<unsigned>(installed));
            // The firmware is still the old version until reboot, but the
            // last successfully drawn OLED frame now shows completion.
            if (internetConnected && !accessKey.isEmpty()) sendTelemetry();
            delay(600); // Keep 100% briefly visible before restarting.
            ESP.restart();
        }
    }
    if (wifiConnected && wifiSlot != HOTSPOT_SLOT && otaLocal.isEmpty() &&
        wifiProfiles[HOTSPOT_SLOT].ssid[0] != '\0' &&
        millis() - lastHotspotCheck >= HOTSPOT_CHECK_INTERVAL_MS) {
        const int16_t found = WiFi.scanNetworks(false, true, false, 120, 0, wifiProfiles[HOTSPOT_SLOT].ssid);
        WiFi.scanDelete();
        lastHotspotCheck = millis();
        if (found > 0) {
            Serial.println("WIFI HOTSPOT FOUND");
            connectWifi(0);
        }
    }
    updateOled();
    delay(20);
}
