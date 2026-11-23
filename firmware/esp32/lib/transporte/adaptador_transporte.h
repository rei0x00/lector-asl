/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Interfaz comun de transporte. El enlace del ESP32-S3 es Wi-Fi + WebSocket
 * sobre la red local (RF07, docs/03_arquitectura.md). El puerto serial queda
 * reservado para el monitor de diagnostico, nunca como transporte de mensajes.
 */

#ifndef ADAPTADOR_TRANSPORTE_H
#define ADAPTADOR_TRANSPORTE_H

#include <Arduino.h>

/** Inicia la red Wi-Fi y prepara el cliente WebSocket. */
void transporte_iniciar();

/**
 * Bombea el cliente WebSocket. Debe llamarse en cada iteracion del bucle
 * principal, ya que la biblioteca WebSockets entrega los eventos por callback.
 */
void transporte_actualizar();

/** Indica si el ESP32-S3 tiene asociacion Wi-Fi activa. */
bool transporte_red_conectada();

/**
 * Direccion IP del enlace Wi-Fi.
 * @return Cadena con la IP o cadena vacia si todavia no hay asociacion.
 */
const char* transporte_ip_red();

/** Indica si el WebSocket con el orquestador esta abierto. */
bool transporte_conectado();

/** Envia una linea JSON al orquestador. */
bool transporte_enviar(const char* mensaje);

/**
 * Recibe un mensaje no bloqueante.
 * @param salida Buffer donde se copia la linea recibida.
 * @param max    Tamano del buffer.
 * @return true si se obtuvo una linea completa; false si no habia nada.
 */
bool transporte_recibir(char* salida, size_t max);

/** Reintenta la asociacion Wi-Fi con retroceso exponencial (RNF04). */
void transporte_reconectar();

#endif // ADAPTADOR_TRANSPORTE_H
