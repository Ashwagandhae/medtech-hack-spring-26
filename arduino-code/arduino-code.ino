#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

BLEServer* pServer = NULL;
BLECharacteristic* pCharacteristic = NULL;
bool deviceConnected = false;

// Standard UUIDs generated for this project
#define SERVICE_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define CHARACTERISTIC_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"

// ── Vibration motor (PWM) ──────────────────────────────────────────────────
#define MOTOR_PIN  45
#define PWM_FREQ   5000   // 5 kHz
#define PWM_RES    8      // 8-bit → 0–255

// ── Cap detection (capacitive sensor on READ_PIN) ──────────────────────────
#define READ_PIN      3
#define CAP_SAMPLES   10     // rolling window: 10 × 100 ms = 1 s
#define CAP_THRESHOLD 1000

static int  capReadings[CAP_SAMPLES];
static int  capIdx      = 0;
static int  capFilled   = 0;
static bool capAttached = true;   // assumed attached at boot

void updateCapDetection() {
  capReadings[capIdx] = analogRead(READ_PIN);
  capIdx = (capIdx + 1) % CAP_SAMPLES;
  if (capFilled < CAP_SAMPLES) capFilled++;
  if (capFilled < CAP_SAMPLES) return;   // wait until window is full

  long sum = 0;
  for (int i = 0; i < CAP_SAMPLES; i++) sum += capReadings[i];
  int avg = (int)(sum / CAP_SAMPLES);

  bool nowAttached = (avg > CAP_THRESHOLD);
  if (nowAttached == capAttached) return;   // no state change – skip

  capAttached = nowAttached;
  Serial.printf("[CAP] avg=%d → %s\n", avg, capAttached ? "attached" : "removed");

  if (deviceConnected) {
    String msg = capAttached ? "{\"type\":\"cap_attached\"}" : "{\"type\":\"cap_removed\"}";
    pCharacteristic->setValue(msg.c_str());
    pCharacteristic->notify();
  }
}

// ── Lid sensor stub ────────────────────────────────────────────────────────

void onLidOpened() {
  // TODO: replace with actual lid sensor logic
  Serial.println("[STUB] Lid opened - implement sensor here");
}

// ── Vibration motor (non-blocking) ─────────────────────────────────────────

static unsigned long vibEndTime = 0;
static bool          vibActive  = false;

void onVibrate(int duration_ms, int intensity) {
  int pwm = map(constrain(intensity, 0, 100), 0, 100, 0, 255);

  if (pwm == 0 || duration_ms <= 0) {
    // Stop immediately
    ledcWrite(MOTOR_PIN, 0);
    vibActive = false;
    Serial.println("[VIBRATE] stopped");
    return;
  }

  Serial.printf("[VIBRATE] %d ms @ %d%% (pwm=%d)\n", duration_ms, intensity, pwm);
  ledcWrite(MOTOR_PIN, pwm);
  vibEndTime = millis() + duration_ms;
  vibActive  = true;
}

// ── Simple JSON int extractor (avoids pulling in a JSON library) ───────────

int extractInt(String json, String key) {
  String search = "\"" + key + "\":";
  int idx = json.indexOf(search);
  if (idx < 0) return 0;
  return json.substring(idx + search.length()).toInt();
}

// ── BLE callbacks ──────────────────────────────────────────────────────────

class MyServerCallbacks: public BLEServerCallbacks {
    void onConnect(BLEServer* pServer) {
      deviceConnected = true;
      Serial.println("Mac Connected!");
    }
    void onDisconnect(BLEServer* pServer) {
      deviceConnected = false;
      Serial.println("Mac Disconnected. Restarting advertising...");
      BLEDevice::startAdvertising();
    }
};

class MyCallbacks: public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *pCharacteristic) {
      String value = pCharacteristic->getValue();
      if (value.length() == 0) return;

      Serial.print("Received from Mac: ");
      Serial.println(value.c_str());

      // Dispatch on message type
      if (value.indexOf("\"vibrate\"") >= 0) {
        int dur       = extractInt(value, "duration_ms");
        int intensity = extractInt(value, "intensity");
        onVibrate(dur, intensity);
      }
    }
};

// ── Setup ──────────────────────────────────────────────────────────────────

void setup() {
  Serial.begin(115200);

  // Initialise vibration motor PWM
  ledcAttach(MOTOR_PIN, PWM_FREQ, PWM_RES);
  ledcWrite(MOTOR_PIN, 0);  // ensure motor is off at boot

  BLEDevice::init("ESP32_BLE_Node");

  pServer = BLEDevice::createServer();
  pServer->setCallbacks(new MyServerCallbacks());

  BLEService *pService = pServer->createService(SERVICE_UUID);

  pCharacteristic = pService->createCharacteristic(
                      CHARACTERISTIC_UUID,
                      BLECharacteristic::PROPERTY_READ   |
                      BLECharacteristic::PROPERTY_WRITE  |
                      BLECharacteristic::PROPERTY_NOTIFY
                    );

  pCharacteristic->addDescriptor(new BLE2902());
  pCharacteristic->setCallbacks(new MyCallbacks());

  pService->start();

  BLEAdvertising *pAdvertising = BLEDevice::getAdvertising();
  pAdvertising->addServiceUUID(SERVICE_UUID);
  pAdvertising->setScanResponse(true);
  BLEDevice::startAdvertising();

  Serial.println("ESP32 is advertising. Waiting for Mac to connect...");
}

// ── Loop ───────────────────────────────────────────────────────────────────

void loop() {
  // Turn off motor when its scheduled duration has elapsed
  if (vibActive && millis() >= vibEndTime) {
    ledcWrite(MOTOR_PIN, 0);
    vibActive = false;
  }

  updateCapDetection();
  delay(100);
}
