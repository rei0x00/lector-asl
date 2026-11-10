/*
 * Proyecto: Lector de dactilologia ASL
 * Modulo: IoT y firmware
 * Integrante: P3
 * Version: 1.0
 *
 * Implementacion de la cola FreeRTOS y la tarea de audio.
 */

#include "cola_audio.h"

#include <Arduino.h>

#include "configuracion.h"

namespace {

QueueHandle_t cola = nullptr;
PuertoAudio* reproductor = nullptr;

void tarea_audio(void*) {
  char letra = '\0';
  for (;;) {
    if (xQueueReceive(cola, &letra, portMAX_DELAY) != pdTRUE) {
      continue;
    }

    if (reproductor == nullptr || !reproductor->disponible()) {
      vTaskDelay(pdMS_TO_TICKS(100));
      continue;
    }

    Serial.printf("[AUDIO] Reproduciendo: %c\n", letra);
    if (!reproductor->reproducir_letra(letra)) {
      Serial.printf("[AUDIO] No se pudo reproducir %c\n", letra);
    }
  }
}

} // namespace

bool cola_audio_iniciar(PuertoAudio& audio) {
  reproductor = &audio;

  if (cola != nullptr) {
    return true;
  }

  cola = xQueueCreate(configuracion::COLA_AUDIO_CAPACIDAD, sizeof(char));
  if (cola == nullptr) {
    Serial.println("[AUDIO] No se pudo crear la cola");
    return false;
  }

  const BaseType_t creada = xTaskCreate(tarea_audio, "audio", configuracion::COLA_AUDIO_PILA_BYTES,
                                        nullptr, configuracion::COLA_AUDIO_PRIORIDAD, nullptr);
  if (creada != pdPASS) {
    Serial.println("[AUDIO] No se pudo crear la tarea");
    vQueueDelete(cola);
    cola = nullptr;
    return false;
  }
  return true;
}

bool cola_audio_encolar(char letra) {
  if (cola == nullptr) {
    return false;
  }

  if (xQueueSend(cola, &letra, 0) != pdTRUE) {
    Serial.printf("[AUDIO] Cola llena; se descarta %c\n", letra);
    return false;
  }
  return true;
}
