/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Logica de la aplicacion: envia el hello al conectar, valida el contrato y
 * despacha cada letra a la OLED y a la cola de audio (RF07, RF08).
 */

#include "app.h"

#include <Arduino.h>

#include <cstdio>

#include "adaptador_transporte.h"
#include "autodiagnostico.h"
#include "cola_audio.h"
#include "comandos_serial.h"
#include "configuracion.h"
#include "protocolo.h"
#include "puerto_audio.h"
#include "puerto_pantalla.h"

namespace {

/** Buffer de recepcion de lineas. */
char linea[512];

/** Evita reenviar el hello mas de una vez por conexion. */
bool hello_enviado = false;
bool ws_estaba_conectado = false;

/** Salida visual inyectada por el composition root. */
PuertoPantalla* pantalla_salida = nullptr;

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

/**
 * Aplica una letra validada a las salidas fisicas.
 * La OLED se actualiza de inmediato y el audio se procesa en otra tarea para
 * no retrasar el enlace (RNF02).
 */
void procesar_letra(char letra) {
  const char texto[2] = {letra, '\0'};
  if (!protocolo_letra_valida(texto)) {
    Serial.printf("[APP] Letra fuera del MVP: %c\n", letra);
    return;
  }

  if (pantalla_salida != nullptr) {
    pantalla_salida->mostrar_letra(letra);
  }

  if (!cola_audio_encolar(letra)) {
    registrar("letra no encolada");
  }
}

/** Despacha un mensaje ya validado por el modulo de protocolo. */
void despachar(const MensajeProtocolo& mensaje) {
  switch (mensaje.accion) {
  case AccionProtocolo::PING:
    responder_pong(mensaje.ts);
    break;
  case AccionProtocolo::LETRA:
    Serial.printf("[APP] Letra %c (confianza %.2f)\n", mensaje.letra, mensaje.confianza);
    procesar_letra(mensaje.letra);
    break;
  case AccionProtocolo::ERROR:
    Serial.printf("[APP] error del orquestador: %s\n", mensaje.motivo);
    break;
  case AccionProtocolo::DESCONOCIDA:
  default:
    break;
  }
}

} // namespace

void app_iniciar(PuertoPantalla& pantalla, PuertoAudio& audio) {
  Serial.begin(configuracion::SERIAL_BAUDIOS);
  delay(200);
  Serial.println("[APP] ASL IoT - firmware 1.0");

  pantalla_salida = &pantalla;

  if (!pantalla.iniciar()) {
    registrar("OLED no disponible");
  }
  if (!audio.iniciar()) {
    registrar("audio no disponible");
  }
  if (!cola_audio_iniciar(audio)) {
    registrar("cola de audio no disponible");
  }

  autodiagnostico_ejecutar(pantalla, audio);

  comandos_serial_iniciar();
  transporte_iniciar();

  ws_estaba_conectado = false;
  hello_enviado = false;
}

void app_actualizar() {
  transporte_actualizar();
  transporte_reconectar();

  // El resumen del autodiagnostico se completa con la red y el enlace en
  // cuanto estan disponibles. Solo se consulta la IP mientras falta reportar.
  if (transporte_red_conectada() && autodiagnostico_wifi_pendiente()) {
    autodiagnostico_wifi(true, transporte_ip_red());
  }

  const bool conectado = transporte_conectado();
  if (conectado) {
    autodiagnostico_enlace(true);
  }
  if (conectado && !ws_estaba_conectado) {
    hello_enviado = false;
  }
  ws_estaba_conectado = conectado;

  if (conectado && !hello_enviado) {
    enviar_hello();
  }

  // Comandos de desarrollo por el monitor serial. En el transporte serial el
  // UART es el enlace de datos y esta funcion no hace nada.
  comandos_serial_actualizar(procesar_letra);

  // Se drenan todas las lineas pendientes para no acumular retraso ante una
  // rafaga de mensajes (p. ej. ping + letra).
  bool atendido = false;
  while (transporte_recibir(linea, sizeof(linea))) {
    MensajeProtocolo mensaje;
    if (protocolo_procesar(linea, mensaje)) {
      despachar(mensaje);
    } else {
      // PR-13: se descarta el mensaje invalido y se continua funcionando.
      registrar("mensaje descartado");
    }
    atendido = true;
  }

  // Sin trabajo pendiente se cede CPU para no girar al 100 % en vacio.
  if (!atendido) {
    vTaskDelay(pdMS_TO_TICKS(1));
  }
}
