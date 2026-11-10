/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Implementacion del analizador de cabeceras WAV.
 */

#include "wav.h"

#include <cstring>

namespace {

constexpr uint32_t TAMANO_CABECERA_RIFF = 12;
constexpr uint32_t TAMANO_MINIMO_FMT = 16;
constexpr uint16_t FORMATO_PCM = 1;
constexpr uint16_t CANALES_MONO = 1;
constexpr uint16_t BITS_16 = 16;
constexpr uint32_t FRECUENCIA_16K = 16000;

/** Lee exactamente cantidad bytes o falla si el flujo termina antes. */
bool leer_exacto(LectorWav& lector, uint8_t* destino, size_t cantidad) {
  size_t leidos = 0;
  while (leidos < cantidad) {
    const size_t n = lector.leer(destino + leidos, cantidad - leidos);
    if (n == 0) {
      return false;
    }
    leidos += n;
  }
  return true;
}

/** Salta un chunk completo respetando el byte de relleno de los impares. */
bool saltar_chunk(LectorWav& lector, uint32_t cantidad) {
  return lector.saltar(cantidad + (cantidad & 1U));
}

} // namespace

uint16_t wav_u16(const uint8_t* datos) {
  return static_cast<uint16_t>(datos[0] | (static_cast<uint16_t>(datos[1]) << 8));
}

uint32_t wav_u32(const uint8_t* datos) {
  return static_cast<uint32_t>(datos[0]) | (static_cast<uint32_t>(datos[1]) << 8) |
         (static_cast<uint32_t>(datos[2]) << 16) | (static_cast<uint32_t>(datos[3]) << 24);
}

bool wav_analizar(LectorWav& lector, FormatoWav& formato) {
  formato = FormatoWav{};

  uint8_t cabecera[TAMANO_CABECERA_RIFF];
  if (!leer_exacto(lector, cabecera, sizeof(cabecera))) {
    return false;
  }
  if (memcmp(cabecera, "RIFF", 4) != 0 || memcmp(cabecera + 8, "WAVE", 4) != 0) {
    return false;
  }

  bool fmt_encontrado = false;
  for (;;) {
    uint8_t cabecera_chunk[8];
    if (!leer_exacto(lector, cabecera_chunk, sizeof(cabecera_chunk))) {
      return false;
    }

    const uint32_t tamano = wav_u32(cabecera_chunk + 4);
    if (memcmp(cabecera_chunk, "fmt ", 4) == 0) {
      if (tamano < TAMANO_MINIMO_FMT) {
        return false;
      }

      uint8_t fmt[TAMANO_MINIMO_FMT];
      if (!leer_exacto(lector, fmt, sizeof(fmt))) {
        return false;
      }

      formato.formato_audio = wav_u16(fmt);
      formato.canales = wav_u16(fmt + 2);
      formato.frecuencia = wav_u32(fmt + 4);
      formato.bits = wav_u16(fmt + 14);
      fmt_encontrado = true;

      if (tamano > TAMANO_MINIMO_FMT && !saltar_chunk(lector, tamano - TAMANO_MINIMO_FMT)) {
        return false;
      }
      continue;
    }

    if (memcmp(cabecera_chunk, "data", 4) == 0) {
      if (!fmt_encontrado) {
        return false;
      }
      if (tamano > lector.disponible()) {
        return false;
      }
      formato.longitud_datos = tamano;
      return true;
    }

    if (!saltar_chunk(lector, tamano)) {
      return false;
    }
  }
}

bool wav_formato_soportado(const FormatoWav& formato) {
  return formato.formato_audio == FORMATO_PCM && formato.canales == CANALES_MONO &&
         formato.bits == BITS_16 && formato.frecuencia == FRECUENCIA_16K &&
         formato.longitud_datos > 0;
}
