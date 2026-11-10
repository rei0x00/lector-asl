/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Adaptador de audio I2S para el MAX98357A (RF08, PR-07).
 * Reproduce WAV mono de 16 kHz y 16 bits desde LittleFS. Si el archivo no
 * existe o no cumple el formato, genera un tono de respaldo.
 */

#ifndef AUDIO_I2S_H
#define AUDIO_I2S_H

#include <Arduino.h>
#include <ESP_I2S.h>

#include "puerto_audio.h"

class AudioI2s : public PuertoAudio {
public:
  AudioI2s();

  bool iniciar() override;
  bool disponible() const override;
  bool reproducir_letra(char letra) override;

private:
  bool reproducir_wav(char letra);
  bool reproducir_tono(float frecuencia, int duracion_ms);
  bool reproducir_silencio(int duracion_ms);
  bool escribir(const int16_t* datos, size_t cantidad_muestras);

  I2SClass i2s_;
  bool audio_disponible_ = false;
  bool fs_disponible_ = false;
};

#endif // AUDIO_I2S_H
