/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Pruebas del parsing del contrato JSON v1.0 (RF07, PR-13).
 * Ejecutar con: pio test -e esp32-s3-devkitc-1
 *
 * Prueban lib/protocolo/ de forma aislada, sin depender del transporte.
 */

#include <unity.h>

#include "protocolo.h"

void test_ping_se_reconoce() {
  MensajeProtocolo mensaje;
  TEST_ASSERT_TRUE(protocolo_procesar(R"({"type":"ping","ts":123})", mensaje));
  TEST_ASSERT_EQUAL(static_cast<int>(AccionProtocolo::PING), static_cast<int>(mensaje.accion));
  TEST_ASSERT_EQUAL_INT(123, mensaje.ts);
}

void test_ts_grande_no_se_desborda() {
  // Regresion detectada con hardware: el ts en milisegundos excede 32 bits.
  MensajeProtocolo mensaje;
  TEST_ASSERT_TRUE(protocolo_procesar(R"({"type":"ping","ts":1792461670123})", mensaje));
  TEST_ASSERT_EQUAL_INT64(1792461670123LL, mensaje.ts);
}

void test_letter_valida_esta_en_el_mvp() {
  MensajeProtocolo mensaje;
  const char* texto = R"({"type":"letter","letter":"B","confidence":0.9,"ts":123})";
  TEST_ASSERT_TRUE(protocolo_procesar(texto, mensaje));
  TEST_ASSERT_EQUAL(static_cast<int>(AccionProtocolo::LETRA), static_cast<int>(mensaje.accion));
  TEST_ASSERT_EQUAL_CHAR('B', mensaje.letra);
  TEST_ASSERT_EQUAL_FLOAT(0.9f, mensaje.confianza);
}

void test_letter_fuera_del_mvp_se_rechaza() {
  MensajeProtocolo mensaje;
  TEST_ASSERT_FALSE(protocolo_procesar(R"({"type":"letter","letter":"A"})", mensaje));
}

void test_json_invalido_se_descarta() {
  MensajeProtocolo mensaje;
  TEST_ASSERT_FALSE(protocolo_procesar("{esto no es json", mensaje));
}

void test_error_del_orquestador() {
  MensajeProtocolo mensaje;
  TEST_ASSERT_TRUE(protocolo_procesar(R"({"type":"error","reason":"invalid_json"})", mensaje));
  TEST_ASSERT_EQUAL(static_cast<int>(AccionProtocolo::ERROR), static_cast<int>(mensaje.accion));
  TEST_ASSERT_EQUAL_STRING("invalid_json", mensaje.motivo);
}

void test_tipo_desconocido_se_descarta() {
  MensajeProtocolo mensaje;
  TEST_ASSERT_FALSE(protocolo_procesar(R"({"type":"saludo","ts":1})", mensaje));
}

void test_letras_mvp_correctas() {
  TEST_ASSERT_EQUAL_STRING("BCDFIKLOWY", LETRAS_MVP);
}

void setup() {
  delay(2000);
  UNITY_BEGIN();
  RUN_TEST(test_ping_se_reconoce);
  RUN_TEST(test_ts_grande_no_se_desborda);
  RUN_TEST(test_letter_valida_esta_en_el_mvp);
  RUN_TEST(test_letter_fuera_del_mvp_se_rechaza);
  RUN_TEST(test_json_invalido_se_descarta);
  RUN_TEST(test_error_del_orquestador);
  RUN_TEST(test_tipo_desconocido_se_descarta);
  RUN_TEST(test_letras_mvp_correctas);
  UNITY_END();
}

void loop() {}
