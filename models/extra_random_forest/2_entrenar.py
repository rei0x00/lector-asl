import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import joblib

print("1. Cargando datos...")
df = pd.read_csv('dataset_mvp.csv')

X = df.drop('letra', axis=1)
y = df['letra']

print(f"2. Entrenando modelo con {len(df)} muestras totales...")
# n_estimators=100 es un modelo muy ligero
modelo = RandomForestClassifier(n_estimators=100, random_state=42)
modelo.fit(X.values, y)

print("3. Guardando modelo...")
joblib.dump(modelo, 'modelo_mvp.pkl')
print("¡Listo! Archivo 'modelo_mvp.pkl' generado.")