"""
filtroEstabilidad.py - Acepta una letra solo si se MANTIENE estable un tiempo mínimo.

Recibe (letra, confianza) por fotograma y devuelve la letra cuando queda
confirmada (una sola vez), o None. No depende de MediaPipe ni del modelo.

Uso:
    filtro = FiltroEstabilidad(segundos_min=1.0, umbral_confianza=0.8)
    # en cada fotograma:
    aceptada = filtro.actualizar(letra, conf) if hay_mano else filtro.actualizar(None)
    if aceptada:
        enviar(aceptada)
    barra = filtro.progreso()   # 0.0 a 1.0, para dibujar una barra de carga
    en_pantalla = filtro.letra_actual   # letra aceptada que se sigue sosteniendo, o None

Prueba:  python filtroEstabilidad.py
"""
import time


class FiltroEstabilidad:
    def __init__(self, segundos_min=1.0, n_frames=5, umbral_confianza=0.8,
                 tolerancia_frames=3, n_sin_mano=5, segundos_pausa=None):
        """
        segundos_min:      tiempo que debe mantenerse la misma letra para aceptarla.
        n_frames:          mínimo de fotogramas buenos (por si los FPS son muy bajos).
        umbral_confianza:  por debajo, el fotograma cuenta como 'malo'. Descarte grueso:
                           la confianza NO detecta todos los errores (D mal clasificada
                           llegaba a 100 %); lo que filtra de verdad es el tiempo.
        tolerancia_frames: fotogramas 'malos' (otra letra o poca confianza) que se
                           perdonan durante una misma racha. Al pasarse, la racha y su
                           cronómetro se reinician. Evita que un parpadeo de la
                           detección te obligue a empezar de cero.
        n_sin_mano:        fotogramas seguidos sin mano para permitir repetir la
                           misma letra (ej. la doble L).
        segundos_pausa:    si pasa más que esto entre dos llamadas, se reinicia como si
                           la mano hubiera salido (respaldo por si nunca llega el aviso
                           de "sin mano", p. ej. la pestaña se pausó). None = desactivado.
        """
        if n_frames < 1 or segundos_min < 0:
            raise ValueError("n_frames >= 1 y segundos_min >= 0")
        if segundos_pausa is not None and segundos_pausa <= 0:
            raise ValueError("segundos_pausa > 0 o None")
        self.segundos_min = segundos_min
        self.n_frames = n_frames
        self.umbral = umbral_confianza
        self.tolerancia = tolerancia_frames
        self.n_sin_mano = n_sin_mano
        self.segundos_pausa = segundos_pausa
        self.reiniciar()

    def reiniciar(self):
        self._candidata = None   # letra que se está acumulando
        self._racha = 0          # fotogramas buenos de la candidata
        self._malos = 0          # fotogramas malos perdonados en esta racha
        self._t0 = 0.0           # instante en que empezó la racha
        self._ultima = None      # última letra emitida (bloquea repeticiones)
        self._sin_mano = 0
        self._t_anterior = None  # instante de la llamada anterior (para segundos_pausa)

    @property
    def letra_actual(self):
        """Letra ya aceptada que se sigue sosteniendo (para mostrarla en pantalla), o None.
        Un parpadeo perdonado no la borra; un cambio real, poca confianza sostenida o
        bajar la mano sí."""
        if self._candidata is not None and self._candidata == self._ultima:
            return self._ultima
        return None

    def progreso(self, ahora=None):
        """0.0-1.0: qué tan cerca está la candidata de aceptarse (para la barra)."""
        if self._candidata is None or self._candidata == self._ultima:
            return 0.0
        if self.segundos_min == 0:
            return 1.0
        t = time.monotonic() if ahora is None else ahora
        return max(0.0, min(1.0, (t - self._t0) / self.segundos_min))

    def actualizar(self, letra, confianza=1.0, ahora=None):
        """Devuelve la letra confirmada en ESTE fotograma, o None.
        ahora: segundos (solo para pruebas); por defecto time.monotonic()."""
        t = time.monotonic() if ahora is None else ahora

        if (self.segundos_pausa is not None and self._t_anterior is not None
                and t - self._t_anterior > self.segundos_pausa):
            self.reiniciar()
        self._t_anterior = t

        # Sin mano: corta la racha; tras n_sin_mano fotogramas rearma la repetición.
        if letra is None:
            self._candidata, self._racha, self._malos = None, 0, 0
            self._sin_mano += 1
            if self._sin_mano >= self.n_sin_mano:
                self._ultima = None
            return None
        self._sin_mano = 0

        buena = confianza >= self.umbral
        if buena and letra == self._candidata:
            self._racha += 1
        elif self._candidata is not None and self._malos < self.tolerancia:
            self._malos += 1           # glitch perdonado: no suma, no reinicia
            return None
        else:                          # cambio real (o racha agotada): empezar de nuevo
            self._malos = 0
            if buena:
                self._candidata, self._racha, self._t0 = letra, 1, t
            else:
                self._candidata, self._racha = None, 0
                return None

        if (self._racha >= self.n_frames
                and (t - self._t0) >= self.segundos_min
                and self._candidata != self._ultima):
            self._ultima = self._candidata
            return self._candidata
        return None


def _correr(filtro, secuencia, fps=30):
    """Simula fotogramas a 'fps'. secuencia: lista de (letra, conf) o None."""
    salida = []
    for i, item in enumerate(secuencia):
        r = filtro.actualizar(*item, ahora=i / fps) if item else filtro.actualizar(None, ahora=i / fps)
        if r:
            salida.append(r)
    return salida


if __name__ == "__main__":
    F = FiltroEstabilidad
    B, C, A = ("B", 0.9), ("C", 0.9), ("A", 0.9)

    # 1) Menos de 1 s no se acepta; después de 1 s se acepta una sola vez
    assert _correr(F(), [B] * 25) == []
    assert _correr(F(), [B] * 60) == ["B"]

    # 2) Un parpadeo suelto se perdona
    assert _correr(F(), [B] * 20 + [C] + [B] * 30) == ["B"]

    # 3) Cambiar de letra a media espera reinicia el cronómetro (tu caso F -> W)
    assert _correr(F(), [("F", 0.9)] * 20 + [("W", 0.9)] * 20) == []
    assert _correr(F(), [("F", 0.9)] * 20 + [("W", 0.9)] * 40) == ["W"]

    # 4) Un intruso sostenido rompe la racha
    assert _correr(F(), [B] * 20 + [C] * 5 + [B] * 20) == []

    # 5) Parpadeo estando ya aceptada la B: no repite
    assert _correr(F(), [B] * 40 + [C] + [B] * 40) == ["B"]

    # 6) A, B, A seguidas
    assert _correr(F(), [A] * 40 + [B] * 40 + [A] * 40) == ["A", "B", "A"]

    # 7) Misma letra otra vez solo tras bajar la mano
    assert _correr(F(), [B] * 40 + [None] * 5 + [B] * 40) == ["B", "B"]
    assert _correr(F(), [B] * 40 + [None] * 2 + [B] * 40) == ["B"]

    # 8) Confianza baja sostenida rompe la racha
    assert _correr(F(), [B] * 20 + [("B", 0.2)] * 5 + [B] * 20) == []

    # 9) D/L alternando (error típico) nunca se acepta
    assert _correr(F(), [("D", 1.0), ("L", 1.0)] * 60) == []

    # 10) A 15 FPS también funciona
    assert _correr(F(), [B] * 30, fps=15) == ["B"]

    def _actuales(filtro, secuencia, fps=30):
        """Como _correr, pero devuelve letra_actual después de cada fotograma."""
        salida = []
        for i, item in enumerate(secuencia):
            filtro.actualizar(*item, ahora=i / fps) if item else filtro.actualizar(None, ahora=i / fps)
            salida.append(filtro.letra_actual)
        return salida

    # 11) letra_actual: None mientras no se acepta; B en cuanto se acepta y mientras se sostiene
    act = _actuales(F(), [B] * 40)
    assert act[:29] == [None] * 29 and act[30:] == ["B"] * 10

    # 12) letra_actual: un parpadeo no borra la B; un cambio sostenido sí
    assert all(l == "B" for l in _actuales(F(), [B] * 40 + [C] + [B] * 40)[35:])
    assert _actuales(F(), [B] * 40 + [C] * 4)[-1] is None

    # 13) letra_actual: confianza baja sostenida o bajar la mano la borran
    assert _actuales(F(), [B] * 40 + [("B", 0.2)] * 4)[-1] is None
    assert _actuales(F(), [B] * 40 + [None])[-1] is None

    # 14) segundos_pausa: una pausa larga rearma la repetición sin aviso de "sin mano"
    f = F(segundos_pausa=0.5)
    acept = [f.actualizar("B", 0.9, ahora=i / 30) for i in range(40)]
    acept += [f.actualizar("B", 0.9, ahora=10 + i / 30) for i in range(40)]
    assert [a for a in acept if a] == ["B", "B"]

    # 15) segundos_pausa: una pausa larga no deja terminar una racha vieja de golpe
    f = F(segundos_pausa=0.5)
    acept = [f.actualizar("B", 0.9, ahora=i / 30) for i in range(20)]       # 0.66 s, sin aceptar
    acept += [f.actualizar("B", 0.9, ahora=60 + i / 30) for i in range(10)]  # vuelve 1 min después
    assert not any(acept)

    # 16) Sin segundos_pausa el comportamiento es el de siempre (la pausa no rearma)
    f = F()
    acept = [f.actualizar("B", 0.9, ahora=i / 30) for i in range(40)]
    acept += [f.actualizar("B", 0.9, ahora=10 + i / 30) for i in range(40)]
    assert [a for a in acept if a] == ["B"]

    print("Todas las pruebas pasaron.")