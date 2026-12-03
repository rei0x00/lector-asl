/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Implementacion del autodiagnostico de hardware del arranque.
 */

#include "autodiagnostico.h"

#include <Arduino.h>

#include <cstdio>

#include "configuracion.h"
#include "puerto_audio.h"
#include "puerto_pantalla.h"

namespace {

/** Estado acumulado del autodiagnostico. */
ResultadoAutodiagnostico resultado;

/** Pantalla donde se refleja el resumen; nula hasta el arranque. */
PuertoPantalla* pantalla_actual = nullptr;

/** Evita repetir el aviso de Wi-Fi o de enlace en cada iteracion del bucle. */
bool wifi_reportado = false;
bool enlace_reportado = false;

/** Registra una linea de diagnostico en el monitor serial. */
void registrar(const char* mensaje) {
  Serial.printf("[POST] %s\n", mensaje);
}

/** Imprime el estado de un componente con su etiqueta. */
void registrar_componente(const char* etiqueta, EstadoComponente estado) {
  char linea[32];
  autodiagnostico_linea(linea, sizeof(linea), etiqueta, estado);
  Serial.printf("[POST] %s\n", linea);
}

/** Refleja el resultado acumulado en la pantalla. */
void refrescar_pantalla() {
  if (pantalla_actual != nullptr) {
    pantalla_actual->mostrar_autodiagnostico(resultado);
  }
}

} // namespace

const char* autodiagnostico_estado_texto(EstadoComponente estado) {
  switch (estado) {
  case EstadoComponente::OK:
    return "OK";
  case EstadoComponente::ADVERTENCIA:
    return "AVISO";
  case EstadoComponente::ERROR:
    return "ERROR";
  case EstadoComponente::PENDIENTE:
  default:
    return "...";
  }
}

void autodiagnostico_linea(char* destino, size_t longitud, const char* etiqueta,
                           EstadoComponente estado) {
  if (destino == nullptr || longitud == 0) {
    return;
  }
  if (etiqueta == nullptr) {
    etiqueta = "";
  }
  snprintf(destino, longitud, "%-5s %s", etiqueta, autodiagnostico_estado_texto(estado));
}

uint8_t autodiagnostico_componentes_locales_ok(const ResultadoAutodiagnostico& diagnostico) {
  uint8_t total = 0;
  if (diagnostico.oled == EstadoComponente::OK) {
    ++total;
  }
  if (diagnostico.audio == EstadoComponente::OK) {
    ++total;
  }
  if (diagnostico.sistema_archivos == EstadoComponente::OK) {
    ++total;
  }
  return total;
}

uint8_t autodiagnostico_componentes_ok(const ResultadoAutodiagnostico& diagnostico) {
  uint8_t total = autodiagnostico_componentes_locales_ok(diagnostico);
  if (diagnostico.wifi == EstadoComponente::OK) {
    ++total;
  }
  if (diagnostico.enlace == EstadoComponente::OK) {
    ++total;
  }
  return total;
}

bool autodiagnostico_sin_fallos(const ResultadoAutodiagnostico& diagnostico) {
  const EstadoComponente estados[] = {diagnostico.oled, diagnostico.audio,
                                      diagnostico.sistema_archivos, diagnostico.wifi,
                                      diagnostico.enlace};
  for (const EstadoComponente estado : estados) {
    if (estado == EstadoComponente::ERROR || estado == EstadoComponente::ADVERTENCIA) {
      return false;
    }
  }
  return true;
}

void autodiagnostico_ejecutar(PuertoPantalla& pantalla, PuertoAudio& audio) {
  pantalla_actual = &pantalla;
  wifi_reportado = false;
  enlace_reportado = false;
  resultado = ResultadoAutodiagnostico{};

  registrar("Autodiagnostico de hardware iniciado");

  resultado.oled = pantalla.autoprueba() ? EstadoComponente::OK : EstadoComponente::ERROR;
  registrar_componente("OLED", resultado.oled);

  const bool audio_operativo = audio.autoprueba();
  // El MAX98357A no devuelve estado: si el I2S arranca solo se puede afirmar
  // que se enviaron las muestras, no que la bocina suene. Se reporta AVISO
  // para no dar un OK falso.
  resultado.audio = audio_operativo ? EstadoComponente::ADVERTENCIA : EstadoComponente::ERROR;
  registrar_componente("AUDIO", resultado.audio);

  resultado.wav_esperados = audio.audios_esperados();
  resultado.wav_validos = audio.audios_validos();

  if (resultado.wav_esperados == 0) {
    resultado.sistema_archivos = EstadoComponente::ERROR;
  } else if (resultado.wav_validos == resultado.wav_esperados) {
    resultado.sistema_archivos = EstadoComponente::OK;
  } else if (resultado.wav_validos > 0) {
    resultado.sistema_archivos = EstadoComponente::ADVERTENCIA;
  } else {
    resultado.sistema_archivos = EstadoComponente::ERROR;
  }

  char detalle[48];
  snprintf(detalle, sizeof(detalle), "FS %u/%u WAV validos", resultado.wav_validos,
           resultado.wav_esperados);
  registrar(detalle);
  registrar_componente("FS", resultado.sistema_archivos);

  const uint8_t locales_ok = autodiagnostico_componentes_locales_ok(resultado);
  snprintf(detalle, sizeof(detalle), "AUTOTEST hardware %u/%u (AUDIO sin retorno)", locales_ok,
           AUTODIAGNOSTICO_COMPONENTES_LOCALES);
  registrar(detalle);

  refrescar_pantalla();
}

void autodiagnostico_wifi(bool asociado, const char* ip) {
  if (!asociado || wifi_reportado) {
    return;
  }
  wifi_reportado = true;
  resultado.wifi = EstadoComponente::OK;

  if (ip != nullptr) {
    snprintf(resultado.ip, sizeof(resultado.ip), "%s", ip);
  }

  char detalle[48];
  if (resultado.ip[0] != '\0') {
    snprintf(detalle, sizeof(detalle), "%s OK (%s)", configuracion::ETIQUETA_RED, resultado.ip);
  } else {
    snprintf(detalle, sizeof(detalle), "%s OK", configuracion::ETIQUETA_RED);
  }
  registrar(detalle);

  refrescar_pantalla();
}

bool autodiagnostico_wifi_pendiente() {
  return !wifi_reportado;
}

void autodiagnostico_enlace(bool conectado) {
  if (!conectado || enlace_reportado) {
    return;
  }
  enlace_reportado = true;
  resultado.enlace = EstadoComponente::OK;
  registrar("ENLACE OK");
  refrescar_pantalla();
}
