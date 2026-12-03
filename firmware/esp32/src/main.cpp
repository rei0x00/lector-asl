/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Punto de entrada y composition root. La logica vive en lib/app/; aqui solo
 * se crean los adaptadores concretos y se delega el arranque y el bucle.
 */

#include <Arduino.h>

#include "app.h"
#include "audio_i2s.h"
#include "pantalla_oled.h"

namespace {

PantallaOled pantalla;
AudioI2s audio;

} // namespace

void setup() {
  app_iniciar(pantalla, audio);
}

void loop() {
  app_actualizar();
}
