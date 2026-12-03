# Módulo de visión (P1) – cómo usarlo

Convierte los 21 puntos de una mano (MediaPipe) en una letra ASL y decide cuándo
una letra ya se puede considerar "escrita". Son dos piezas independientes:

| Pieza | Archivo | Qué hace |
|---|---|---|
| Reconocedor | `reconocedor_asl.py` | 21 puntos → `(letra, confianza)` por fotograma |
| Filtro | `filtroEstabilidad.py` | `(letra, confianza)` por fotograma → letra aceptada, una sola vez |

Ninguna de las dos abre la cámara ni usa MediaPipe: reciben datos ya extraídos.
Limitaciones medidas y su evidencia: ver el *Informe de limitaciones* (Drive).

## Archivos que necesita

- `mlp_asl.onnx` y `mlp_classes.json` (modelo y diccionario de clases).
- Paquetes: `onnxruntime`, `numpy` (las versiones fijas están en `requirements.txt`).
- `models/hand_landmarker.task` solo si se extraen los puntos con MediaPipe en Python
  (los scripts de prueba). Si los puntos vienen de la web, no hace falta.

Letras soportadas (10): **B C D F I K L O W Y**. J y Z (con movimiento) quedan fuera.

## Reconocedor

```python
from reconocedor_asl import ReconocedorASL

r = ReconocedorASL()          # busca mlp_asl.onnx y mlp_classes.json en la carpeta ACTUAL
letra, conf = r.predecir(puntos, mano="derecha")
```

**Ojo con las rutas.** Los valores por defecto son relativos a donde se ejecuta Python,
no a donde está el archivo. Desde el orquestador conviene pasarlos explícitos:

```python
r = ReconocedorASL(ruta_onnx="models/mlp_asl.onnx", ruta_clases="models/mlp_classes.json")
```

**Entrada (`puntos`)**: 21 puntos con `(x, y, z)` **crudos** de MediaPipe, es decir,
tal cual salen (x e y normalizados al tamaño de la imagen). Acepta lista de 21 tuplas,
arreglo de forma (21, 3) o lista plana de 63 valores. **No normalizar antes**: la clase
resta la muñeca y divide entre la distancia punto 0–9 por dentro.

**Salida**: `(letra, confianza)`.
- `letra` es siempre una de las 10 (nunca `None`). Con cualquier mano, aunque no sea una
  seña, devuelve alguna letra. Por eso hace falta el filtro.
- `confianza` va de 0 a 1 y es un softmax **solo sobre las 10 letras**, así que es más
  optimista que la del modelo de 36 clases. Una letra equivocada puede llegar a 0.99.

**Parámetro `mano`**: solo `"derecha"` (por defecto) o `"izquierda"`. La clase no detecta
la mano: hay que decirle cuál es. Cualquier otro valor (incluso `"Izquierda"` con
mayúscula) se trata en silencio como derecha. La izquierda se voltea en x antes de
clasificar. Solo la derecha está validada en serio; la izquierda tiene una sola sesión
de prueba (89.3 %).

**Regla de la D**: el modelo confunde D con L. Si predice L y la distancia entre los
puntos 4 y 12 (normalizados) es menor que `UMBRAL_D = 0.40`, devuelve `"D"`. La
confianza que acompaña a esa D es la que tenía L (no se recalcula). El margen alrededor
del umbral es chico (D: 0.10–0.38, L: 0.41–1.05, con una persona).

### Trampa de integración con la web

Las pruebas se hicieron con el fotograma de OpenCV **sin voltear**. Si la página muestra
o procesa el video en modo espejo (selfie), los puntos pueden llegar con x invertida y una
mano derecha parecería izquierda. Antes de integrar, hacer una prueba con la mano derecha
en la web: si falla de forma parecida a la mano izquierda sin espejo (≈ 50 %), hay que
enviar x sin voltear o llamar con `mano="izquierda"` para compensar. Tampoco fiarse sin probar de la
etiqueta de lateralidad de MediaPipe: puede venir invertida según si la imagen se envía
en espejo o no.

## Filtro de estabilidad

```python
from filtroEstabilidad import FiltroEstabilidad

filtro = FiltroEstabilidad(segundos_min=1.0, umbral_confianza=0.8)   # valores usados en las pruebas

# en cada fotograma:
if hay_mano:
    letra, conf = r.predecir(puntos, mano)
    aceptada = filtro.actualizar(letra, conf)
else:
    aceptada = filtro.actualizar(None)      # IMPORTANTE: avisar cuando no hay mano
if aceptada:
    enviar_al_esp32(aceptada)               # llega una sola vez por letra

barra = filtro.progreso()                   # 0.0 a 1.0, para dibujar una barra de carga
en_pantalla = filtro.letra_actual           # letra aceptada que se sigue sosteniendo, o None
```

`letra_actual` sirve para mostrar la letra en pantalla sin repetir la lógica del filtro:
vale la letra aceptada mientras se siga sosteniendo (un parpadeo perdonado no la borra) y
vuelve a `None` con un cambio real de letra, confianza baja sostenida o al bajar la mano.

Reglas (parámetros del constructor):

| Parámetro | Valor | Efecto |
|---|---|---|
| `segundos_min` | 1.0 | La misma letra debe sostenerse este tiempo |
| `n_frames` | 5 | Y al menos 5 fotogramas buenos (por si los FPS son bajos) |
| `umbral_confianza` | 0.8 | Por debajo, el fotograma cuenta como malo. El 0.8 viene del requisito del proyecto, no se calculó |
| `tolerancia_frames` | 3 | Fotogramas malos que se perdonan por racha |
| `n_sin_mano` | 5 | Fotogramas seguidos sin mano para poder repetir la misma letra |
| `segundos_pausa` | `None` | Si pasa más que esto entre dos llamadas, se reinicia como si la mano hubiera salido. Desactivado por defecto; se recomienda `0.5` en el orquestador |

Puntos que importan al integrar:
- **Un filtro por usuario/conexión.** Guarda estado; no compartirlo entre sesiones.
- **Hay que llamar `actualizar(None)` cuando no hay mano.** Si el navegador deja de
  enviar mensajes cuando no detecta la mano y el orquestador no lo traduce a
  `actualizar(None)`, la misma letra nunca se puede repetir (por ejemplo la doble L).
  Como respaldo, si ese aviso se puede perder (la pestaña se pausa, un envío falla),
  activar `segundos_pausa=0.5`.
- **`actualizar(None)` significa solo «no hay mano».** Si la mano sí está pero no hay
  letra válida en ese fotograma (por ejemplo, el reconocedor lanzó una excepción), no
  pasar `None`: pasar la letra anterior o cualquier texto con `confianza=0.0`, para que
  cuente como fotograma malo. Con `None`, 5 fallas seguidas rearman la repetición y la
  misma letra se vuelve a enviar sin que la mano se haya bajado.
- **El tiempo es el de llegada.** Por defecto usa `time.monotonic()` en el momento de
  la llamada. Si los fotogramas llegan por WebSocket en ráfagas, la medición de 1.0 s
  se distorsiona; pasar `ahora=` con la marca de captura si se tiene.
- La latencia mínima de una letra es `segundos_min` (≈ 1 s) más la red. El requisito es
  ≤ 1.5 s, así que queda poco margen.
- Prueba del filtro sin cámara: `python filtroEstabilidad.py` (16 pruebas automáticas).

## Scripts de prueba (se ejecutan desde la carpeta `models/`)

| Script | Para qué | Uso |
|---|---|---|
| `3_prueba_envivo.py` | Demo en vivo con cámara, reconocedor + filtro | `python 3_prueba_envivo.py` · `m` cambia de mano · `q` sale |
| `4_evaluar.py` | Registrar predicciones contra la letra real y guardar un CSV en `resultados/` | `python 4_evaluar.py --persona mau --condicion dia --mano derecha` · teclas `b c d f i k l o w y` eligen la letra · espacio pausa · `q` termina y muestra el resumen |
| `5_reevaluar.py` | Reclasificar un CSV sin cámara (original, espejo, sin z) | `python 5_reevaluar.py resultados/<archivo>.csv` |

`4_evaluar.py` guarda 30 muestras por letra, a lo mucho 4 por segundo, y el nombre
del CSV es `persona_condicion_mano_fecha.csv`. Solo guarda cuando MediaPipe detecta la
mano, así que los fotogramas donde no la detecta no aparecen en el CSV.

## Para P2: cambios pendientes en la integración

Resultado de la revisión del PR `feature/p2-web-orquestador` (2026-10-27). No bloquean
ese PR; van en un PR de seguimiento desde develop.

Usar lo nuevo del filtro (en `orquestador/adaptador_p1.py`):
1. **`letra_actual`**: tomar de aquí la letra que se muestra y quitar `_mostrada` y
   `_distintos`. Así deja de haber dos lógicas de tolerancia que pueden no coincidir, y la
   letra deja de mostrarse "estable" cuando la confianza se queda baja.
2. **`segundos_pausa=0.5`** al crear el filtro: es el respaldo que tenía el filtro
   provisional por si nunca llega el aviso de «sin mano» (la pestaña se pausa, el fetch
   pasa de 1 s). Sin esto, tras una pausa la doble letra no se envía.
3. **No pasar `None` cuando hay mano**: si el reconocedor falla o da una letra inválida,
   llamar `actualizar(letra, 0.0)` en vez de `actualizar(None)`. Con `None`, 5 fallas
   seguidas rearman la repetición y la letra llega duplicada al ESP32.
4. Al usar `filtro.reiniciar()` directamente, la rama de respaldo de `reiniciar()` (el
   bucle con `_n_sin_mano`) ya no hace falta.

Considerar también:
5. **Cargar el modelo al arrancar** (`_obtener_modelo` al importar o en `crear_app`): hoy,
   si falta `mlp_asl.onnx`, el error aparece hasta el primer fotograma, `/api/status`
   dice `adaptador_p1` y se registra una traza por fotograma.
6. **`web/app.js`, `bucle()`**: envolver `detectForVideo` en try/catch y seguir con
   `requestAnimationFrame`; si no, una falla de MediaPipe (p. ej. se pierde la GPU) detiene
   la detección sin avisar.
7. **`app.py`, envío al ESP32**: ponerle límite de tiempo (`asyncio.wait_for`) o mandarlo
   con `asyncio.create_task`, para que un ESP32 lento no haga que la web cancele la
   solicitud. Coordinar con P4.
8. **`app.py`**: proteger `filtro.actualizar` con el mismo try/except que el reconocedor.
9. **`web/app.js`, `descargar()`**: usar hora local en el nombre del archivo
   (`toISOString()` está en UTC).

## Pendiente

- Medir latencia (≤ 1.5 s) y FPS (≥ 15) con el orquestador integrado.
- Interfaz de usuario (estado en pantalla).

## Atribución

Modelo `nocontextdoruk/asl-landmark-mlp` (Doruk Doğular), licencia **CC BY-NC 4.0**
(uso no comercial, citar). Entrenado con el dataset ASL-HG (Pranto et al., 2026,
*Data in Brief*), que pertenece a sus autores y se cita por separado.
