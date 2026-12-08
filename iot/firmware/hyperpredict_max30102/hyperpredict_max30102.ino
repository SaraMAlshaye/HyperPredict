#include <Wire.h>
#include "MAX30105.h"
#include "spo2_algorithm.h"

MAX30105 sensor;

uint16_t irBuffer[100];
uint16_t redBuffer[100];

int32_t spo2;
int8_t spo2Valid;
int32_t heartRate;
int8_t hrValid;

const long threshold = 20000;
bool finished = false;

void status(const __FlashStringHelper* msg) {
  Serial.print(F("{\"v\":1,\"type\":\"status\",\"msg\":\""));
  Serial.print(msg);
  Serial.println(F("\"}"));
}

void setup() {
  Serial.begin(115200);

  if (!sensor.begin(Wire, I2C_SPEED_STANDARD)) {
    status(F("sensor_not_found"));
    while (1);
  }

  sensor.setup(60, 4, 2, 100, 411, 4096);
  status(F("place_finger"));
}

void loop() {
  if (finished) {
    if (sensor.getIR() < threshold) {
      delay(500);
      if (sensor.getIR() < threshold) {
        finished = false;
        status(F("place_finger"));
      }
    }
    return;
  }

  if (sensor.getIR() < threshold) {
    delay(100);
    return;
  }

  status(F("measuring"));
  delay(1000);
  sensor.clearFIFO();

  for (byte attempt = 0; attempt < 5; attempt++) {
    for (byte i = 0; i < 100; i++) {
      unsigned long start = millis();

      while (!sensor.available()) {
        sensor.check();
        if (millis() - start > 2000) {
          status(F("sensor_timeout"));
          finished = true;
          return;
        }
      }

      uint32_t ir = sensor.getFIFOIR();
      uint32_t red = sensor.getFIFORed();

      irBuffer[i] = ir >> 2;
      redBuffer[i] = red >> 2;

      sensor.nextSample();
    }

    maxim_heart_rate_and_oxygen_saturation(
      irBuffer, 100, redBuffer,
      &spo2, &spo2Valid,
      &heartRate, &hrValid
    );

    if (hrValid && spo2Valid &&
        heartRate >= 30 && heartRate <= 220 &&
        spo2 >= 70 && spo2 <= 100 &&
        sensor.getIR() >= threshold) {

      Serial.print(F("{\"v\":1,\"type\":\"reading\",\"hr_bpm\":"));
      Serial.print(heartRate);
      Serial.print(F(",\"hr_valid\":1,\"spo2_pct\":"));
      Serial.print(spo2);
      Serial.print(F(",\"spo2_valid\":1,\"finger\":1,\"uptime_ms\":"));
      Serial.print(millis());
      Serial.println(F("}"));

      finished = true;
      return;
    }
  }

  status(F("retry_measurement"));
  finished = true;
}
