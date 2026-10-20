/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Logica de la aplicacion: envia el hello al conectar y despacha los mensajes
 * del contrato.
 */

#include "app.h"

#include <ArduinoJson.h>

#include "adaptador_transporte.h"
#include "protocolo.h"

namespace {

/** Buffer de recepcion de lineas. */
char linea[512];

/** Evita reenviar el hello mas de una vez por conexion. */
bool hello_enviado = false;
bool ws_estaba_conectado = false;

/** Registra el diagnostico por el monitor serial. */
void registrar(const char* mensaje) {
  Serial.printf("[APP] %s\n", mensaje);
}

/** Envia el mensaje de presentacion al orquestador. */
void enviar_hello() {
  char mensaje[96];
  snprintf(mensaje, sizeof(mensaje), "{\"type\":\"hello\",\"role\":\"esp32\",\"version\":\"%s\"}",
           VERSION_CONTRATO);
  if (transporte_enviar(mensaje)) {
    hello_enviado = true;
    registrar("hello enviado");
  }
}

/** Responde un pong al ping recibido, respetando el ts. */
void responder_pong(long long ts) {
  char mensaje[64];
  snprintf(mensaje, sizeof(mensaje), "{\"type\":\"pong\",\"ts\":%lld}", ts);
  transporte_enviar(mensaje);
}

/** Despacha un mensaje ya validado por el modulo de protocolo. */
void despachar(const MensajeProtocolo& mensaje) {
  switch (mensaje.accion) {
  case AccionProtocolo::PING:
    responder_pong(mensaje.ts);
    break;
  case AccionProtocolo::LETRA:
    // Salida fisica de P3 (OLED + audio) se enganchara aqui en el Sprint 2.
    registrar("letra recibida");
    break;
  case AccionProtocolo::ERROR:
    registrar("error del orquestador");
    break;
  case AccionProtocolo::DESCONOCIDA:
  default:
    break;
  }
}

} // namespace

void app_iniciar() {
  transporte_iniciar();
  ws_estaba_conectado = false;
  hello_enviado = false;
}

void app_actualizar() {
  transporte_actualizar();
  transporte_reconectar();

  const bool conectado = transporte_conectado();
  if (conectado && !ws_estaba_conectado) {
    hello_enviado = false;
  }
  ws_estaba_conectado = conectado;

  if (conectado && !hello_enviado) {
    enviar_hello();
  }

  if (!transporte_recibir(linea, sizeof(linea))) {
    return;
  }
  MensajeProtocolo mensaje;
  if (protocolo_procesar(linea, mensaje)) {
    despachar(mensaje);
  } else {
    // PR-13: se descarta el mensaje invalido y se continua funcionando.
    registrar("mensaje descartado");
  }
}
