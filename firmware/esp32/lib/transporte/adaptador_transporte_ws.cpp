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

#include <cstdio>
#include <cstring>

#include "configuracion.h"

#if defined(ASL_TRANSPORTE_WS)

namespace {

/** Capacidad del buffer de recepcion: dos lineas maximas sin consumir. */
constexpr size_t CAPACIDAD_RX = configuracion::MAX_LINEA * 2;

WebSocketsClient cliente;
bool ws_conectado = false;
unsigned long ultimo_intento_ms = 0;
unsigned long espera_reconexion_ms = configuracion::RECONEXION_BASE_MS;

/**
 * Buffer lineal de lineas recibidas del callback. Se usa un arreglo fijo en
 * lugar de String para evitar asignaciones de heap en el bucle principal.
 */
char buffer_rx[CAPACIDAD_RX];
size_t rx_usados = 0;

/** Registra el diagnostico por el monitor serial. */
void registrar(const char* mensaje) {
  Serial.printf("[TRANSPORTE] %s\n", mensaje);
}

/**
 * Agrega un mensaje completo al buffer de recepcion, con su salto de linea.
 * Si no cabe entero se descarta: nunca se reserva memoria dinamica.
 * @param datos  Carga recibida del WebSocket.
 * @param largo  Cantidad de bytes de la carga.
 */
void rx_agregar(const uint8_t* datos, size_t largo) {
  if (datos == nullptr) {
    return;
  }
  const size_t necesarios = largo + 1;
  if (necesarios > sizeof(buffer_rx) - rx_usados) {
    return;
  }
  memcpy(buffer_rx + rx_usados, datos, largo);
  rx_usados += largo;
  buffer_rx[rx_usados++] = '\n';
}

/** Callback de eventos del WebSocket. */
void al_evento(WStype_t tipo, uint8_t* carga, size_t longitud) {
  switch (tipo) {
  case WStype_CONNECTED:
    ws_conectado = true;
    espera_reconexion_ms = configuracion::RECONEXION_BASE_MS;
    registrar("WebSocket conectado");
    break;
  case WStype_DISCONNECTED:
    if (ws_conectado) {
      registrar("WebSocket desconectado");
    }
    ws_conectado = false;
    break;
  case WStype_TEXT:
    rx_agregar(carga, longitud);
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
    WiFi.begin(configuracion::RED_SSID, configuracion::RED_CLAVE);
    registrar("Asociando Wi-Fi...");
  }
}

} // namespace

void transporte_iniciar() {
  registrar("Iniciando transporte Wi-Fi + WebSocket");
  rx_usados = 0;
  asegurar_red();
  cliente.begin(configuracion::HOST_ORQUESTADOR, configuracion::PUERTO_ORQUESTADOR, configuracion::RUTA_WS);
  cliente.onEvent(al_evento);
  cliente.setReconnectInterval(configuracion::RECONEXION_BASE_MS);
  // Da margen a la primera asociacion Wi-Fi antes de que el reintento actue.
  ultimo_intento_ms = millis();
}

void transporte_actualizar() {
  asegurar_red();
  // Sin Wi-Fi no tiene sentido que la biblioteca intente conectar el socket:
  // su connect() es bloqueante (WEBSOCKETS_TCP_TIMEOUT).
  if (WiFi.status() != WL_CONNECTED) {
    return;
  }
  cliente.loop();
}

bool transporte_red_conectada() {
  return WiFi.status() == WL_CONNECTED;
}

const char* transporte_ip_red() {
  static char ip[16] = {0};
  if (WiFi.status() != WL_CONNECTED) {
    ip[0] = '\0';
    return ip;
  }
  // Se formatea sin String para no asignar heap en cada iteracion del bucle.
  const IPAddress direccion = WiFi.localIP();
  snprintf(ip, sizeof(ip), "%u.%u.%u.%u", direccion[0], direccion[1], direccion[2],
           direccion[3]);
  return ip;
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
  const wl_status_t estado = WiFi.status();
  if (estado == WL_CONNECTED) {
    espera_reconexion_ms = configuracion::RECONEXION_BASE_MS;
    return;
  }
  // Mientras el driver esta asociando (WL_IDLE_STATUS) no se reinicia el
  // intento, para no abortar una conexion en curso.
  if (estado == WL_IDLE_STATUS) {
    return;
  }
  // Solo se reintenta Wi-Fi: el WebSocket lo reconecta la biblioteca dentro de
  // cliente.loop() cuando hay red, sin duplicar el backoff.
  const unsigned long ahora = millis();
  if ((ahora - ultimo_intento_ms) < espera_reconexion_ms) {
    return;
  }
  ultimo_intento_ms = ahora;
  espera_reconexion_ms = min(espera_reconexion_ms * 2, configuracion::RECONEXION_MAX_MS);
  WiFi.disconnect();
  WiFi.begin(configuracion::RED_SSID, configuracion::RED_CLAVE);
  registrar("Reintentando Wi-Fi");
}

#endif // ASL_TRANSPORTE_WS
