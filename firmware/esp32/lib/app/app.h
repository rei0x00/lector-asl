/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P4
 * Version: 0.1
 *
 * Capa de aplicacion. Concentra el arranque y el bucle de trabajo para que
 * src/main.cpp permanezca minimo (solo setup() y loop()).
 */

#ifndef APP_H
#define APP_H

/** Inicia el transporte y el estado de la aplicacion. */
void app_iniciar();

/** Ejecuta una iteracion del bucle principal (no bloqueante). */
void app_actualizar();

#endif // APP_H
