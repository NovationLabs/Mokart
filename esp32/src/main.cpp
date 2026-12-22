#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <NetworkClientSecure.h>
#include <time.h>

namespace {
constexpr uint8_t BLUE_LED = 2;
constexpr unsigned long CHECK_INTERVAL_MS = 5000;
constexpr unsigned long RECONNECT_INTERVAL_MS = 15000;
constexpr unsigned long SEND_INTERVAL_MS = 5000;
constexpr char TELEMETRY_URL[] = "https://api-dev.mokart.fr/esp32-test/data";
constexpr char CHECK_URL[] = "http://connectivitycheck.gstatic.com/generate_204";

struct Credentials {
    char ssid[33];
    char password[65];
};

Preferences preferences;
Credentials credentials{};
bool internetConnected = false;
bool wifiConnected = false;
unsigned long lastCheck = 0;
unsigned long lastAttempt = 0;
unsigned long lastSend = 0;
String accessKey;

void setInternetConnected(bool connected) {
    digitalWrite(BLUE_LED, connected ? HIGH : LOW);
    if (connected != internetConnected) {
        Serial.println(connected ? "INTERNET CONNECTED" : "INTERNET DISCONNECTED");
        internetConnected = connected;
    }
}

void connectWifi() {
    setInternetConnected(false);
    wifiConnected = false;
    lastAttempt = millis();
    WiFi.disconnect();
    if (credentials.ssid[0] != '\0') {
        Serial.println("WIFI CONNECTING");
        WiFi.begin(credentials.ssid, credentials.password);
    }
}

bool checkInternet() {
    HTTPClient http;
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    if (!http.begin(CHECK_URL)) {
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
    char payload[160];
    snprintf(payload, sizeof(payload),
             "{\"device_time\":\"%s\",\"rssi_dbm\":%d,\"uptime_s\":%lu}",
             timestamp, WiFi.RSSI(), millis() / 1000);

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

void configureWifi(const String &ssid, const String &password) {
    if (ssid.isEmpty() || ssid.length() > 32 || password.length() < 8 || password.length() > 63) {
        Serial.println("CONFIG ERROR: expected SSID and 8-63 byte password");
        return;
    }
    Credentials updated{};
    ssid.toCharArray(updated.ssid, sizeof(updated.ssid));
    password.toCharArray(updated.password, sizeof(updated.password));
    if (preferences.putBytes("wifi", &updated, sizeof(updated)) != sizeof(updated)) {
        Serial.println("CONFIG ERROR: could not save credentials");
        return;
    }
    credentials = updated;
    Serial.println("CONFIG SAVED");
    connectWifi();
}

// USB serial: CONFIG followed by SSID/password, or KEY followed by the access key.
void handleSerial() {
    static String line;
    static String ssid;
    static uint8_t field = 0;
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
        if (field == 0 && line == "CONFIG") {
            field = 1;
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
            configureWifi(ssid, line);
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
    preferences.begin("mokart", false);
    preferences.getBytes("wifi", &credentials, sizeof(credentials));
    accessKey = preferences.getString("api_key", "");
    WiFi.persistent(false);
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    configTime(0, 0, "time.cloudflare.com", "pool.ntp.org");
    Serial.println("MOKART ESP32 READY");
    if (credentials.ssid[0] != '\0') {
        connectWifi();
    } else {
        Serial.println("WIFI NOT CONFIGURED");
    }
}

void loop() {
    handleSerial();
    unsigned long now = millis();
    if (WiFi.status() != WL_CONNECTED) {
        if (wifiConnected) {
            Serial.println("WIFI DISCONNECTED");
            wifiConnected = false;
        }
        setInternetConnected(false);
        if (credentials.ssid[0] != '\0' && now - lastAttempt >= RECONNECT_INTERVAL_MS) {
            connectWifi();
        }
    } else if (!wifiConnected || now - lastCheck >= CHECK_INTERVAL_MS) {
        if (!wifiConnected) {
            Serial.print("WIFI CONNECTED ");
            Serial.println(WiFi.localIP());
            wifiConnected = true;
        }
        bool reachable = checkInternet();
        setInternetConnected(reachable && WiFi.status() == WL_CONNECTED);
        lastCheck = millis();
    }
    if (internetConnected && !accessKey.isEmpty() && millis() - lastSend >= SEND_INTERVAL_MS) {
        lastSend = millis();
        sendTelemetry();
    }
    delay(20);
}
