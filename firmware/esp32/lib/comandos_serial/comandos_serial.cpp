/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Implementacion de los comandos Serial de desarrollo:
 *   L:X    muestra y reproduce una letra del MVP
 *   LISTA  enumera los archivos cargados en LittleFS
 */

#include "comandos_serial.h"

#include <LittleFS.h>

#include <cctype>
#include <cstring>

#include "configuracion.h"
#include "protocolo.h"

#ifndef ASL_MODO_DESARROLLO
#define ASL_MODO_DESARROLLO 0
#endif

namespace {

#if ASL_MODO_DESARROLLO && !ASL_TRANSPORTE_ES_SERIAL

char linea[configuracion::SERIAL_MAX_LINEA];
size_t longitud = 0;
unsigned long ultimo_caracter_ms = 0;

/** Enumera el contenido de LittleFS para comprobar los audios cargados. */
void listar_archivos() {
  if (!LittleFS.begin(false)) {
    Serial.println("[SERIAL] LittleFS no montado");
    return;
  }

  File raiz = LittleFS.open("/");
  if (!raiz) {
    Serial.println("[SERIAL] No se pudo abrir la raiz de LittleFS");
    return;
  }

  Serial.println("[SERIAL] Archivos en LittleFS:");
  File archivo = raiz.openNextFile();
  while (archivo) {
    Serial.printf("  %s (%u bytes)\n", archivo.name(), static_cast<unsigned>(archivo.size()));
    archivo = raiz.openNextFile();
  }
  raiz.close();
}

/** Valida y ejecuta una linea ya recibida. */
void procesar_linea(char* texto, ManejadorLetra al_recibir_letra) {
  char* inicio = texto;
  while (*inicio == ' ' || *inicio == '\t') {
    ++inicio;
  }

  char* fin = inicio + strlen(inicio);
  while (fin > inicio && (fin[-1] == ' ' || fin[-1] == '\t')) {
    --fin;
  }
  *fin = '\0';

  if (*inicio == '\0') {
    return;
  }

  for (char* p = inicio; *p != '\0'; ++p) {
    *p = static_cast<char>(toupper(static_cast<unsigned char>(*p)));
  }

  if (strncmp(inicio, "L:", 2) == 0) {
    char* letra = inicio + 2;
    while (*letra == ' ' || *letra == '\t') {
      ++letra;
    }

    char* fin_letra = letra;
    while (*fin_letra != '\0' && *fin_letra != ' ' && *fin_letra != '\t') {
      ++fin_letra;
    }
    const bool hay_resto = *fin_letra != '\0';
    *fin_letra = '\0';

    if (letra[0] == '\0' || letra[1] != '\0' || hay_resto) {
      Serial.println("[ERROR] Usa exactamente una letra: L:A ... L:Z");
      return;
    }

    const char candidata[2] = {letra[0], '\0'};
    if (!protocolo_letra_valida(candidata)) {
      Serial.printf("[ERROR] Letra %c fuera del MVP (BCDFIKLOWY)\n", letra[0]);
      return;
    }

    if (al_recibir_letra != nullptr) {
      al_recibir_letra(letra[0]);
    }
    Serial.printf("[OK] Letra %c\n", letra[0]);
    return;
  }

  if (strcmp(inicio, "LISTA") == 0) {
    listar_archivos();
    return;
  }

  Serial.println("[ERROR] Comando invalido. Usa L:A ... L:Z (o LISTA)");
}

#endif // ASL_MODO_DESARROLLO && !ASL_TRANSPORTE_ES_SERIAL

} // namespace

void comandos_serial_iniciar() {
#if ASL_MODO_DESARROLLO && !ASL_TRANSPORTE_ES_SERIAL
  longitud = 0;
  ultimo_caracter_ms = 0;
  Serial.println("[SERIAL] Comandos de desarrollo habilitados (L:X, LISTA)");
#endif
}

void comandos_serial_actualizar(ManejadorLetra al_recibir_letra) {
#if ASL_MODO_DESARROLLO && !ASL_TRANSPORTE_ES_SERIAL
  const unsigned long ahora = millis();

  while (Serial.available() > 0) {
    const char caracter = static_cast<char>(Serial.read());
    if (caracter == '\r') {
      continue;
    }

    if (caracter == '\n') {
      if (longitud > 0) {
        linea[longitud] = '\0';
        procesar_linea(linea, al_recibir_letra);
        longitud = 0;
      }
      ultimo_caracter_ms = ahora;
      continue;
    }

    if (longitud + 1 < sizeof(linea)) {
      linea[longitud++] = caracter;
    } else {
      longitud = 0;
      Serial.println("[ERROR] Comando demasiado largo");
    }
    ultimo_caracter_ms = ahora;
  }

  if (longitud > 0 && (ahora - ultimo_caracter_ms) > configuracion::SERIAL_TIMEOUT_MS) {
    longitud = 0;
    Serial.println("[ERROR] Comando incompleto");
  }
#else
  (void)al_recibir_letra;
#endif
}
