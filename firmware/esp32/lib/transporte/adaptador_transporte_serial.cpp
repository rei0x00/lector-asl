/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 1.0
 *
 * Implementacion serial del adaptador de transporte (RF07).
 *
 * El ESP32-S3 usa el conector **UART** del devkit (CP2102, GPIO43/44) como
 * enlace con el puente `orquestador/puente_serial.py`, que a su vez habla
 * WebSocket con el orquestador. No se usa Wi-Fi: la demostracion funciona en
 * redes publicas o sin red.
 *
 * El contrato JSON v1.0 no cambia: cada mensaje es una linea terminada en
 * '\n'. Las lineas de diagnostico del firmware ([APP], [POST]...) se escriben
 * por el mismo puerto y el puente las ignora; aqui solo se aceptan las que
 * empiezan por '{'.
 *
 * No hay reconexiones: el puerto se abre una vez. El enlace se considera
 * activo mientras llegue algun mensaje JSON en la ventana de actividad; el
 * puente manda un ping cada segundo para mantenerlo vivo.
 */

#include "adaptador_transporte.h"

#include <Arduino.h>

#include <cstdio>
#include <cstring>

#include "configuracion.h"
#include "lector_lineas.h"

#if defined(ASL_TRANSPORTE_WS)
// Este archivo solo compila en modo serial; el WS vive en adaptador_transporte_ws.cpp.
#else

#if defined(ARDUINO_USB_CDC_ON_BOOT) && ARDUINO_USB_CDC_ON_BOOT
#error "El transporte serial usa el UART (conector UART del devkit). Compila con ARDUINO_USB_CDC_ON_BOOT=0."
#endif

namespace {

/** Capacidad del buffer de recepcion: dos lineas maximas sin consumir. */
constexpr size_t CAPACIDAD_RX = configuracion::MAX_LINEA * 2;

/** Lineas recibidas pendientes de que la aplicacion las consuma. */
char buffer_rx[CAPACIDAD_RX];
size_t rx_usados = 0;

/** Linea en construccion mientras llegan los bytes del UART. */
char linea_entrada[configuracion::MAX_LINEA];
LectorLineas lector;

/** Momento del ultimo mensaje JSON valido, para detectar la caida del enlace. */
unsigned long ultima_rx_ms = 0;
bool hay_rx = false;

/** Registra el diagnostico por el monitor serial. */
void registrar(const char* mensaje) {
  Serial.printf("[TRANSPORTE] %s\n", mensaje);
}

/**
 * Agrega una linea completa al buffer de recepcion.
 * Si no cabe entera se descarta: nunca se reserva memoria dinamica.
 */
void rx_agregar(const char* linea) {
  const size_t largo = strlen(linea);
  if (largo + 1 > sizeof(buffer_rx) - rx_usados) {
    return;
  }
  memcpy(buffer_rx + rx_usados, linea, largo);
  rx_usados += largo;
  buffer_rx[rx_usados++] = '\n';
}

} // namespace

void transporte_iniciar() {
  registrar("Iniciando transporte serial (conector UART, sin Wi-Fi)");
  rx_usados = 0;
  hay_rx = false;
  ultima_rx_ms = 0;
  lector.reiniciar();
}

void transporte_actualizar() {
  // Se drenan todos los bytes disponibles para no acumular retraso.
  while (Serial.available() > 0) {
    const int valor = Serial.read();
    if (valor < 0) {
      break;
    }
    if (!lector.alimentar(static_cast<char>(valor), linea_entrada, sizeof(linea_entrada))) {
      continue;
    }
    if (linea_entrada[0] != '{') {
      // Diagnostico o ruido del arranque: no es parte del contrato.
      continue;
    }
    rx_agregar(linea_entrada);
    ultima_rx_ms = millis();
    hay_rx = true;
  }
}

bool transporte_red_conectada() {
  // En serial no hay red: se informa el enlace con el puente.
  return transporte_conectado();
}

const char* transporte_ip_red() {
  // Sin Wi-Fi no hay IP; el autodiagnostico muestra la etiqueta del transporte.
  return "";
}

bool transporte_conectado() {
  if (!hay_rx) {
    return false;
  }
  // La resta sin signo es segura ante el desbordamiento de millis().
  return (millis() - ultima_rx_ms) <= configuracion::SERIAL_VENTANA_MS;
}

bool transporte_enviar(const char* mensaje) {
  if (mensaje == nullptr) {
    return false;
  }
  const size_t largo = strlen(mensaje);
  if (Serial.write(reinterpret_cast<const uint8_t*>(mensaje), largo) != largo) {
    return false;
  }
  return Serial.write(static_cast<uint8_t>('\n')) == 1;
}

bool transporte_recibir(char* salida, size_t max) {
  if (salida == nullptr || max == 0) {
    return false;
  }
  const char* fin = static_cast<const char*>(memchr(buffer_rx, '\n', rx_usados));
  if (fin == nullptr) {
    return false;
  }
  const size_t longitud = static_cast<size_t>(fin - buffer_rx);
  const size_t consumidos = longitud + 1;
  const bool valida = longitud > 0 && longitud < max;
  if (valida) {
    memcpy(salida, buffer_rx, longitud);
    salida[longitud] = '\0';
  }
  memmove(buffer_rx, buffer_rx + consumidos, rx_usados - consumidos);
  rx_usados -= consumidos;
  return valida;
}

void transporte_reconectar() {
  // El enlace serial no se reconecta: el puente mantiene el puerto abierto.
}

#endif // ASL_TRANSPORTE_WS
