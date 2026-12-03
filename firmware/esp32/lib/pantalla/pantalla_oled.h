/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Adaptador de salida visual basado en SSD1306 (RF08, PR-07).
 */

#ifndef PANTALLA_OLED_H
#define PANTALLA_OLED_H

#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>

#include "puerto_pantalla.h"

class PantallaOled : public PuertoPantalla {
public:
  PantallaOled();

  bool iniciar() override;
  bool disponible() const override;
  void mostrar_letra(char letra) override;
  bool autoprueba() override;
  void mostrar_autodiagnostico(const ResultadoAutodiagnostico& resultado) override;

private:
  bool detectar_i2c();
  void dibujar_linea(uint8_t y, const char* texto);

  Adafruit_SSD1306 oled_;
  bool disponible_ = false;
  bool i2c_lista_ = false;
  bool letra_mostrada_ = false;
};

#endif // PANTALLA_OLED_H
