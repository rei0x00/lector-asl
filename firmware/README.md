# Módulo IoT y Firmware

## 1. Descripción

Este módulo forma parte del proyecto académico de un sistema lector de dactilología en American Sign Language (ASL).

Su función es desarrollar el firmware para el microcontrolador ESP32-S3 y permitir la comunicación con los demás componentes del sistema.

## 2. Responsabilidades

- Configuración e inicialización del ESP32-S3.
- Comunicación serial para pruebas y diagnóstico.
- Integración de una pantalla OLED.
- Gestión de solicitudes de audio.
- Desarrollo del cliente WebSocket.
- Detección de desconexiones y reconexión automática.
- Validación de mensajes JSON.

## 3. Estructura actual

- `asl_iot_sprint1/`: contiene el programa inicial del firmware.
- `asl_iot_sprint1/asl_iot_sprint1.ino`: archivo principal de Arduino.
- `asl_iot_sprint3/`: voz de 10 letras por I2S leyendo WAV desde LittleFS (`data/` se sube con el plugin LittleFS).
- `asl_iot_sprint3_embebido/`: misma voz con los audios dentro del firmware (`audio_data.h`), sin LittleFS.
- `herramientas/generar_voces.py`: genera los WAV de `asl_iot_sprint3/data/` (gTTS + ffmpeg).
- `herramientas/generar_header.py`: convierte esos WAV en `asl_iot_sprint3_embebido/audio_data.h`. Ejecutar de nuevo si cambian los WAV.

## 4. Estado del Sprint 1

- [x] Preparación del entorno Arduino IDE.
- [x] Instalación del soporte para ESP32.
- [x] Desarrollo del programa inicial.
- [x] Compilación inicial correcta en Arduino IDE.
- [x] Publicación del código en la rama de trabajo P3.
- [ ] Confirmación del modelo definitivo de ESP32-S3.
- [ ] Prueba del programa en el hardware físico.
- [ ] Integración de la pantalla OLED.
- [ ] Implementación y prueba del sistema de audio.
- [ ] Cliente WebSocket y mecanismo de reconexión.
- [ ] Validación de mensajes JSON.
- [ ] Pruebas de integración.

## 5. Configuración

El desarrollo inicial se realiza con Arduino IDE y C++.

El modelo definitivo de la placa, los periféricos y las bibliotecas necesarias están pendientes de confirmación.

## 6. Evidencias

Los resultados de las pruebas físicas y de comunicación se documentarán cuando el hardware esté disponible.

## 7. Versión

Firmware inicial: v0.1.
