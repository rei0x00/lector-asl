/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Pruebas del reparto de muestras entre los canales de audio (RF08).
 * Ejecutar con: pio test -e esp32-s3-devkitc-1
 *
 * El canal efectivo depende de configuracion::CANAL_AUDIO, por lo que la
 * prueba se adapta al valor compilado.
 */

#include <unity.h>

#include <Arduino.h>

#include "audio_i2s.h"
#include "configuracion.h"

namespace {

constexpr int16_t MUESTRA = 1234;

bool canal_izquierdo() {
  return configuracion::CANAL_AUDIO == configuracion::CanalAudio::IZQUIERDO;
}

bool canal_derecho() {
  return configuracion::CANAL_AUDIO == configuracion::CanalAudio::DERECHO;
}

bool canal_estereo() {
  return configuracion::CANAL_AUDIO == configuracion::CanalAudio::ESTEREO;
}

} // namespace

void test_el_canal_configurado_recibe_la_muestra() {
  int16_t marco[2] = {0, 0};
  audio_escribir_canal(marco, MUESTRA);

  TEST_ASSERT_EQUAL_INT16(canal_izquierdo() ? MUESTRA : 0, marco[0]);
  TEST_ASSERT_EQUAL_INT16(canal_derecho() ? MUESTRA : 0, marco[1]);
}

void test_en_mono_el_otro_canal_queda_en_silencio() {
  int16_t marco[2] = {0, 0};
  audio_escribir_canal(marco, MUESTRA);

  if (canal_estereo()) {
    TEST_ASSERT_EQUAL_INT16(MUESTRA, marco[0]);
    TEST_ASSERT_EQUAL_INT16(MUESTRA, marco[1]);
    return;
  }

  TEST_ASSERT_TRUE(canal_izquierdo() || canal_derecho());
  const int16_t silenciado = canal_izquierdo() ? marco[1] : marco[0];
  TEST_ASSERT_EQUAL_INT16(0, silenciado);
}

void test_una_muestra_negativa_se_escribe_sin_cambiar_de_signo() {
  int16_t marco[2] = {0, 0};
  audio_escribir_canal(marco, -1234);

  TEST_ASSERT_EQUAL_INT16(canal_izquierdo() ? -1234 : 0, marco[0]);
  TEST_ASSERT_EQUAL_INT16(canal_derecho() ? -1234 : 0, marco[1]);
}

void test_la_autoprueba_escribe_en_ambos_canales() {
  int16_t marco[2] = {0, 0};
  audio_escribir_ambos_canales(marco, MUESTRA);

  TEST_ASSERT_EQUAL_INT16(MUESTRA, marco[0]);
  TEST_ASSERT_EQUAL_INT16(MUESTRA, marco[1]);
}

void setup() {
  delay(2000);
  UNITY_BEGIN();
  RUN_TEST(test_el_canal_configurado_recibe_la_muestra);
  RUN_TEST(test_en_mono_el_otro_canal_queda_en_silencio);
  RUN_TEST(test_una_muestra_negativa_se_escribe_sin_cambiar_de_signo);
  RUN_TEST(test_la_autoprueba_escribe_en_ambos_canales);
  UNITY_END();
}

void loop() {}
