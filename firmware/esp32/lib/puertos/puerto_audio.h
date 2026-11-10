/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Puerto de salida de audio. La aplicacion encola letras y el adaptador
 * concreto decide como sintetizarlas o reproducirlas (RF08, PR-07).
 */

#ifndef PUERTO_AUDIO_H
#define PUERTO_AUDIO_H

class PuertoAudio {
public:
  virtual ~PuertoAudio() = default;

  /** Inicializa el dispositivo de salida. */
  virtual bool iniciar() = 0;

  /** Indica si el audio quedo operativo. */
  virtual bool disponible() const = 0;

  /** Reproduce la letra indicada. Devuelve false si no pudo hacerlo. */
  virtual bool reproducir_letra(char letra) = 0;
};

#endif // PUERTO_AUDIO_H
