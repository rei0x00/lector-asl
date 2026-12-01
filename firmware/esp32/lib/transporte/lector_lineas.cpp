/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 1.0
 *
 * Implementacion del lector de lineas (RF07, PR-13).
 */

#include "lector_lineas.h"

#include <cstring>

void LectorLineas::reiniciar() {
  usados_ = 0;
  descartada_ = false;
}

bool LectorLineas::alimentar(char byte, char* salida, size_t max) {
  if (byte == '\r') {
    return false;
  }

  if (byte != '\n') {
    if (usados_ + 1 < sizeof(buffer_)) {
      buffer_[usados_++] = byte;
    } else {
      // La linea no cabe: se descarta entera al llegar el salto de linea.
      descartada_ = true;
    }
    return false;
  }

  const bool valida = !descartada_ && usados_ > 0 && salida != nullptr && usados_ < max;
  if (valida) {
    memcpy(salida, buffer_, usados_);
    salida[usados_] = '\0';
  }
  reiniciar();
  return valida;
}
