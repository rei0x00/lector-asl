/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Pruebas del analizador de cabeceras WAV (RF08, PR-07).
 * Ejecutar con: pio test -e esp32-s3-devkitc-1
 */

#include <unity.h>

#include <Arduino.h>

#include <cstring>

#include "wav.h"

namespace {

class LectorMemoria final : public LectorWav {
public:
  LectorMemoria(const uint8_t* datos, size_t longitud) : datos_(datos), longitud_(longitud) {}

  size_t leer(uint8_t* destino, size_t cantidad) override {
    const size_t restante = longitud_ - posicion_;
    const size_t n = cantidad < restante ? cantidad : restante;
    if (n > 0) {
      memcpy(destino, datos_ + posicion_, n);
      posicion_ += n;
    }
    return n;
  }

  bool saltar(uint32_t cantidad) override {
    if (cantidad > longitud_ - posicion_) {
      return false;
    }
    posicion_ += cantidad;
    return true;
  }

  size_t disponible() const override {
    return longitud_ - posicion_;
  }

private:
  const uint8_t* datos_;
  size_t longitud_;
  size_t posicion_ = 0;
};

void escribir_u16(uint8_t* destino, uint16_t valor) {
  destino[0] = static_cast<uint8_t>(valor & 0xFF);
  destino[1] = static_cast<uint8_t>((valor >> 8) & 0xFF);
}

void escribir_u32(uint8_t* destino, uint32_t valor) {
  destino[0] = static_cast<uint8_t>(valor & 0xFF);
  destino[1] = static_cast<uint8_t>((valor >> 8) & 0xFF);
  destino[2] = static_cast<uint8_t>((valor >> 16) & 0xFF);
  destino[3] = static_cast<uint8_t>((valor >> 24) & 0xFF);
}

uint8_t* escribir_chunk(uint8_t* destino, const char* id, const uint8_t* datos, uint32_t tamano) {
  memcpy(destino, id, 4);
  destino += 4;
  escribir_u32(destino, tamano);
  destino += 4;
  if (tamano > 0) {
    memcpy(destino, datos, tamano);
    destino += tamano;
  }
  if ((tamano & 1U) != 0) {
    *destino++ = 0;
  }
  return destino;
}

size_t construir_wav(uint8_t* buffer, uint16_t canales, uint32_t frecuencia, uint16_t bits,
                     uint32_t bytes_audio, bool con_lista, uint32_t tamano_fmt) {
  uint8_t fmt[32] = {};
  escribir_u16(fmt, 1); // PCM
  escribir_u16(fmt + 2, canales);
  escribir_u32(fmt + 4, frecuencia);
  const uint32_t block_align = canales * (bits / 8);
  escribir_u32(fmt + 8, frecuencia * block_align);
  escribir_u16(fmt + 12, static_cast<uint16_t>(block_align));
  escribir_u16(fmt + 14, bits);

  uint8_t audio[8] = {0, 1, 2, 3, 4, 5, 6, 7};
  uint8_t lista[4] = {'I', 'N', 'F', 'O'};

  uint8_t* p = buffer + 12;
  if (con_lista) {
    p = escribir_chunk(p, "LIST", lista, sizeof(lista));
  }
  p = escribir_chunk(p, "fmt ", fmt, tamano_fmt);
  p = escribir_chunk(p, "data", audio, bytes_audio);

  memcpy(buffer, "RIFF", 4);
  escribir_u32(buffer + 4, static_cast<uint32_t>(p - buffer) - 8);
  memcpy(buffer + 8, "WAVE", 4);
  return static_cast<size_t>(p - buffer);
}

} // namespace

void test_wav_valido_mono_16k_16bits() {
  uint8_t buffer[128];
  const size_t longitud = construir_wav(buffer, 1, 16000, 16, 4, false, 16);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_EQUAL_UINT16(1, formato.formato_audio);
  TEST_ASSERT_EQUAL_UINT16(1, formato.canales);
  TEST_ASSERT_EQUAL_UINT32(16000, formato.frecuencia);
  TEST_ASSERT_EQUAL_UINT16(16, formato.bits);
  TEST_ASSERT_EQUAL_UINT32(4, formato.longitud_datos);
  TEST_ASSERT_TRUE(wav_formato_soportado(formato));
}

void test_wav_rechaza_estereo() {
  uint8_t buffer[128];
  const size_t longitud = construir_wav(buffer, 2, 16000, 16, 4, false, 16);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_FALSE(wav_formato_soportado(formato));
}

void test_wav_rechaza_8_bits() {
  uint8_t buffer[128];
  const size_t longitud = construir_wav(buffer, 1, 16000, 8, 4, false, 16);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_FALSE(wav_formato_soportado(formato));
}

void test_wav_rechaza_frecuencia_44k() {
  uint8_t buffer[128];
  const size_t longitud = construir_wav(buffer, 1, 44100, 16, 4, false, 16);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_FALSE(wav_formato_soportado(formato));
}

void test_wav_rechaza_no_riff() {
  uint8_t buffer[12] = {'N', 'O', 'P', 'E', 0, 0, 0, 0, 'W', 'A', 'V', 'E'};

  LectorMemoria lector(buffer, sizeof(buffer));
  FormatoWav formato;
  TEST_ASSERT_FALSE(wav_analizar(lector, formato));
}

void test_wav_salta_list_y_fmt_extendido() {
  uint8_t buffer[160];
  const size_t longitud = construir_wav(buffer, 1, 16000, 16, 8, true, 18);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_EQUAL_UINT32(8, formato.longitud_datos);
  TEST_ASSERT_TRUE(wav_formato_soportado(formato));
}

void test_wav_salta_chunk_impar() {
  uint8_t buffer[160];
  const size_t longitud = construir_wav(buffer, 1, 16000, 16, 4, false, 17);

  LectorMemoria lector(buffer, longitud);
  FormatoWav formato;
  TEST_ASSERT_TRUE(wav_analizar(lector, formato));
  TEST_ASSERT_EQUAL_UINT32(4, formato.longitud_datos);
  TEST_ASSERT_TRUE(wav_formato_soportado(formato));
}

void test_wav_rechaza_data_sin_fmt() {
  uint8_t buffer[64];
  uint8_t audio[4] = {0};
  uint8_t* p = buffer + 12;
  p = escribir_chunk(p, "data", audio, sizeof(audio));

  memcpy(buffer, "RIFF", 4);
  escribir_u32(buffer + 4, static_cast<uint32_t>(p - buffer) - 8);
  memcpy(buffer + 8, "WAVE", 4);

  LectorMemoria lector(buffer, static_cast<size_t>(p - buffer));
  FormatoWav formato;
  TEST_ASSERT_FALSE(wav_analizar(lector, formato));
}

void test_wav_rechaza_data_truncado() {
  uint8_t buffer[128];
  const size_t longitud = construir_wav(buffer, 1, 16000, 16, 8, false, 16);

  LectorMemoria lector(buffer, longitud - 2);
  FormatoWav formato;
  TEST_ASSERT_FALSE(wav_analizar(lector, formato));
}

void setUp() {}

void tearDown() {}

void setup() {
  delay(2000);
  UNITY_BEGIN();
  RUN_TEST(test_wav_valido_mono_16k_16bits);
  RUN_TEST(test_wav_rechaza_estereo);
  RUN_TEST(test_wav_rechaza_8_bits);
  RUN_TEST(test_wav_rechaza_frecuencia_44k);
  RUN_TEST(test_wav_rechaza_no_riff);
  RUN_TEST(test_wav_salta_list_y_fmt_extendido);
  RUN_TEST(test_wav_salta_chunk_impar);
  RUN_TEST(test_wav_rechaza_data_sin_fmt);
  RUN_TEST(test_wav_rechaza_data_truncado);
  UNITY_END();
}

void loop() {}
