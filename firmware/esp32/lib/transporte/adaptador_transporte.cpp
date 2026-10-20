/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Implementacion Wi-Fi + WebSocket del adaptador de transporte (RF07).
 *
 * El ESP32-S3 se asocia a la red local y abre un WebSocket contra el
 * orquestador en el puerto 8000. La reconexion es automatica con retroceso
 * exponencial acotado para cumplir el limite de 5 s (RNF04).
 *
 * El puerto serial solo se usa para registrar diagnostico (Serial.print).
 */

#include "adaptador_transporte.h"

#include <WebSocketsClient.h>
#include <WiFi.h>

namespace {

/** Credenciales y destino inyectados por variables de entorno (build_flags). */
#ifdef WIFI_SSID
constexpr const char* RED_SSID = WIFI_SSID;
#else
constexpr const char* RED_SSID = "";
#endif

#ifdef WIFI_PASS
constexpr const char* RED_CLAVE = WIFI_PASS;
#else
constexpr const char* RED_CLAVE = "";
#endif

#ifdef ORQUESTADOR_HOST
constexpr const char* HOST_ORQUESTADOR = ORQUESTADOR_HOST;
#else
constexpr const char* HOST_ORQUESTADOR = "127.0.0.1";
#endif

#ifdef ORQUESTADOR_PUERTO
constexpr uint16_t PUERTO_ORQUESTADOR = ORQUESTADOR_PUERTO;
#else
constexpr uint16_t PUERTO_ORQUESTADOR = 8000;
#endif

/** Reintento de reconexion: arranca en 500 ms y se acota a 4 s (< 5 s). */
constexpr unsigned long RECONEXION_BASE_MS = 500;
constexpr unsigned long RECONEXION_MAX_MS = 4000;

/** Tamano maximo de una linea JSON recibida. */
constexpr size_t MAX_LINEA = 512;

WebSocketsClient cliente;
bool ws_conectado = false;
unsigned long ultimo_intento_ms = 0;
unsigned long espera_reconexion_ms = RECONEXION_BASE_MS;

/** Buffer de lineas recibidas del callback (consumido por transporte_recibir). */
String lineas_pendientes;

/** Registra el diagnostico por el monitor serial. */
void registrar(const char* mensaje) {
  Serial.printf("[TRANSPORTE] %s\n", mensaje);
}

/** Callback de eventos del WebSocket. */
void al_evento(WStype_t tipo, uint8_t* carga, size_t longitud) {
  switch (tipo) {
  case WStype_CONNECTED:
    ws_conectado = true;
    espera_reconexion_ms = RECONEXION_BASE_MS;
    registrar("WebSocket conectado");
    break;
  case WStype_DISCONNECTED:
    if (ws_conectado) {
      registrar("WebSocket desconectado");
    }
    ws_conectado = false;
    break;
  case WStype_TEXT:
    if (carga != nullptr) {
      lineas_pendientes.concat(reinterpret_cast<const char*>(carga), longitud);
      lineas_pendientes += '\n';
    }
    break;
  default:
    break;
  }
}

/** Asocia la red Wi-Fi si aun no hay enlace. */
void asegurar_red() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  if (WiFi.getMode() == WIFI_OFF) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(RED_SSID, RED_CLAVE);
    registrar("Asociando Wi-Fi...");
  }
}

} // namespace

void transporte_iniciar() {
  Serial.begin(115200);
  delay(200);
  registrar("Iniciando transporte Wi-Fi + WebSocket");
  asegurar_red();
  cliente.begin(HOST_ORQUESTADOR, PUERTO_ORQUESTADOR, "/");
  cliente.onEvent(al_evento);
  cliente.setReconnectInterval(RECONEXION_BASE_MS);
  lineas_pendientes.reserve(MAX_LINEA);
}

void transporte_actualizar() {
  asegurar_red();
  cliente.loop();
}

bool transporte_red_conectada() {
  return WiFi.status() == WL_CONNECTED;
}

bool transporte_conectado() {
  return ws_conectado;
}

bool transporte_enviar(const char* mensaje) {
  if (mensaje == nullptr || !ws_conectado) {
    return false;
  }
  return cliente.sendTXT(mensaje);
}

bool transporte_recibir(char* salida, size_t max) {
  if (salida == nullptr || max == 0) {
    return false;
  }
  const int fin = lineas_pendientes.indexOf('\n');
  if (fin < 0) {
    return false;
  }
  const String linea = lineas_pendientes.substring(0, fin);
  lineas_pendientes.remove(0, static_cast<unsigned int>(fin) + 1);
  if (linea.isEmpty() || linea.length() >= max) {
    return false;
  }
  linea.toCharArray(salida, max);
  return true;
}

void transporte_reconectar() {
  const unsigned long ahora = millis();
  if (ws_conectado || (ahora - ultimo_intento_ms) < espera_reconexion_ms) {
    return;
  }
  ultimo_intento_ms = ahora;
  espera_reconexion_ms = min(espera_reconexion_ms * 2, RECONEXION_MAX_MS);
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect();
    WiFi.begin(RED_SSID, RED_CLAVE);
    registrar("Reintentando Wi-Fi");
    return;
  }
  cliente.disconnect();
  cliente.begin(HOST_ORQUESTADOR, PUERTO_ORQUESTADOR, "/");
  registrar("Reintentando WebSocket");
}
