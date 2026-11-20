# Web (P2) · Lector de dactilología ASL

Interfaz estática (JavaScript + MediaPipe) que envía los 21 puntos clave al
orquestador. **Nunca transmite imágenes**, solo coordenadas.

## Cómo abrirla

### Recomendado: la sirve el orquestador

```bash
cd orquestador
.venv/bin/python app.py
```

Abrir **http://localhost:8000**. No hace falta configurar nada.

### Con `npx serve` o Live Server

```bash
cd web
npx serve .          # p. ej. http://localhost:3000
```

El orquestador acepta peticiones desde cualquier origen mientras
`WEB_ORIGINES` esté vacío (valor por defecto), así que no hay que tocar el
`.env`. La web deduce que el backend está en `http://localhost:8000` y descarga
su configuración de `GET /api/config`.

Si el orquestador corre en **otra IP**, añade en el `.env` de la raíz:

```env
WEB_API_BASE=http://192.168.1.50:8000
```

Para restringir los orígenes permitidos:

```env
WEB_ORIGINES=http://localhost:3000,http://localhost:5500
```

Tras cambiar el `.env`, reinicia el orquestador.

## No funciona con `file://`

Abrir `index.html` con doble clic no funciona: el navegador bloquea los módulos
ES (`<script type="module">`) y los `fetch` cuando la página se carga desde
`file://`. Usa siempre un servidor HTTP.

## Qué hace al cargar

- Consulta `GET /api/status` inmediatamente (sin esperar a pulsar «Iniciar cámara») para mostrar el estado del orquestador y del ESP32.
- Obtiene sus URLs y tiempos de `GET /config.js` (mismo origen) o `GET /api/config` (otro origen), alimentados por el `.env`.
- Al pulsar «Iniciar cámara», carga MediaPipe desde el CDN y empieza a enviar puntos a `POST /api/landmarks`.

Si la insignia «Orquestador» dice *desconectado*, el mensaje de error muestra la
URL exacta que falló; revisa la consola del navegador para ver el motivo.

## Pruebas

```bash
node --test pruebas.mjs
```
