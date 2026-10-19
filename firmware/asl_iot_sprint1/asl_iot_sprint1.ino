/* Proyecto: Lector de dactilologia ASL
  Modulo: IoT y firmware
  Version: 0.1
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SDA_PIN 8
#define SCL_PIN 9
#define OLED_ADDR 0x3C
#define ANCHO 128
#define ALTO 64

Adafruit_SSD1306 oled(ANCHO, ALTO, &Wire, -1);
QueueHandle_t colaAudio;
bool oledOk = false;

void mostrarLetra(char letra) {
  if (!oledOk) return;
  oled.clearDisplay();
  oled.setTextSize(6);
  oled.setTextColor(SSD1306_WHITE);
  oled.setCursor(48, 8);
  oled.print(letra);
  oled.display();
}

void tareaAudio(void *param) {
  char letra;
  for (;;) {
    if (xQueueReceive(colaAudio, &letra, portMAX_DELAY) == pdTRUE) {
      Serial.printf("[AUDIO] Reproduciendo: %c\n", letra);
      vTaskDelay(pdMS_TO_TICKS(500)); // luego se cambia por I2S real
    }
  }
}

void procesarComando(String cmd) {
  cmd.trim();
  if (cmd.startsWith("L:") && cmd.length() >= 3) {
    char letra = toupper(cmd.charAt(2));
    if (letra >= 'A' && letra <= 'Z') {
      mostrarLetra(letra);
      xQueueSend(colaAudio, &letra, 0);
      Serial.printf("[OK] Letra %c\n", letra);
      return;
    }
  }
  Serial.println("[ERROR] Comando invalido. Usa L:A ... L:Z");
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("ASL IoT - Sprint 1");

  Wire.begin(SDA_PIN, SCL_PIN);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  Serial.println(oledOk ? "[OK] OLED" : "[ERROR] OLED no detectada");
  if (oledOk) { oled.clearDisplay(); oled.display(); }

  colaAudio = xQueueCreate(10, sizeof(char));
  xTaskCreate(tareaAudio, "audio", 4096, NULL, 1, NULL);
}

void loop() {
  if (Serial.available()) {
    procesarComando(Serial.readStringUntil('\n'));
  }
}
