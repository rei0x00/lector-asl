/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Parametros fisicos y de tiempo compartidos por los adaptadores. Centralizarlos
 * evita numeros magicos dispersos y facilita el montaje final (RF08, PR-07).
 */

#ifndef CONFIGURACION_H
#define CONFIGURACION_H

#include <Arduino.h>

namespace configuracion {

// ---------- OLED SSD1306 ----------
constexpr uint8_t PIN_SDA = 8;
constexpr uint8_t PIN_SCL = 9;
constexpr uint8_t OLED_DIRECCION = 0x3C;
constexpr uint8_t OLED_ANCHO = 128;
constexpr uint8_t OLED_ALTO = 64;
constexpr uint8_t OLED_TAMANO_TEXTO = 6;
constexpr uint32_t OLED_FRECUENCIA_I2C = 100000;

// ---------- I2S / MAX98357A ----------
constexpr int PIN_I2S_BCLK = 5;
constexpr int PIN_I2S_LRC = 6;
constexpr int PIN_I2S_DIN = 7;
constexpr uint32_t AUDIO_FRECUENCIA = 16000;
constexpr float AUDIO_VOLUMEN = 1.0f;
constexpr int16_t AUDIO_AMPLITUD_TONO = 5000;
constexpr size_t AUDIO_MUESTRAS_POR_BLOQUE = 256;
constexpr int AUDIO_DURACION_TONO_MS = 350;
constexpr int AUDIO_SILENCIO_TONO_MS = 100;
constexpr int AUDIO_SILENCIO_FINAL_MS = 150;
constexpr uint32_t AUDIO_RAMPA_MUESTRAS = AUDIO_FRECUENCIA / 100;

// ---------- Cola de audio ----------
constexpr size_t COLA_AUDIO_CAPACIDAD = 10;
constexpr uint32_t COLA_AUDIO_PILA_BYTES = 8192;
constexpr uint32_t COLA_AUDIO_PRIORIDAD = 1;

// ---------- Comandos seriales de desarrollo ----------
constexpr size_t SERIAL_MAX_LINEA = 64;
constexpr uint32_t SERIAL_TIMEOUT_MS = 1000;

} // namespace configuracion

#endif // CONFIGURACION_H
