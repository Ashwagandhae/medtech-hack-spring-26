const int MOTOR_PIN = 47;   // Your GPIO pin
const int PWM_FREQ = 5000;  // 5kHz
const int PWM_RES = 8;      // 8-bit (0-255)

// Adjust these to change the "feel"
const float SPEED = 2.0;       // Higher = faster pulsing
const int MAX_STRENGTH = 255;  // Peak intensity

void setup() {
  Serial.begin(115200);

  // Setup PWM for the motor pin
  ledcAttach(MOTOR_PIN, PWM_FREQ, PWM_RES);
}

void loop() { ledcWrite(MOTOR_PIN, 255); }