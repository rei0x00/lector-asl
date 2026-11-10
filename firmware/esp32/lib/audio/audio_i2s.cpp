/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Implementacion del adaptador I2S + LittleFS.
 */

#include "audio_i2s.h"

#include <LittleFS.h>
#include <math.h>

#include <cstdio>

#include "configuracion.h"
#include "wav.h"

namespace {

/** Lee un WAV desde un File sin acoplar el parser al sistema de archivos. */
class LectorArchivo final : public LectorWav {
public:
  explicit LectorArchivo(File& archivo) : archivo_(archivo) {}

  size_t leer(uint8_t* destino, size_t cantidad) override {
    return archivo_.read(destino, cantidad);
  }

  bool saltar(uint32_t cantidad) override {
    const uint32_t posicion = static_cast<uint32_t>(archivo_.position());
    if (cantidad > 0xFFFFFFFFUL - posicion) {
      return false;
    }
    return archivo_.seek(posicion + cantidad);
  }

  size_t disponible() const override {
    const uint32_t posicion = static_cast<uint32_t>(archivo_.position());
    const uint32_t total = static_cast<uint32_t>(archivo_.size());
    return total > posicion ? total - posicion : 0;
  }

private:
  File& archivo_;
};

} // namespace

AudioI2s::AudioI2s() : i2s_() {}

bool AudioI2s::iniciar() {
  fs_disponible_ = LittleFS.begin(false);
  if (fs_disponible_) {
    Serial.println("[FS] LittleFS montado");
  } else {
    Serial.println("[FS] LittleFS no monto; se usaran tonos de respaldo");
  }

  i2s_.setPins(configuracion::PIN_I2S_BCLK, configuracion::PIN_I2S_LRC, configuracion::PIN_I2S_DIN);
  audio_disponible_ = i2s_.begin(I2S_MODE_STD, configuracion::AUDIO_FRECUENCIA,
                                 I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO, I2S_STD_SLOT_BOTH);

  if (audio_disponible_) {
    Serial.println("[AUDIO] I2S iniciado");
  } else {
    Serial.println("[AUDIO] I2S no inicio");
  }
  return audio_disponible_;
}

bool AudioI2s::disponible() const {
  return audio_disponible_;
}

bool AudioI2s::reproducir_letra(char letra) {
  if (!audio_disponible_) {
    return false;
  }

  if (reproducir_wav(letra)) {
    return true;
  }

  const float frecuencia = 400.0f + static_cast<float>(letra - 'A') * 50.0f;
  Serial.printf("[AUDIO] Tono de respaldo para %c\n", letra);
  if (!reproducir_tono(frecuencia, configuracion::AUDIO_DURACION_TONO_MS)) {
    return false;
  }
  return reproducir_silencio(configuracion::AUDIO_SILENCIO_TONO_MS);
}

bool AudioI2s::reproducir_wav(char letra) {
  if (!fs_disponible_) {
    return false;
  }

  char ruta[8];
  snprintf(ruta, sizeof(ruta), "/%c.wav", letra);

  File archivo = LittleFS.open(ruta, "r");
  if (!archivo) {
    Serial.printf("[AUDIO] No existe %s\n", ruta);
    return false;
  }

  FormatoWav formato;
  LectorArchivo lector(archivo);
  if (!wav_analizar(lector, formato)) {
    Serial.printf("[WAV] Cabecera invalida en %s\n", ruta);
    archivo.close();
    return false;
  }

  if (!wav_formato_soportado(formato)) {
    Serial.printf("[WAV] Formato no soportado en %s: %u canales, %u bits, %lu Hz\n", ruta,
                  static_cast<unsigned>(formato.canales), static_cast<unsigned>(formato.bits),
                  static_cast<unsigned long>(formato.frecuencia));
    archivo.close();
    return false;
  }

  uint32_t restante = formato.longitud_datos;
  int16_t mono[configuracion::AUDIO_MUESTRAS_POR_BLOQUE];
  int16_t estereo[configuracion::AUDIO_MUESTRAS_POR_BLOQUE * 2];

  while (restante > 0) {
    const size_t pedir = restante < sizeof(mono) ? restante : sizeof(mono);
    const size_t leidos = archivo.read(reinterpret_cast<uint8_t*>(mono), pedir);
    if (leidos == 0) {
      break;
    }
    restante -= leidos;

    const size_t muestras = leidos / sizeof(int16_t);
    for (size_t i = 0; i < muestras; ++i) {
      int32_t valor = static_cast<int32_t>(mono[i] * configuracion::AUDIO_VOLUMEN);
      if (valor > 32767) {
        valor = 32767;
      }
      if (valor < -32768) {
        valor = -32768;
      }
      estereo[i * 2] = static_cast<int16_t>(valor);
      estereo[i * 2 + 1] = static_cast<int16_t>(valor);
    }

    if (!escribir(estereo, muestras * 2)) {
      archivo.close();
      return false;
    }
  }

  if (restante > 0) {
    Serial.printf("[WAV] Archivo truncado: faltaron %lu bytes\n",
                  static_cast<unsigned long>(restante));
  }

  archivo.close();
  return reproducir_silencio(configuracion::AUDIO_SILENCIO_FINAL_MS);
}

bool AudioI2s::reproducir_tono(float frecuencia, int duracion_ms) {
  const size_t total = (configuracion::AUDIO_FRECUENCIA * duracion_ms) / 1000;
  const size_t bloque = configuracion::AUDIO_MUESTRAS_POR_BLOQUE;
  const float paso = 2.0f * PI * frecuencia / static_cast<float>(configuracion::AUDIO_FRECUENCIA);
  const size_t rampa = configuracion::AUDIO_RAMPA_MUESTRAS;

  int16_t buffer[bloque * 2];
  float fase = 0.0f;
  size_t hechas = 0;

  while (hechas < total) {
    const size_t n = bloque < (total - hechas) ? bloque : (total - hechas);
    for (size_t i = 0; i < n; ++i) {
      const size_t pos = hechas + i;
      float envolvente = 1.0f;
      if (pos < rampa) {
        envolvente = static_cast<float>(pos) / static_cast<float>(rampa);
      }
      if ((total - pos) < rampa) {
        envolvente = static_cast<float>(total - pos) / static_cast<float>(rampa);
      }

      const int16_t muestra = static_cast<int16_t>(
          sinf(fase) * static_cast<float>(configuracion::AUDIO_AMPLITUD_TONO) * envolvente);
      buffer[i * 2] = muestra;
      buffer[i * 2 + 1] = muestra;

      fase += paso;
      if (fase > 2.0f * PI) {
        fase -= 2.0f * PI;
      }
    }

    if (!escribir(buffer, n * 2)) {
      return false;
    }
    hechas += n;
  }
  return true;
}

bool AudioI2s::reproducir_silencio(int duracion_ms) {
  const size_t total = (configuracion::AUDIO_FRECUENCIA * duracion_ms) / 1000;
  const size_t bloque = configuracion::AUDIO_MUESTRAS_POR_BLOQUE;
  int16_t buffer[bloque * 2] = {0};

  size_t hechas = 0;
  while (hechas < total) {
    const size_t n = bloque < (total - hechas) ? bloque : (total - hechas);
    if (!escribir(buffer, n * 2)) {
      return false;
    }
    hechas += n;
  }
  return true;
}

bool AudioI2s::escribir(const int16_t* datos, size_t cantidad_muestras) {
  const uint8_t* bytes = reinterpret_cast<const uint8_t*>(datos);
  const size_t total_bytes = cantidad_muestras * sizeof(int16_t);
  size_t escritos = 0;

  while (escritos < total_bytes) {
    const size_t n = i2s_.write(bytes + escritos, total_bytes - escritos);
    if (n == 0) {
      Serial.println("[AUDIO] Error de escritura I2S");
      return false;
    }
    escritos += n;
  }
  return true;
}
