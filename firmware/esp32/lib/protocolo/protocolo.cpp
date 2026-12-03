/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Implementacion de la validacion del contrato JSON v1.0.
 */

#include "protocolo.h"

#include <ArduinoJson.h>
#include <cstring>

const char* const LETRAS_MVP = "BCDFIKLOWY";
const char* const VERSION_CONTRATO = "1.0";

namespace {

/** Tamano del documento JSON para los mensajes del contrato. */
constexpr size_t CAPACIDAD_JSON = 512;

JsonDocument documento;

} // namespace

bool protocolo_letra_valida(const char* letra) {
  return letra != nullptr && letra[0] != '\0' && strchr(LETRAS_MVP, letra[0]) != nullptr;
}

bool protocolo_procesar(const char* texto, MensajeProtocolo& salida) {
  salida = MensajeProtocolo{};
  if (texto == nullptr) {
    return false;
  }
  if (deserializeJson(documento, texto)) {
    // PR-13: el JSON invalido se descarta y el equipo continua funcionando.
    return false;
  }

  const char* tipo = documento["type"] | "";
  salida.ts = documento["ts"] | 0LL;

  if (strcmp(tipo, "ping") == 0) {
    salida.accion = AccionProtocolo::PING;
    return true;
  }
  if (strcmp(tipo, "letter") == 0) {
    const char* letra = documento["letter"] | "";
    if (!protocolo_letra_valida(letra)) {
      return false;
    }
    salida.accion = AccionProtocolo::LETRA;
    salida.letra = letra[0];
    salida.confianza = documento["confidence"] | 0.0f;
    return true;
  }
  if (strcmp(tipo, "error") == 0) {
    salida.accion = AccionProtocolo::ERROR;
    const char* motivo = documento["reason"] | "";
    strncpy(salida.motivo, motivo, sizeof(salida.motivo) - 1);
    return true;
  }
  return false;
}
