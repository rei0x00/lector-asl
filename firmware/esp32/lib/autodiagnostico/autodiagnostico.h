/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3 / P4
 * Version: 1.0
 *
 * Autodiagnostico de hardware del arranque. Comprueba que la OLED, el audio,
 * el sistema de archivos y la red esten conectados cada vez que se enciende el
 * ESP32, deja diagnostico en el monitor serial y muestra un resumen en la
 * pantalla (RF08, PR-07).
 */

#ifndef AUTODIAGNOSTICO_H
#define AUTODIAGNOSTICO_H

#include <stddef.h>
#include <stdint.h>

class PuertoPantalla;
class PuertoAudio;

/** Estado de un componente verificado en el arranque. */
enum class EstadoComponente {
  PENDIENTE,  /**< Todavia no se ha comprobado. */
  OK,         /**< Comprobacion superada. */
  ADVERTENCIA,/**< Funciona de forma degradada (p. ej. faltan audios). */
  ERROR,      /**< El componente no respondio. */
};

/** Resultado acumulado del autodiagnostico. */
struct ResultadoAutodiagnostico {
  EstadoComponente oled = EstadoComponente::PENDIENTE;
  EstadoComponente audio = EstadoComponente::PENDIENTE;
  EstadoComponente sistema_archivos = EstadoComponente::PENDIENTE;
  EstadoComponente wifi = EstadoComponente::PENDIENTE;
  EstadoComponente enlace = EstadoComponente::PENDIENTE;
  uint8_t wav_validos = 0;    /**< Audios con cabecera valida en LittleFS. */
  uint8_t wav_esperados = 0;  /**< Audios que deberian estar en LittleFS. */
  char ip[16] = {};           /**< Direccion IP del enlace Wi-Fi, si la hay. */
};

/** Numero de componentes verificados en el arranque (sin red ni enlace). */
constexpr uint8_t AUTODIAGNOSTICO_COMPONENTES_LOCALES = 3;

/** Numero total de componentes que aparecen en el resumen. */
constexpr uint8_t AUTODIAGNOSTICO_COMPONENTES_TOTALES = 5;

/** Texto corto de un estado, para el monitor y la pantalla. */
const char* autodiagnostico_estado_texto(EstadoComponente estado);

/**
 * Arma una linea de resumen con la etiqueta y el estado.
 * @param destino Buffer donde se escribe la linea.
 * @param longitud Tamano del buffer.
 * @param etiqueta Nombre del componente (se alinea a 5 caracteres).
 * @param estado Estado del componente.
 */
void autodiagnostico_linea(char* destino, size_t longitud, const char* etiqueta,
                           EstadoComponente estado);

/** Cuenta los componentes locales (OLED, audio y LittleFS) en estado OK. */
uint8_t autodiagnostico_componentes_locales_ok(const ResultadoAutodiagnostico& resultado);

/** Cuenta todos los componentes del resumen que estan en estado OK. */
uint8_t autodiagnostico_componentes_ok(const ResultadoAutodiagnostico& resultado);

/** Indica si ningun componente quedo en estado de error o advertencia. */
bool autodiagnostico_sin_fallos(const ResultadoAutodiagnostico& resultado);

/**
 * Ejecuta las pruebas locales de hardware, informa por el monitor serial y
 * muestra el resumen en la pantalla. Ante un fallo solo registra la
 * advertencia: el equipo sigue operando con los componentes disponibles.
 */
void autodiagnostico_ejecutar(PuertoPantalla& pantalla, PuertoAudio& audio);

/**
 * Registra el resultado del enlace Wi-Fi. Actualiza el resumen en pantalla
 * mientras no se haya mostrado ninguna letra.
 */
void autodiagnostico_wifi(bool asociado, const char* ip);

/** Indica si el estado Wi-Fi aun no se ha reportado (evita trabajo por iteracion). */
bool autodiagnostico_wifi_pendiente();

/** Registra el estado del enlace WebSocket con el orquestador. */
void autodiagnostico_enlace(bool conectado);

#endif // AUTODIAGNOSTICO_H
