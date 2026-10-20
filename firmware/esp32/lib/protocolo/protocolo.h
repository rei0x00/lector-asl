/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Validacion del contrato de mensajes JSON v1.0 (docs/03_arquitectura.md).
 * Cubre el descarte de JSON invalido y de letras fuera del MVP (RF07, PR-13).
 */

#ifndef PROTOCOLO_H
#define PROTOCOLO_H

#include <Arduino.h>

/** Letras estaticas del corpus del MVP (J y Z quedan fuera). */
extern const char* const LETRAS_MVP;

/** Version del contrato de mensajes. */
extern const char* const VERSION_CONTRATO;

/** Accion que el orquestador solicita al equipo. */
enum class AccionProtocolo {
  PING,        /**< El orquestador pide un pong con el mismo ts. */
  LETRA,       /**< Letra reconocida y estable. */
  ERROR,       /**< El orquestador reporta un problema. */
  DESCONOCIDA, /**< Mensaje fuera del contrato o JSON invalido. */
};

/** Resultado del analisis de una linea JSON. */
struct MensajeProtocolo {
  AccionProtocolo accion = AccionProtocolo::DESCONOCIDA;
  char letra = '\0';    /**< Solo valido cuando accion == LETRA. */
  float confianza = 0;  /**< Solo valido cuando accion == LETRA. */
  long long ts = 0;     /**< Marca de tiempo (PING, LETRA o PONG). */
  char motivo[24] = {}; /**< Solo valido cuando accion == ERROR. */
};

/** Indica si una letra pertenece al corpus del MVP. */
bool protocolo_letra_valida(const char* letra);

/**
 * Analiza una linea JSON segun el contrato v1.0.
 * @return true si el mensaje es valido y reconocido; false si es invalido o
 *         esta fuera del contrato (se debe descartar sin romper el equipo).
 */
bool protocolo_procesar(const char* texto, MensajeProtocolo& salida);

#endif // PROTOCOLO_H
