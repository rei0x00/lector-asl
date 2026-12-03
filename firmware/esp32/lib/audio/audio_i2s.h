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

/**
 * Coloca una muestra en el canal configurado (IZQUIERDO, DERECHO o ESTEREO)
 * y silencia el canal restante.
 * @param marco Marco estereo de dos muestras (izquierda, derecha).
 * @param valor Muestra a reproducir.
 */
void audio_escribir_canal(int16_t* marco, int16_t valor);

/**
 * Escribe la misma muestra en los dos canales del marco estereo. Lo usa la
 * autoprueba de arranque para que el pitido se oiga sin depender de como este
 * configurado SD_MODE en el MAX98357A.
 * @param marco Marco estereo de dos muestras (izquierda, derecha).
 * @param valor Muestra a reproducir.
 */
void audio_escribir_ambos_canales(int16_t* marco, int16_t valor);

class AudioI2s : public PuertoAudio {
public:
  AudioI2s();

  bool iniciar() override;
  bool disponible() const override;
  bool reproducir_letra(char letra) override;
  bool autoprueba() override;
  uint8_t audios_validos() const override;
  uint8_t audios_esperados() const override;

private:
  bool reproducir_wav(char letra);
  bool reproducir_tono(float frecuencia, int duracion_ms);
  bool reproducir_tono_prueba(float frecuencia, int duracion_ms);
  bool reproducir_tono_generico(float frecuencia, int duracion_ms, int16_t amplitud,
                                bool ambos_canales);
  bool reproducir_silencio(int duracion_ms);
  bool escribir(const int16_t* datos, size_t cantidad_muestras);
  uint8_t contar_audios_validos() const;

  I2SClass i2s_;
  bool audio_disponible_ = false;
  bool fs_disponible_ = false;
  uint8_t audios_validos_ = 0;
};

#endif // AUDIO_I2S_H
