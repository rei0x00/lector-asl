// Funciones puras del contrato de mensajes (web -> orquestador).
// No dependen del navegador, por lo que se prueban con Node (web/pruebas.mjs).

export const NUM_PUNTOS = 21;
export const MANOS_VALIDAS = ["Left", "Right"];

/**
 * Extrae la primera mano de un HandLandmarkerResult de MediaPipe.
 * Devuelve null si no hay mano en el fotograma. `manoMediaPipe` es la etiqueta
 * tal como la da MediaPipe, sin corregir.
 */
export function extraerMano(resultado) {
  if (!resultado || !Array.isArray(resultado.landmarks) || resultado.landmarks.length === 0) {
    return null;
  }
  // Versiones nuevas usan `handedness`; las anteriores, `handednesses`.
  const listas = resultado.handedness ?? resultado.handednesses ?? [];
  const categoria = listas[0]?.[0] ?? null;
  return {
    puntos: resultado.landmarks[0],
    manoMediaPipe: categoria?.categoryName ?? null,
    puntaje: categoria?.score ?? null,
  };
}

/**
 * La web le pasa el video SIN espejar y, según la prueba R12 (P1, 2026-10-26),
 * MediaPipe JS ya devuelve la mano real del usuario en ese caso, por eso la web usa
 * `invertir = false`. `invertir = true` solo serviría si se le pasara el video espejado.
 * La opción se conserva por si cambia la versión de MediaPipe o la fuente del video.
 */
export function corregirMano(etiqueta, invertir) {
  if (!MANOS_VALIDAS.includes(etiqueta)) return null;
  if (!invertir) return etiqueta;
  return etiqueta === "Left" ? "Right" : "Left";
}

/**
 * Construye el cuerpo de POST /api/landmarks:
 * { ts, handedness, points: [{x, y, z}, ... 21] }.
 * `ts` es Date.now() del navegador (ms desde 1970, reloj del cliente).
 * Devuelve null si los datos no cumplen el contrato (no se envían).
 */
export function construirSolicitud(puntos, mano, ts) {
  if (!Array.isArray(puntos) || puntos.length !== NUM_PUNTOS) return null;
  if (!MANOS_VALIDAS.includes(mano)) return null;
  if (!Number.isFinite(ts) || ts < 0) return null;

  const points = [];
  for (const p of puntos) {
    if (!p || ![p.x, p.y, p.z].every(Number.isFinite)) return null;
    points.push({ x: p.x, y: p.y, z: p.z });
  }
  return { ts: Math.round(ts), handedness: mano, points };
}

/**
 * Propuesta v1.1: mensaje de «sin mano». Se envía una sola vez cuando la mano
 * sale de cuadro, por la misma ruta POST /api/landmarks.
 */
export function construirSinMano(ts) {
  if (!Number.isFinite(ts) || ts < 0) return null;
  return { ts: Math.round(ts), handedness: null, points: [] };
}

/**
 * Incorpora la configuración remota sin destruir las URLs absolutas inferidas.
 *
 * `/api/config` devuelve rutas relativas cuando no hay `WEB_API_BASE` (caso
 * normal de mismo origen). Si la web se sirve en otro puerto, esas rutas
 * relativas apuntarían a ese puerto y no al orquestador: por eso solo se
 * reemplazan las URLs cuando el backend envía un `apiBase` explícito.
 */
export function aplicarConfiguracion(config, datos) {
  if (!datos || typeof datos !== "object") return { ...config };
  const resultado = { ...config };
  if (Number.isFinite(datos.intervaloEstadoMs)) resultado.intervaloEstadoMs = datos.intervaloEstadoMs;
  if (Number.isFinite(datos.limiteEnvioMs)) resultado.limiteEnvioMs = datos.limiteEnvioMs;
  if (typeof datos.apiBase === "string" && datos.apiBase) {
    resultado.apiBase = datos.apiBase;
    if (typeof datos.urlPuntos === "string") resultado.urlPuntos = datos.urlPuntos;
    if (typeof datos.urlEstado === "string") resultado.urlEstado = datos.urlEstado;
  }
  return resultado;
}

/** Une los registros grabados en formato JSON Lines (un objeto por línea). */
export function aJsonLines(registros) {
  return registros.map((r) => JSON.stringify(r)).join("\n") + (registros.length ? "\n" : "");
}

/**
 * Nombre del archivo de una grabación con la hora LOCAL (no UTC), para que
 * cuadre con la bitácora de pruebas: puntos_B_2026-10-27-20-14-05.jsonl
 */
export function nombreArchivoGrabacion(etiqueta, fecha) {
  const dos = (n) => String(n).padStart(2, "0");
  const marca = [
    fecha.getFullYear(),
    dos(fecha.getMonth() + 1),
    dos(fecha.getDate()),
    dos(fecha.getHours()),
    dos(fecha.getMinutes()),
    dos(fecha.getSeconds()),
  ].join("-");
  return `puntos_${etiqueta || "sin-etiqueta"}_${marca}.jsonl`;
}

/** Cuenta eventos en una ventana deslizante para calcular tasas por segundo. */
export class MedidorTasa {
  constructor(ventanaMs = 1000) {
    this.ventanaMs = ventanaMs;
    this.marcas = [];
  }

  registrar(ahora = performance.now()) {
    this.marcas.push(ahora);
    this.#podar(ahora);
  }

  tasa(ahora = performance.now()) {
    this.#podar(ahora);
    return (this.marcas.length * 1000) / this.ventanaMs;
  }

  #podar(ahora) {
    while (this.marcas.length > 0 && ahora - this.marcas[0] > this.ventanaMs) {
      this.marcas.shift();
    }
  }
}
