/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 1.0
 *
 * Pruebas del lector de lineas del transporte serial (RF07, PR-13).
 * Ejecutar con: pio test -e esp32-s3-devkitc-1
 *
 * No necesitan hardware: se alimentan bytes a mano.
 */

#include <unity.h>

#include <cstring>

#include "lector_lineas.h"

namespace {

/** Alimenta una cadena completa (sin '\n'); siempre devuelve false. */
void alimentar_texto(LectorLineas& lector, const char* texto, char* salida, size_t max) {
  for (const char* p = texto; *p != '\0'; ++p) {
    lector.alimentar(*p, salida, max);
  }
}

} // namespace

void test_entrega_la_linea_al_cerrar() {
  LectorLineas lector;
  char salida[64];
  const char* texto = R"({"type":"ping","ts":123})";
  alimentar_texto(lector, texto, salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING(texto, salida);
}

void test_ignora_el_retorno_de_carro() {
  LectorLineas lector;
  char salida[16];
  alimentar_texto(lector, "HOLA\r", salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING("HOLA", salida);
}

void test_linea_vacia_se_descarta() {
  LectorLineas lector;
  char salida[16];
  TEST_ASSERT_FALSE(lector.alimentar('\n', salida, sizeof(salida)));
}

void test_linea_mas_larga_que_el_buffer_se_descarta() {
  LectorLineas lector;
  char salida[8];
  alimentar_texto(lector, "0123456789ABCDEF", salida, sizeof(salida));
  TEST_ASSERT_FALSE(lector.alimentar('\n', salida, sizeof(salida)));
}

void test_desbordamiento_interno_se_descarta() {
  LectorLineas lector;
  char salida[configuracion::MAX_LINEA + 1];
  for (size_t i = 0; i < configuracion::MAX_LINEA + 10; ++i) {
    lector.alimentar('X', salida, sizeof(salida));
  }
  TEST_ASSERT_FALSE(lector.alimentar('\n', salida, sizeof(salida)));
}

void test_buffer_justo_admite_la_linea() {
  LectorLineas lector;
  char salida[5];
  alimentar_texto(lector, "ABCD", salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING("ABCD", salida);
}

void test_dos_lineas_seguidas() {
  LectorLineas lector;
  char salida[16];
  alimentar_texto(lector, "UNO", salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING("UNO", salida);

  alimentar_texto(lector, "DOS", salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING("DOS", salida);
}

void test_reiniciar_descarta_lo_acumulado() {
  LectorLineas lector;
  char salida[16];
  alimentar_texto(lector, "BASURA", salida, sizeof(salida));
  lector.reiniciar();
  TEST_ASSERT_FALSE(lector.alimentar('\n', salida, sizeof(salida)));

  alimentar_texto(lector, "OK", salida, sizeof(salida));
  TEST_ASSERT_TRUE(lector.alimentar('\n', salida, sizeof(salida)));
  TEST_ASSERT_EQUAL_STRING("OK", salida);
}

void setup() {
  delay(2000);
  UNITY_BEGIN();
  RUN_TEST(test_entrega_la_linea_al_cerrar);
  RUN_TEST(test_ignora_el_retorno_de_carro);
  RUN_TEST(test_linea_vacia_se_descarta);
  RUN_TEST(test_linea_mas_larga_que_el_buffer_se_descarta);
  RUN_TEST(test_desbordamiento_interno_se_descarta);
  RUN_TEST(test_buffer_justo_admite_la_linea);
  RUN_TEST(test_dos_lineas_seguidas);
  RUN_TEST(test_reiniciar_descarta_lo_acumulado);
  UNITY_END();
}

void loop() {}
