/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Puerto de salida visual. La aplicacion solo conoce esta interfaz; el
 * adaptador concreto (OLED SSD1306) vive en lib/pantalla/.
 */

#ifndef PUERTO_PANTALLA_H
#define PUERTO_PANTALLA_H

#include "autodiagnostico.h"

class PuertoPantalla {
public:
  virtual ~PuertoPantalla() = default;

  /** Inicializa el dispositivo de salida. */
  virtual bool iniciar() = 0;

  /** Indica si la pantalla quedo operativa. */
  virtual bool disponible() const = 0;

  /** Muestra una letra del MVP (RF08, PR-07). */
  virtual void mostrar_letra(char letra) = 0;

  /**
   * Comprueba que la pantalla este conectada y dibuja un patron de prueba.
   * @return true si el dispositivo respondio.
   */
  virtual bool autoprueba() = 0;

  /** Muestra el resumen del autodiagnostico mientras no haya ninguna letra. */
  virtual void mostrar_autodiagnostico(const ResultadoAutodiagnostico& resultado) = 0;
};

#endif // PUERTO_PANTALLA_H
