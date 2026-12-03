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

#include <cstdio>

#include "autodiagnostico.h"
#include "configuracion.h"

namespace {

/** Alto en pixeles de una linea de texto del resumen. */
constexpr uint8_t ALTO_LINEA = 8;

/** Y de la primera linea de estado del resumen. */
constexpr uint8_t Y_PRIMERA_LINEA = 20;

} // namespace

PantallaOled::PantallaOled()
    : oled_(configuracion::OLED_ANCHO, configuracion::OLED_ALTO, &Wire, -1) {}

bool PantallaOled::iniciar() {
  Wire.begin(configuracion::PIN_SDA, configuracion::PIN_SCL);
  Wire.setClock(configuracion::OLED_FRECUENCIA_I2C);
  i2c_lista_ = true;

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

bool PantallaOled::detectar_i2c() {
  if (!i2c_lista_) {
    Wire.begin(configuracion::PIN_SDA, configuracion::PIN_SCL);
    Wire.setClock(configuracion::OLED_FRECUENCIA_I2C);
    i2c_lista_ = true;
  }

  Wire.beginTransmission(configuracion::OLED_DIRECCION);
  return Wire.endTransmission() == 0;
}

bool PantallaOled::autoprueba() {
  const bool conectada = detectar_i2c();
  Serial.printf("[OLED] I2C 0x%02X: %s\n", configuracion::OLED_DIRECCION,
                conectada ? "OK" : "ERROR");

  if (!conectada || !disponible_) {
    return false;
  }

  oled_.clearDisplay();
  oled_.drawRect(0, 0, configuracion::OLED_ANCHO - 1, configuracion::OLED_ALTO - 1,
                 SSD1306_WHITE);
  oled_.drawLine(0, 0, configuracion::OLED_ANCHO - 1, configuracion::OLED_ALTO - 1,
                 SSD1306_WHITE);
  oled_.setTextSize(2);
  oled_.setTextColor(SSD1306_WHITE);
  oled_.setTextWrap(false);
  oled_.setCursor(22, 24);
  oled_.print("TEST");
  oled_.display();
  delay(300);
  return true;
}

void PantallaOled::dibujar_linea(uint8_t y, const char* texto) {
  oled_.setTextSize(1);
  oled_.setTextColor(SSD1306_WHITE);
  oled_.setCursor(2, y);
  oled_.print(texto);
}

void PantallaOled::mostrar_autodiagnostico(const ResultadoAutodiagnostico& resultado) {
  // Una vez mostrada una letra, el resumen ya no debe pisar la pantalla.
  if (letra_mostrada_ || !disponible_) {
    return;
  }

  oled_.clearDisplay();
  oled_.setTextWrap(false);
  oled_.setTextSize(2);
  oled_.setTextColor(SSD1306_WHITE);
  oled_.setCursor(4, 0);
  oled_.print("AUTODIAG");

  char linea[32];
  autodiagnostico_linea(linea, sizeof(linea), "OLED", resultado.oled);
  dibujar_linea(Y_PRIMERA_LINEA, linea);

  autodiagnostico_linea(linea, sizeof(linea), "AUDIO", resultado.audio);
  dibujar_linea(Y_PRIMERA_LINEA + ALTO_LINEA, linea);

  if (resultado.sistema_archivos == EstadoComponente::ADVERTENCIA) {
    snprintf(linea, sizeof(linea), "FS    %u/%u AVISO", resultado.wav_validos,
             resultado.wav_esperados);
  } else if (resultado.sistema_archivos == EstadoComponente::ERROR) {
    snprintf(linea, sizeof(linea), "FS    ERROR");
  } else {
    snprintf(linea, sizeof(linea), "FS    %u/%u", resultado.wav_validos, resultado.wav_esperados);
  }
  dibujar_linea(Y_PRIMERA_LINEA + ALTO_LINEA * 2, linea);

  if (resultado.wifi == EstadoComponente::OK && resultado.ip[0] != '\0') {
    snprintf(linea, sizeof(linea), "%-5s %s", configuracion::ETIQUETA_RED, resultado.ip);
  } else {
    autodiagnostico_linea(linea, sizeof(linea), configuracion::ETIQUETA_RED, resultado.wifi);
  }
  dibujar_linea(Y_PRIMERA_LINEA + ALTO_LINEA * 3, linea);

  autodiagnostico_linea(linea, sizeof(linea), "ENLACE", resultado.enlace);
  dibujar_linea(Y_PRIMERA_LINEA + ALTO_LINEA * 4, linea);

  oled_.display();
}

void PantallaOled::mostrar_letra(char letra) {
  if (!disponible_) {
    return;
  }
  letra_mostrada_ = true;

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
