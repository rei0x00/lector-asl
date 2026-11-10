/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Adaptador de entrada por Serial para desarrollo. RF07 reserva el serial para
 * diagnostico y pruebas locales; por eso solo se compila en el entorno -dev.
 */

#ifndef COMANDOS_SERIAL_H
#define COMANDOS_SERIAL_H

/** Callback que la aplicacion entrega para procesar una letra valida. */
using ManejadorLetra = void (*)(char letra);

/** Prepara el adaptador de comandos de desarrollo. */
void comandos_serial_iniciar();

/** Lee y procesa comandos de forma no bloqueante. */
void comandos_serial_actualizar(ManejadorLetra al_recibir_letra);

#endif // COMANDOS_SERIAL_H
