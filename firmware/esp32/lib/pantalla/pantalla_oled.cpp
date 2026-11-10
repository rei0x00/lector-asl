/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Implementacion del adaptador OLED. Si la pantalla no responde, el equipo
 * continua operando y solo se registra el diagnostico.
 */

#include "pantalla_oled.h"

#include "configuracion.h"

PantallaOled::PantallaOled()
    : oled_(configuracion::OLED_ANCHO, configuracion::OLED_ALTO, &Wire, -1) {}

bool PantallaOled::iniciar() {
  Wire.begin(configuracion::PIN_SDA, configuracion::PIN_SCL);
  Wire.setClock(configuracion::OLED_FRECUENCIA_I2C);

  disponible_ = oled_.begin(SSD1306_SWITCHCAPVCC, configuracion::OLED_DIRECCION);
  if (!disponible_) {
    Serial.println("[OLED] No detectada");
    return false;
  }

  oled_.clearDisplay();
  oled_.display();
  Serial.println("[OLED] Iniciada");
  return true;
}

bool PantallaOled::disponible() const {
  return disponible_;
}

void PantallaOled::mostrar_letra(char letra) {
  if (!disponible_) {
    return;
  }

  const int16_t ancho_texto = 6 * configuracion::OLED_TAMANO_TEXTO;
  const int16_t alto_texto = 8 * configuracion::OLED_TAMANO_TEXTO;

  oled_.clearDisplay();
  oled_.setTextSize(configuracion::OLED_TAMANO_TEXTO);
  oled_.setTextColor(SSD1306_WHITE);
  oled_.setTextWrap(false);
  oled_.setCursor((configuracion::OLED_ANCHO - ancho_texto) / 2,
                  (configuracion::OLED_ALTO - alto_texto) / 2);
  oled_.print(letra);
  oled_.display();
}
