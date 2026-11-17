// USB command interface for a physical LED/photoresistor test bench.
// D9 -> 220 ohm -> LED anode; LED cathode -> GND. Divider output -> A0.
const byte LED_PIN = 9;
char lineBuffer[40];
byte used = 0;
bool overflowed = false;
unsigned long lastValidCommand = 0;

void command(char *line) {
  if (strcmp(line, "PING") == 0) {
    Serial.println("OK PONG");
  } else if (strcmp(line, "READ") == 0) {
    Serial.print("DATA ");
    Serial.println(analogRead(A0));
  } else if (strncmp(line, "LED ", 4) == 0) {
    unsigned int value = 0;
    char *p = line + 4;
    if (*p == '\0') { Serial.println("ERR RANGE"); return; }
    while (*p) {
      if (*p < '0' || *p > '9') { Serial.println("ERR RANGE"); return; }
      value = value * 10 + (*p++ - '0');
      if (value > 255) { Serial.println("ERR RANGE"); return; }
    }
    analogWrite(LED_PIN, value);
    Serial.print("OK LED ");
    Serial.println(value);
  } else {
    Serial.println("ERR COMMAND");
    return;
  }
  lastValidCommand = millis();
}

void setup() {
  pinMode(LED_PIN, OUTPUT);
  analogWrite(LED_PIN, 0);
  Serial.begin(115200);
  lastValidCommand = millis();
}

void loop() {
  // Switch off if the host stops communicating for five seconds.
  if (millis() - lastValidCommand > 5000UL) analogWrite(LED_PIN, 0);
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      if (overflowed) Serial.println("ERR LENGTH");
      else { lineBuffer[used] = '\0'; command(lineBuffer); }
      used = 0;
      overflowed = false;
    } else if (!overflowed) {
      if (used < sizeof(lineBuffer) - 1) lineBuffer[used++] = c;
      else overflowed = true;
    }
  }
}
