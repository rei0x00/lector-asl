// Pruebas de las funciones puras de la web. Ejecutar: node web/pruebas.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  aJsonLines,
  construirSinMano,
  construirSolicitud,
  corregirMano,
  extraerMano,
  MedidorTasa,
  NUM_PUNTOS,
  nombreArchivoGrabacion,
} from "./contrato.js";

const puntos = Array.from({ length: NUM_PUNTOS }, (_, i) => ({ x: i / 21, y: 0.5, z: -0.01, visibility: 0 }));

test("construye la solicitud con el formato del contrato v1.0", () => {
  const s = construirSolicitud(puntos, "Right", 1700000000123.4);
  assert.equal(s.ts, 1700000000123);
  assert.equal(s.handedness, "Right");
  assert.equal(s.points.length, 21);
  assert.deepEqual(Object.keys(s.points[0]), ["x", "y", "z"]);
});

test("rechaza datos fuera del contrato", () => {
  assert.equal(construirSolicitud(puntos.slice(0, 20), "Right", 1), null);
  assert.equal(construirSolicitud(puntos, "Ambas", 1), null);
  assert.equal(construirSolicitud(puntos, "Left", NaN), null);
  const conNaN = puntos.map((p, i) => (i === 3 ? { ...p, z: NaN } : p));
  assert.equal(construirSolicitud(conNaN, "Left", 1), null);
});

test("extrae la mano con `handedness` o con `handednesses`", () => {
  const nuevo = { landmarks: [puntos], handedness: [[{ categoryName: "Left", score: 0.9 }]] };
  const viejo = { landmarks: [puntos], handednesses: [[{ categoryName: "Right", score: 0.8 }]] };
  assert.equal(extraerMano(nuevo).manoMediaPipe, "Left");
  assert.equal(extraerMano(viejo).manoMediaPipe, "Right");
  assert.equal(extraerMano({ landmarks: [] }), null);
});

test("calcula la tasa por segundo en ventana deslizante", () => {
  const m = new MedidorTasa(1000);
  for (let t = 0; t < 1000; t += 33) m.registrar(t);
  assert.equal(m.tasa(990), 31);
  assert.equal(m.tasa(3000), 0);
});

test("corrige la etiqueta de MediaPipe para video sin espejar", () => {
  assert.equal(corregirMano("Left", true), "Right");
  assert.equal(corregirMano("Right", true), "Left");
  assert.equal(corregirMano("Right", false), "Right");
  assert.equal(corregirMano("Otra", true), null);
});

test("construye el mensaje de «sin mano»", () => {
  assert.deepEqual(construirSinMano(1234.6), { ts: 1235, handedness: null, points: [] });
  assert.equal(construirSinMano(-1), null);
});

test("exporta los registros grabados como JSON Lines", () => {
  const texto = aJsonLines([{ a: 1 }, { b: 2 }]);
  assert.equal(texto, '{"a":1}\n{"b":2}\n');
  assert.deepEqual(texto.trim().split("\n").map((l) => JSON.parse(l)), [{ a: 1 }, { b: 2 }]);
  assert.equal(aJsonLines([]), "");
});

test("nombra la grabación con la hora local, no UTC", () => {
  const fecha = new Date(2026, 9, 27, 20, 14, 5); // 27/10/2026 20:14:05 hora local
  assert.equal(nombreArchivoGrabacion("B", fecha), "puntos_B_2026-10-27-20-14-05.jsonl");
  assert.equal(nombreArchivoGrabacion(null, fecha), "puntos_sin-etiqueta_2026-10-27-20-14-05.jsonl");
});
