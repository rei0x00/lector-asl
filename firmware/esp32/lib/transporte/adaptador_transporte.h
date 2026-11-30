/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 1.1
 *
 * Interfaz comun de transporte (RF07, docs/03_arquitectura.md).
 *
 * Hay dos implementaciones y se elige al compilar:
 *   - serial (por defecto): conector UART del devkit + orquestador/puente_serial.py.
 *     No depende de Wi-Fi; pensado para redes publicas o sin red.
 *   - Wi-Fi + WebSocket (ASL_TRANSPORTE_WS): el ESP32 se conecta a /ws.
 *
 * Las dos hablan el mismo contrato JSON v1.0, una linea por mensaje.
 */

#ifndef ADAPTADOR_TRANSPORTE_H
#define ADAPTADOR_TRANSPORTE_H

#include <Arduino.h>

/** Inicia el enlace (UART serial o Wi-Fi + WebSocket, segun el build). */
void transporte_iniciar();

/**
 * Bombea el transporte. Debe llamarse en cada iteracion del bucle principal:
 * en serial drena el UART y en WebSocket entrega los eventos por callback.
 */
void transporte_actualizar();

/** Indica si hay enlace con el orquestador (puente serial o Wi-Fi + WS). */
bool transporte_red_conectada();

/**
 * Direccion IP del enlace Wi-Fi.
 * @return Cadena con la IP o cadena vacia si no hay Wi-Fi (modo serial).
 */
const char* transporte_ip_red();

/** Indica si el enlace con el orquestador esta abierto y activo. */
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

/**
 * Reintenta la asociacion Wi-Fi con retroceso exponencial (RNF04).
 * En modo serial no hace nada: el puerto no se reconecta.
 */
void transporte_reconectar();

#endif // ADAPTADOR_TRANSPORTE_H
