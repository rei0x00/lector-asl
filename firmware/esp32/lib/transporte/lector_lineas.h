/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 1.0
 *
 * Lector de lineas sin asignaciones de memoria.
 *
 * El transporte serial recibe bytes sueltos del UART; esta clase los acumula
 * hasta el '\n' y entrega la linea completa. Es pura (no toca hardware) para
 * poder probarla en el banco de pruebas de Unity (RF07, PR-13).
 */

#ifndef LECTOR_LINEAS_H
#define LECTOR_LINEAS_H

#include <Arduino.h>

#include "configuracion.h"

/** Acumula bytes y entrega lineas terminadas en '\n'. */
class LectorLineas {
 public:
  /** Descarta lo acumulado y deja el lector listo para una linea nueva. */
  void reiniciar();

  /**
   * Alimenta un byte recibido.
   * @param byte    Caracter recibido.
   * @param salida  Buffer donde se copia la linea completa (sin '\n').
   * @param max     Tamano del buffer; debe dejar sitio al terminador.
   * @return true si se completo una linea que cabe en el buffer.
   */
  bool alimentar(char byte, char* salida, size_t max);

  /** Indica si la linea en curso excedio el buffer y se descartara. */
  bool descartada() const { return descartada_; }

 private:
  char buffer_[configuracion::MAX_LINEA];
  size_t usados_ = 0;
  bool descartada_ = false;
};

#endif // LECTOR_LINEAS_H
