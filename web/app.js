// Aplicación web v0.5 (P2): captura de video, extracción de los 21 puntos clave
// en el navegador con MediaPipe HandLandmarker y envío al orquestador.
// Cubre RF01, RF02 y RF03; la vista de estado es la base de RF09 (P1).
// Ninguna imagen sale del navegador: solo se envían coordenadas (RF02).

import {
  DrawingUtils,
  FilesetResolver,
  HandLandmarker,
} from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs";
import {
  aJsonLines,
  aplicarConfiguracion,
  construirSinMano,
  construirSolicitud,
  corregirMano,
  extraerMano,
  MedidorTasa,
  nombreArchivoGrabacion,
} from "./contrato.js";

// Si la web se sirve en otro puerto (p. ej. Live Server), se asume que el
// orquestador está en el mismo host y puerto 8000. /config.js y /api/config
// pueden sobrescribirlo con WEB_API_BASE del .env.
const ORIGEN_BACKEND =
  window.ASL_CONFIG?.apiBase ??
  (window.location.protocol === "file:"
    ? "http://localhost:8000"
    : window.location.port && window.location.port !== "8000"
      ? `${window.location.protocol}//${window.location.hostname}:8000`
      : "");

const CONFIG = {
  wasm: "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm",
  modelo:
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
  versionMediaPipe: "tasks-vision 0.10.14",
  ancho: 640,
  alto: 480,
  // Prueba R12 (P1, 2026-10-26): con el video sin espejar, MediaPipe JS ya etiqueta
  // la mano real del usuario (derecha → "Right" 0.99, izquierda → "Left" 0.97). No invertir.
  invertirEtiquetaMano: false,
  // El orquestador inyecta /config.js desde el .env; si no está disponible se
  // usa el origen inferido arriba (mismo origen o :8000).
  apiBase: ORIGEN_BACKEND,
  urlPuntos: window.ASL_CONFIG?.urlPuntos ?? `${ORIGEN_BACKEND}/api/landmarks`,
  urlEstado: window.ASL_CONFIG?.urlEstado ?? `${ORIGEN_BACKEND}/api/status`,
  intervaloEstadoMs: window.ASL_CONFIG?.intervaloEstadoMs ?? 1000,
  limiteEnvioMs: window.ASL_CONFIG?.limiteEnvioMs ?? 1000,
  intervaloPanelMs: 250,
  // Fotogramas seguidos sin mano antes de avisar «sin mano» al orquestador.
  // Igual que n_sin_mano del filtro de P1: un parpadeo de MediaPipe no cuenta.
  fotogramasSinMano: 5,
};

const $ = (id) => document.getElementById(id);
const video = $("video");
const capa = $("capa");
const contexto = capa.getContext("2d");
const dibujo = new DrawingUtils(contexto);

const tasaDeteccion = new MedidorTasa();
const tasaEnvio = new MedidorTasa();

let detector = null;
let ultimoTiempoVideo = -1;
let envioEnCurso = false;
let sinManoPendiente = null; // mensaje de «sin mano» que espera turno para enviarse
let habiaMano = false;
let fotogramasSinManoSeguidos = 0;
let huboErrorEnBucle = false;
let fotogramasDescartados = 0;
let ultimoRttMs = null;
let ultimaActualizacionPanel = 0;

let grabando = false;
let registros = [];

// ---------- Inicio ----------

$("btnIniciar").addEventListener("click", iniciar);
$("btnGrabar").addEventListener("click", alternarGrabacion);
$("chkEspejo").addEventListener("change", (e) => {
  $("lienzo").classList.toggle("espejo", e.target.checked);
});
$("lienzo").classList.toggle("espejo", $("chkEspejo").checked);

if (window.location.protocol === "file:") {
  mostrarMensaje(
    "Abre la web desde http://localhost:8000 (o con un servidor HTTP): file:// no permite módulos ES ni peticiones al backend.",
    true,
  );
} else if (!window.isSecureContext) {
  mostrarMensaje(
    "Abre la página desde http://localhost:8000: el navegador solo permite la cámara en localhost o HTTPS.",
    true,
  );
}

// El estado del orquestador/ESP32 se consulta desde el primer momento, sin
// esperar a que arranque la cámara. Primero se intenta /api/config para
// soportar la web servida en otro origen (con WEB_ORIGINES y CORS).
async function cargarConfiguracionRemota() {
  try {
    const respuesta = await fetch(`${ORIGEN_BACKEND}/api/config`, {
      signal: AbortSignal.timeout(CONFIG.limiteEnvioMs),
    });
    if (respuesta.ok) Object.assign(CONFIG, aplicarConfiguracion(CONFIG, await respuesta.json()));
  } catch (error) {
    console.warn(`No se pudo cargar ${ORIGEN_BACKEND}/api/config:`, error);
  }
}

cargarConfiguracionRemota().finally(() => {
  consultarEstado();
  setInterval(consultarEstado, CONFIG.intervaloEstadoMs);
});

async function iniciar() {
  $("btnIniciar").disabled = true;
  try {
    mostrarMensaje("Cargando el modelo de MediaPipe…");
    detector = await crearDetector();
    mostrarMensaje("Solicitando acceso a la cámara…");
    await iniciarCamara();
    mostrarMensaje("");
    $("sinVideo").hidden = true;
    $("btnGrabar").disabled = false;
    requestAnimationFrame(bucle);
  } catch (error) {
    console.error(error);
    mostrarMensaje(textoDeError(error), true);
    $("btnIniciar").disabled = false;
  }
}

async function crearDetector() {
  const vision = await FilesetResolver.forVisionTasks(CONFIG.wasm);
  const opciones = (delegado) => ({
    baseOptions: { modelAssetPath: CONFIG.modelo, delegate: delegado },
    runningMode: "VIDEO",
    numHands: 1,
    minHandDetectionConfidence: 0.5,
    minHandPresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  });
  try {
    return await HandLandmarker.createFromOptions(vision, opciones("GPU"));
  } catch (error) {
    console.warn("GPU no disponible, se usa CPU:", error);
    return await HandLandmarker.createFromOptions(vision, opciones("CPU"));
  }
}

async function iniciarCamara() {
  const flujo = await navigator.mediaDevices.getUserMedia({
    video: { width: { ideal: CONFIG.ancho }, height: { ideal: CONFIG.alto }, facingMode: "user" },
    audio: false,
  });
  video.srcObject = flujo;
  await video.play();
  capa.width = video.videoWidth;
  capa.height = video.videoHeight;
}

// ---------- Bucle por fotograma ----------

// El try/catch evita que una excepción (p. ej. se pierde el contexto WebGL con el
// delegado GPU) detenga el bucle en silencio: se avisa y se sigue intentando.
function bucle() {
  try {
    if (video.currentTime !== ultimoTiempoVideo) {
      ultimoTiempoVideo = video.currentTime;
      const resultado = detector.detectForVideo(video, performance.now());
      tasaDeteccion.registrar();
      dibujar(resultado);
      procesarResultado(resultado);
      if (huboErrorEnBucle) {
        huboErrorEnBucle = false;
        mostrarMensaje("");
      }
    }
    actualizarRendimiento();
  } catch (error) {
    console.error(error);
    if (!huboErrorEnBucle) {
      huboErrorEnBucle = true;
      mostrarMensaje(`La detección falló: ${error?.message ?? error}. Si no se recupera, recarga la página.`, true);
    }
  } finally {
    requestAnimationFrame(bucle);
  }
}

function procesarResultado(resultado) {
  const mano = extraerMano(resultado);
  if (!mano) {
    $("mano").textContent = "sin mano";
    $("manoMediaPipe").textContent = "–";
    fotogramasSinManoSeguidos += 1;
    if (habiaMano && fotogramasSinManoSeguidos >= CONFIG.fotogramasSinMano) {
      habiaMano = false;
      enviarSinMano(construirSinMano(Date.now()));
    }
    return;
  }

  habiaMano = true;
  fotogramasSinManoSeguidos = 0;
  const enviada = corregirMano(mano.manoMediaPipe, CONFIG.invertirEtiquetaMano);
  $("mano").textContent = enviada ?? "–";
  $("manoMediaPipe").textContent = mano.manoMediaPipe ?? "–";

  const solicitud = construirSolicitud(mano.puntos, enviada, Date.now());
  if (!solicitud) return;
  if (grabando) grabar(solicitud, mano);
  enviarPuntos(solicitud);
}

function dibujar(resultado) {
  contexto.clearRect(0, 0, capa.width, capa.height);
  for (const puntos of resultado.landmarks ?? []) {
    dibujo.drawConnectors(puntos, HandLandmarker.HAND_CONNECTIONS, { color: "#22c55e", lineWidth: 3 });
    dibujo.drawLandmarks(puntos, { color: "#f97316", lineWidth: 1, radius: 3 });
  }
}

// ---------- Comunicación con el orquestador ----------

// Solo hay una solicitud en vuelo a la vez: si el orquestador va lento, se
// omite el fotograma en lugar de acumular solicitudes (evita latencia creciente).
async function enviarPuntos(solicitud) {
  if (envioEnCurso) {
    fotogramasDescartados += 1;
    return;
  }
  await enviar(solicitud);
}

// El aviso de «sin mano» nunca se descarta: si hay un envío en curso, espera turno.
function enviarSinMano(mensaje) {
  if (!mensaje) return;
  if (envioEnCurso) {
    sinManoPendiente = mensaje;
    return;
  }
  enviar(mensaje);
}

async function enviar(cuerpo) {
  envioEnCurso = true;
  const inicio = performance.now();
  try {
    const respuesta = await fetch(CONFIG.urlPuntos, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
      signal: AbortSignal.timeout(CONFIG.limiteEnvioMs),
    });
    ultimoRttMs = performance.now() - inicio;
    tasaEnvio.registrar();
    if (!respuesta.ok) {
      const detalle = await respuesta.json().catch(() => ({}));
      console.warn("El orquestador rechazó el mensaje:", respuesta.status, detalle);
      return;
    }
    mostrarRespuesta(await respuesta.json());
    marcarInsignia("orquestador", true);
  } catch (error) {
    marcarInsignia("orquestador", false);
    console.warn(`Fallo al enviar a ${CONFIG.urlPuntos}:`, error);
  } finally {
    envioEnCurso = false;
    if (sinManoPendiente) {
      const pendiente = sinManoPendiente;
      sinManoPendiente = null;
      enviar(pendiente);
    }
  }
}

async function consultarEstado() {
  try {
    const respuesta = await fetch(CONFIG.urlEstado, { signal: AbortSignal.timeout(CONFIG.limiteEnvioMs) });
    if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
    const estado = await respuesta.json();
    marcarInsignia("orquestador", true);
    marcarInsignia("esp32", estado.esp32 === "connected");
    $("ultimaLetra").textContent = estado.lastLetter ?? "–";
    if (
      detector === null &&
      ($("mensaje").textContent || "").startsWith("Sin conexión con el orquestador")
    ) {
      mostrarMensaje("");
    }
  } catch (error) {
    marcarInsignia("orquestador", false);
    marcarInsignia("esp32", null);
    const detalle = error?.message ?? error;
    console.warn(`No se pudo consultar ${CONFIG.urlEstado}:`, detalle);
    // Antes de iniciar la cámara este es el único aviso visible; después no se
    // pisa el mensaje de la detección en vivo.
    if (detector === null && window.location.protocol !== "file:") {
      mostrarMensaje(`Sin conexión con el orquestador (${CONFIG.urlEstado}): ${detalle}`, true);
    }
  }
}

// ---------- Grabación de puntos (para que P1 mida precisión) ----------

// Se graban TODOS los fotogramas con mano, incluidos los que no alcanzan a
// enviarse, con los mismos puntos que recibiría el orquestador.
function grabar(solicitud, mano) {
  registros.push({
    ...solicitud,
    label: $("txtEtiqueta").value.trim().toUpperCase() || null,
    mediapipeHandedness: mano.manoMediaPipe,
    handednessScore: mano.puntaje,
    mirroredInput: false,
    source: CONFIG.versionMediaPipe,
  });
  $("grabados").textContent = `${registros.length} fotogramas`;
}

function alternarGrabacion() {
  const boton = $("btnGrabar");
  if (!grabando) {
    registros = [];
    grabando = true;
    boton.textContent = "Detener y descargar";
    boton.classList.add("grabando");
    $("grabados").textContent = "0 fotogramas";
    return;
  }
  grabando = false;
  boton.textContent = "Grabar";
  boton.classList.remove("grabando");
  if (registros.length > 0) descargar(registros);
}

function descargar(datos) {
  const archivo = new Blob([aJsonLines(datos)], { type: "application/x-ndjson" });
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(archivo);
  enlace.download = nombreArchivoGrabacion(datos[0].label, new Date());
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
}

// ---------- Interfaz ----------

function mostrarRespuesta(datos) {
  const letra = $("letra");
  letra.textContent = datos.letter ?? "–";
  letra.classList.toggle("inactiva", datos.letter == null);
  $("confianza").textContent =
    typeof datos.confidence === "number" ? `${Math.round(datos.confidence * 100)} %` : "–";
  $("estable").textContent = datos.stable ? "sí" : "no";
  marcarInsignia("esp32", datos.esp32 === "connected");
}

function actualizarRendimiento() {
  const ahora = performance.now();
  if (ahora - ultimaActualizacionPanel < CONFIG.intervaloPanelMs) return;
  ultimaActualizacionPanel = ahora;
  $("fps").textContent = tasaDeteccion.tasa(ahora).toFixed(0);
  $("envios").textContent = tasaEnvio.tasa(ahora).toFixed(0);
  $("rtt").textContent = ultimoRttMs == null ? "–" : `${ultimoRttMs.toFixed(0)} ms`;
  $("descartados").textContent = String(fotogramasDescartados);
}

function marcarInsignia(id, conectado) {
  const insignia = $(id);
  insignia.classList.toggle("conectado", conectado === true);
  insignia.classList.toggle("desconectado", conectado === false);
  insignia.textContent = conectado == null ? "desconocido" : conectado ? "conectado" : "desconectado";
}

function mostrarMensaje(texto, esError = false) {
  const mensaje = $("mensaje");
  mensaje.textContent = texto;
  mensaje.classList.toggle("error", esError);
}

function textoDeError(error) {
  switch (error?.name) {
    case "NotAllowedError":
      return "Se negó el permiso para usar la cámara. Actívalo en el navegador e inténtalo de nuevo.";
    case "NotFoundError":
      return "No se encontró ninguna cámara conectada.";
    case "NotReadableError":
      return "La cámara está en uso por otra aplicación.";
    default:
      return `No se pudo iniciar: ${error?.message ?? error}`;
  }
}
