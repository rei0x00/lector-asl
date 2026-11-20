"""
5_reevaluar.py - Vuelve a clasificar los landmarks guardados en un CSV de 4_evaluar.py,
probando variantes de entrada. No usa cámara.

Uso:
    python 5_reevaluar.py resultados/mau_noche_20261012_204311.csv
"""
import sys
import numpy as np
import pandas as pd
from reconocedor_asl import ReconocedorASL

df = pd.read_csv(sys.argv[1])
reconocedor = ReconocedorASL()

# Columnas de landmarks en orden x0,y0,z0,x1,y1,z1,...
cols = [f"{e}{i}" for i in range(21) for e in ("x", "y", "z")]
datos = df[cols].to_numpy().reshape(-1, 21, 3)


def evaluar(nombre, transformar):
    preds = [reconocedor.predecir(transformar(p.copy()))[0] for p in datos]
    acierto = (np.array(preds) == df["letra_real"].to_numpy())
    print(f"\n=== {nombre}: {acierto.mean() * 100:.1f} % global ===")
    print((pd.Series(acierto).groupby(df["letra_real"]).mean() * 100).round(0).astype(int).to_string())


def original(p):
    return p

def espejo(p):          # voltea horizontalmente: x -> 1 - x
    p[:, 0] = 1 - p[:, 0]
    return p

def sin_z(p):           # descarta la profundidad
    p[:, 2] = 0
    return p

evaluar("Original", original)
evaluar("Espejo (x -> 1 - x)", espejo)
evaluar("Sin z (z = 0)", sin_z)