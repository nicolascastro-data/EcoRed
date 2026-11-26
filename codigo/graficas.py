"""PASO 3: 6 gráficas con Matplotlib y Seaborn a partir de las tablas de Spark.
Salida: carpeta figuras/
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

BASE = Path(__file__).resolve().parent
SALIDA, FIG = BASE / "salida", BASE / "figuras"
FIG.mkdir(exist_ok=True)
OMS, COL = 15, 37
ORDEN_ZONAS = ["Norte", "Centro", "Sur", "Nobsa", "Paipa", "Sogamoso"]

diaria = pd.read_csv(SALIDA / "diaria.csv", parse_dates=["fecha"])
est = pd.read_csv(SALIDA / "por_estacion.csv")
hora = pd.read_csv(SALIDA / "por_zona_hora.csv")


def guardar(nombre):
    plt.tight_layout()
    plt.savefig(FIG / f"{nombre}.png", dpi=200)
    plt.close()


# 1. Histograma del PM2.5 diario, con las dos líneas límite
sns.histplot(data=diaria, x="pm25_prom", hue="ciudad", bins=50, stat="density", common_norm=False)
plt.axvline(OMS, color="gray", ls="--"); plt.axvline(COL, color="gray", ls="--")
plt.title("Distribución del PM2.5 diario"); plt.xlabel("PM2.5 (µg/m³)")
guardar("1_histograma")

# 2. Cajas por zona
sns.boxplot(data=diaria, x="zona", y="pm25_prom", order=ORDEN_ZONAS, showfliers=False)
plt.title("PM2.5 diario por zona"); plt.ylabel("PM2.5 (µg/m³)")
guardar("2_cajas_zona")

# 3. Mapa de calor zona x hora
tabla = hora.pivot_table(index="zona", columns="hora", values="pm25_prom").reindex(ORDEN_ZONAS)
sns.heatmap(tabla, cmap="Blues", cbar_kws={"label": "PM2.5 (µg/m³)"})
plt.title("PM2.5 promedio por zona y hora"); plt.xlabel("Hora del día"); plt.ylabel("")
guardar("3_calor_zona_hora")

# 4. Serie de tiempo (media móvil de 7 días) por región
serie = diaria.groupby(["fecha", "ciudad"])["pm25_prom"].mean().unstack().rolling(7, min_periods=4).mean()
serie.plot(figsize=(9, 4))
plt.axhline(OMS, color="gray", ls="--"); plt.axhline(COL, color="gray", ls="--")
plt.title("PM2.5 diario (media móvil 7 días)"); plt.ylabel("PM2.5 (µg/m³)"); plt.xlabel("")
guardar("4_serie_tiempo")

# 5. % de días sobre cada límite, por zona
exc = diaria.groupby("zona")[["excede_oms", "excede_col"]].mean().mul(100).reindex(ORDEN_ZONAS)
exc.columns = ["Sobre OMS (15)", "Sobre Colombia (37)"]
exc.plot(kind="bar", figsize=(8, 4), rot=0)
plt.title("% de días sobre el límite de PM2.5"); plt.ylabel("% de días-estación"); plt.xlabel("")
guardar("5_porcentaje_excedencia")

# 6. Perfil por hora: Bogotá vs Boyacá
hora["pm25_x_n"] = hora["pm25_prom"] * hora["n_lecturas"]
g = hora.groupby(["ciudad", "hora"])[["pm25_x_n", "n_lecturas"]].sum()
perfil = (g["pm25_x_n"] / g["n_lecturas"]).unstack(0)
perfil.plot(figsize=(8, 4)); plt.axhline(OMS, color="gray", ls="--")

print("Figuras guardadas en", FIG)
print(est.sort_values("pm25_prom", ascending=False).head(5)[["ciudad", "estacion", "pm25_prom"]])
