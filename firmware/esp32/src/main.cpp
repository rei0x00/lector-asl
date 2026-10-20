/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Punto de entrada. Toda la logica vive en lib/app/; este archivo solo
 * delega el arranque y el bucle principal.
 */

#include "app.h"

void setup() {
  app_iniciar();
}

void loop() {
  app_actualizar();
}
