
#include <Wire.h>
#include "MAX30105.h"
#include "spo2_algorithm.h"

MAX30105 particleSensor;

// The Uno has only 2 KB of RAM, so it needs 16-bit buffers (as in SparkFun's example).
#if defined(__AVR_ATmega328P__) || defined(__AVR_ATmega168__)
uint16_t irBuffer[100];
uint16_t redBuffer[100];
#else
uint32_t irBuffer[100];
uint32_t redBuffer[100];
#endif

const int32_t SAMPLE_BUFFER_SIZE = 100;   // 4 s of samples at 25 samples/s
const int32_t NEW_SAMPLES = 25;      // recompute every ~1 s
const uint32_t FINGER_IR_THRESHOLD = 50000;  // below this IR level: no finger (tune!)

int32_t spo2;
int8_t validSPO2;
int32_t heartRate;
int8_t validHeartRate;

void readSample(int32_t i) {
  while (!particleSensor.available()) {
    particleSensor.check();
  }
  redBuffer[i] = particleSensor.getRed();
  irBuffer[i] = particleSensor.getIR();
  particleSensor.nextSample();
}

void printStatus(const char *msg) {
  Serial.print("{\"v\":1,\"type\":\"status\",\"msg\":\"");
  Serial.print(msg);
  Serial.println("\"}");
}

void printReading(bool finger) {
  Serial.print("{\"v\":1,\"type\":\"reading\",\"hr_bpm\":");
  Serial.print(heartRate);
  Serial.print(",\"hr_valid\":");
  Serial.print(validHeartRate ? 1 : 0);
  Serial.print(",\"spo2_pct\":");
  Serial.print(spo2);
  Serial.print(",\"spo2_valid\":");
  Serial.print(validSPO2 ? 1 : 0);
  Serial.print(",\"finger\":");
  Serial.print(finger ? 1 : 0);
  Serial.print(",\"uptime_ms\":");
  Serial.print(millis());
  Serial.println("}");
}

void setup() {
  Serial.begin(115200);
  if (!particleSensor.begin(Wire, I2C_SPEED_FAST)) {
    while (true) {               // keep telling the app, never send fake readings
      printStatus("sensor_not_found");
      delay(2000);
    }
  }
  // ledBrightness, sampleAverage, ledMode (2 = red + IR), sampleRate, pulseWidth, adcRange
  particleSensor.setup(60, 4, 2, 100, 411, 4096);

  for (int32_t i = 0; i < SAMPLE_BUFFER_SIZE; i++) {
    readSample(i);
  }
  maxim_heart_rate_and_oxygen_saturation(irBuffer, SAMPLE_BUFFER_SIZE, redBuffer,
                                         &spo2, &validSPO2, &heartRate, &validHeartRate);
}

void loop() {
  // Slide the window: drop the oldest 25 samples, read 25 new ones.
  for (int32_t i = NEW_SAMPLES; i < SAMPLE_BUFFER_SIZE; i++) {
    redBuffer[i - NEW_SAMPLES] = redBuffer[i];
    irBuffer[i - NEW_SAMPLES] = irBuffer[i];
  }
  for (int32_t i = SAMPLE_BUFFER_SIZE - NEW_SAMPLES; i < SAMPLE_BUFFER_SIZE; i++) {
    readSample(i);
  }
  maxim_heart_rate_and_oxygen_saturation(irBuffer, SAMPLE_BUFFER_SIZE, redBuffer,
                                         &spo2, &validSPO2, &heartRate, &validHeartRate);
  bool finger = irBuffer[SAMPLE_BUFFER_SIZE - 1] >= FINGER_IR_THRESHOLD;
  printReading(finger);
}
