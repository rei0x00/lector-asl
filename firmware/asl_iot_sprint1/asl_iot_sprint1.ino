/* Proyecto: Lector de dactilologia ASL
  Modulo: IoT y firmware
  Version: 0.1

  Programa inicial de prueba.
  Todavia no controla la OLED ni el audio.*/

void setup() {
    Serial.begin(115200);

    delay(1000);

    Serial.println();
    Serial.println("ASL IoT - Sprint 1");
    Serial.println("Firmware iniciado.");
    Serial.println("Esperando hardware ESP32-S3...");
}

void loop() {
    static unsigned long ultimoMensaje = 0;

    unsigned long tiempoActual = millis();

    if (tiempoActual - ultimoMensaje >= 2000) {
        ultimoMensaje = tiempoActual;

        Serial.println("Sistema en funcionamiento.");
    }
}

