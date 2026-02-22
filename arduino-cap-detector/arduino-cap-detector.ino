const int GROUND_PIN = 15;
const int READ_PIN = 3;

void setup() {
  Serial.begin(115200);

  // pinMode(GROUND_PIN, OUTPUT);
  // digitalWrite(GROUND_PIN, LOW);

  pinMode(READ_PIN, INPUT);
}

void loop() {
  int pinValue = analogRead(READ_PIN);

  Serial.print("Pin 12 state: ");
  Serial.println(pinValue);

  delay(100);
}