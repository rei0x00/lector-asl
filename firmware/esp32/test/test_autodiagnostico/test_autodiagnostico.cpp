/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Pruebas de la logica del autodiagnostico de arranque (RF08, PR-07).
 * Ejecutar con: pio test -e esp32-s3-devkitc-1
 *
 * Solo se prueban las funciones puras del modulo; las comprobaciones fisicas
 * se verifican en la placa con el procedimiento manual del README.
 */

#include <unity.h>

#include <Arduino.h>

#include <cstring>

#include "autodiagnostico.h"

namespace {

ResultadoAutodiagnostico resultado_completo() {
  ResultadoAutodiagnostico resultado;
  resultado.oled = EstadoComponente::OK;
  resultado.audio = EstadoComponente::OK;
  resultado.sistema_archivos = EstadoComponente::OK;
  resultado.wifi = EstadoComponente::OK;
  resultado.enlace = EstadoComponente::OK;
  resultado.wav_validos = 10;
  resultado.wav_esperados = 10;
  return resultado;
}

} // namespace

void test_estado_texto_de_cada_estado() {
  TEST_ASSERT_EQUAL_STRING("OK", autodiagnostico_estado_texto(EstadoComponente::OK));
  TEST_ASSERT_EQUAL_STRING("AVISO", autodiagnostico_estado_texto(EstadoComponente::ADVERTENCIA));
  TEST_ASSERT_EQUAL_STRING("ERROR", autodiagnostico_estado_texto(EstadoComponente::ERROR));
  TEST_ASSERT_EQUAL_STRING("...", autodiagnostico_estado_texto(EstadoComponente::PENDIENTE));
}

void test_linea_alinea_la_etiqueta() {
  char linea[32];

  autodiagnostico_linea(linea, sizeof(linea), "OLED", EstadoComponente::OK);
  TEST_ASSERT_EQUAL_STRING("OLED  OK", linea);

  autodiagnostico_linea(linea, sizeof(linea), "AUDIO", EstadoComponente::ERROR);
  TEST_ASSERT_EQUAL_STRING("AUDIO ERROR", linea);

  autodiagnostico_linea(linea, sizeof(linea), "WiFi", EstadoComponente::PENDIENTE);
  TEST_ASSERT_EQUAL_STRING("WiFi  ...", linea);
}

void test_linea_respeta_el_tamano_del_buffer() {
  char linea[8];
  memset(linea, 'X', sizeof(linea));

  autodiagnostico_linea(linea, sizeof(linea), "OLED", EstadoComponente::OK);
  TEST_ASSERT_EQUAL_UINT(7, static_cast<unsigned>(strlen(linea)));
}

void test_componentes_locales_cuentan_solo_tres() {
  ResultadoAutodiagnostico resultado = resultado_completo();
  resultado.wifi = EstadoComponente::PENDIENTE;
  resultado.enlace = EstadoComponente::PENDIENTE;

  TEST_ASSERT_EQUAL_UINT8(3, autodiagnostico_componentes_locales_ok(resultado));
}

void test_componentes_ok_cuenta_todos() {
  TEST_ASSERT_EQUAL_UINT8(5, autodiagnostico_componentes_ok(resultado_completo()));
}

void test_sin_fallos_detecta_el_error() {
  ResultadoAutodiagnostico resultado = resultado_completo();
  TEST_ASSERT_TRUE(autodiagnostico_sin_fallos(resultado));

  resultado.oled = EstadoComponente::ERROR;
  TEST_ASSERT_FALSE(autodiagnostico_sin_fallos(resultado));

  resultado.oled = EstadoComponente::OK;
  resultado.sistema_archivos = EstadoComponente::ADVERTENCIA;
  TEST_ASSERT_FALSE(autodiagnostico_sin_fallos(resultado));
}

void test_pendiente_no_es_fallo() {
  ResultadoAutodiagnostico resultado;
  TEST_ASSERT_TRUE(autodiagnostico_sin_fallos(resultado));
  TEST_ASSERT_EQUAL_UINT8(0, autodiagnostico_componentes_ok(resultado));
}

void test_resultado_por_defecto_esta_pendiente() {
  ResultadoAutodiagnostico resultado;
  TEST_ASSERT_EQUAL(static_cast<int>(EstadoComponente::PENDIENTE),
                    static_cast<int>(resultado.oled));
  TEST_ASSERT_EQUAL_UINT8(0, resultado.wav_validos);
  TEST_ASSERT_EQUAL_UINT8(0, resultado.wav_esperados);
  TEST_ASSERT_EQUAL_UINT8(0, strlen(resultado.ip));
}

void test_numero_de_componentes_declarados() {
  TEST_ASSERT_EQUAL_UINT8(3, AUTODIAGNOSTICO_COMPONENTES_LOCALES);
  TEST_ASSERT_EQUAL_UINT8(5, AUTODIAGNOSTICO_COMPONENTES_TOTALES);
}

void setup() {
  delay(2000);
  UNITY_BEGIN();
  RUN_TEST(test_estado_texto_de_cada_estado);
  RUN_TEST(test_linea_alinea_la_etiqueta);
  RUN_TEST(test_linea_respeta_el_tamano_del_buffer);
  RUN_TEST(test_componentes_locales_cuentan_solo_tres);
  RUN_TEST(test_componentes_ok_cuenta_todos);
  RUN_TEST(test_sin_fallos_detecta_el_error);
  RUN_TEST(test_pendiente_no_es_fallo);
  RUN_TEST(test_resultado_por_defecto_esta_pendiente);
  RUN_TEST(test_numero_de_componentes_declarados);
  UNITY_END();
}

void loop() {}
