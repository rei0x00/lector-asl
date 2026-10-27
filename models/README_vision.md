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
```

Reglas (parámetros del constructor):

| Parámetro | Valor | Efecto |
|---|---|---|
| `segundos_min` | 1.0 | La misma letra debe sostenerse este tiempo |
| `n_frames` | 5 | Y al menos 5 fotogramas buenos (por si los FPS son bajos) |
| `umbral_confianza` | 0.8 | Por debajo, el fotograma cuenta como malo. El 0.8 viene del requisito del proyecto, no se calculó |
| `tolerancia_frames` | 3 | Fotogramas malos que se perdonan por racha |
| `n_sin_mano` | 5 | Fotogramas seguidos sin mano para poder repetir la misma letra |

Puntos que importan al integrar:
- **Un filtro por usuario/conexión.** Guarda estado; no compartirlo entre sesiones.
- **Hay que llamar `actualizar(None)` cuando no hay mano.** Si el navegador deja de
  enviar mensajes cuando no detecta la mano y el orquestador no lo traduce a
  `actualizar(None)`, la misma letra nunca se puede repetir (por ejemplo la doble L).
- **El tiempo es el de llegada.** Por defecto usa `time.monotonic()` en el momento de
  la llamada. Si los fotogramas llegan por WebSocket en ráfagas, la medición de 1.0 s
  se distorsiona; pasar `ahora=` con la marca de captura si se tiene.
- La latencia mínima de una letra es `segundos_min` (≈ 1 s) más la red. El requisito es
  ≤ 1.5 s, así que queda poco margen.
- Prueba del filtro sin cámara: `python filtroEstabilidad.py` (10 pruebas automáticas).

## Scripts de prueba (se ejecutan desde la carpeta `models/`)

| Script | Para qué | Uso |
|---|---|---|
| `3_prueba_envivo.py` | Demo en vivo con cámara, reconocedor + filtro | `python 3_prueba_envivo.py` · `m` cambia de mano · `q` sale |
| `4_evaluar.py` | Registrar predicciones contra la letra real y guardar un CSV en `resultados/` | `python 4_evaluar.py --persona mau --condicion dia --mano derecha` · teclas `b c d f i k l o w y` eligen la letra · espacio pausa · `q` termina y muestra el resumen |
| `5_reevaluar.py` | Reclasificar un CSV sin cámara (original, espejo, sin z) | `python 5_reevaluar.py resultados/<archivo>.csv` |

`4_evaluar.py` guarda 30 muestras por letra, a lo mucho 4 por segundo, y el nombre
del CSV es `persona_condicion_mano_fecha.csv`. Solo guarda cuando MediaPipe detecta la
mano, así que los fotogramas donde no la detecta no aparecen en el CSV.

## Pendiente

- Medir latencia (≤ 1.5 s) y FPS (≥ 15) con el orquestador integrado.
- Interfaz de usuario (estado en pantalla).

## Atribución

Modelo `nocontextdoruk/asl-landmark-mlp` (Doruk Doğular), licencia **CC BY-NC 4.0**
(uso no comercial, citar). Entrenado con el dataset ASL-HG (Pranto et al., 2026,
*Data in Brief*), que pertenece a sus autores y se cita por separado.
