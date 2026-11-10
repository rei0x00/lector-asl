/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Validacion de cabeceras WAV (dominio). No depende de LittleFS ni de I2S,
 * de modo que puede probarse con un lector en memoria.
 */

#ifndef WAV_H
#define WAV_H

#include <stddef.h>
#include <stdint.h>

/** Lector secuencial minimo que necesita el analizador WAV. */
class LectorWav {
public:
  virtual ~LectorWav() = default;

  /** Lee hasta cantidad bytes. Devuelve los bytes realmente leidos. */
  virtual size_t leer(uint8_t* destino, size_t cantidad) = 0;

  /** Avanza cantidad bytes desde la posicion actual. */
  virtual bool saltar(uint32_t cantidad) = 0;

  /** Bytes restantes desde la posicion actual. */
  virtual size_t disponible() const = 0;
};

/** Datos relevantes de la cabecera WAV. */
struct FormatoWav {
  uint16_t formato_audio = 0;
  uint16_t canales = 0;
  uint32_t frecuencia = 0;
  uint16_t bits = 0;
  uint32_t longitud_datos = 0;
};

/**
 * Analiza RIFF/WAVE y deja el lector al inicio del bloque data.
 * @return true si la estructura es valida y se encontro data.
 */
bool wav_analizar(LectorWav& lector, FormatoWav& formato);

/** Indica si el formato cumple PCM mono, 16 bits y 16 kHz. */
bool wav_formato_soportado(const FormatoWav& formato);

/** Lectura little-endian, expuesta para las pruebas del parser. */
uint16_t wav_u16(const uint8_t* datos);

/** Lectura little-endian, expuesta para las pruebas del parser. */
uint32_t wav_u32(const uint8_t* datos);

#endif // WAV_H
