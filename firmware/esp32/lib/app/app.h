/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Capa de aplicacion. Concentra el arranque y el bucle de trabajo para que
 * src/main.cpp permanezca minimo (solo setup() y loop()).
 */

#ifndef APP_H
#define APP_H

class PuertoPantalla;
class PuertoAudio;

/**
 * Inicia el transporte, las salidas fisicas y la cola de audio.
 * @param pantalla Adaptador de salida visual (OLED).
 * @param audio    Adaptador de salida de audio (I2S).
 */
void app_iniciar(PuertoPantalla& pantalla, PuertoAudio& audio);

/** Ejecuta una iteracion del bucle principal (no bloqueante). */
void app_actualizar();

#endif // APP_H
