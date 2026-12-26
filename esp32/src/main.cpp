#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <Wire.h>
#include <NetworkClientSecure.h>
#include <time.h>
#include "ota.h"

namespace {
constexpr uint8_t BLUE_LED = 2;
constexpr unsigned long CHECK_INTERVAL_MS = 5000;
constexpr unsigned long RECONNECT_INTERVAL_MS = 10000;
constexpr unsigned long SEND_INTERVAL_MS = 2000;
constexpr unsigned long IMU_INTERVAL_MS = 1000;
constexpr uint8_t IMU_SDA = 23;
constexpr uint8_t IMU_SCL = 22;
constexpr uint8_t IMU_WHO_AM_I = 0x75;
constexpr uint8_t IMU_ACCEL_OUT = 0x3B;
constexpr unsigned long OTA_INTERVAL_MS = 60000;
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
unsigned long lastOtaCheck = 0;
bool otaChecked = false;
uint8_t imuAddress = 0;
ImuSample imuSample{};
bool imuAvailable = false;
unsigned long lastImuRead = 0;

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

void sendTelemetry() {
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
    char payload[400];
    snprintf(payload, sizeof(payload),
             "{\"device_time\":\"%s\",\"rssi_dbm\":%d,\"uptime_s\":%lu,\"firmware_version\":%u,\"imu\":%s}",
             timestamp, WiFi.RSSI(), millis() / 1000, static_cast<unsigned>(MOKART_OTA_VERSION), imuJson);

    NetworkClientSecure client;
    client.useBuiltinCACertBundle();
    client.setHandshakeTimeout(5);
    HTTPClient http;
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    if (!http.begin(client, TELEMETRY_URL)) {
        return;
    }
    http.addHeader("Content-Type", "application/json");
    http.addHeader("Authorization", "Bearer " + accessKey);
    int status = http.POST(payload);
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
                otaLocal = line;
                preferences.putString("ota_local", otaLocal);
                otaChecked = false;
                Serial.println("OTA LOCAL SAVED");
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
    Wire.begin(IMU_SDA, IMU_SCL, 100000);
    scanI2c();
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
    if (wifiConnected && (!otaChecked || millis() - lastOtaCheck >= OTA_INTERVAL_MS) &&
        (!otaLocal.isEmpty() || (internetConnected && time(nullptr) >= 1700000000))) {
        const bool local = !otaLocal.isEmpty();
        const uint32_t installed = checkForFirmware(local ? otaLocal : OTA_URL);
        otaChecked = true;
        lastOtaCheck = millis();
        if (installed != 0) {
            if (local) {
                preferences.remove("ota_local");
            }
            Serial.printf("OTA INSTALLED %u\n", static_cast<unsigned>(installed));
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
    delay(20);
}
