/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Cola de reproduccion de audio. Desacopla la recepcion de letras del tiempo
 * de reproduccion para que la OLED y el enlace WebSocket no se bloqueen
 * (RNF02, RF08).
 */

#ifndef COLA_AUDIO_H
#define COLA_AUDIO_H

#include "puerto_audio.h"

/** Crea la cola y la tarea que consume las letras. */
bool cola_audio_iniciar(PuertoAudio& audio);

/** Encola una letra sin bloquear. Devuelve false si la cola esta llena. */
bool cola_audio_encolar(char letra);

#endif // COLA_AUDIO_H
