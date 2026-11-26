"""PASO 1: limpiar los datos (en paralelo) y medir cuánto se acelera.

Qué hace:
  1. Lee los datos de Bogotá (CSV) y Boyacá (XLS).
  2. Limpia cada estación por separado (cada estación es una "tarea" independiente).
  3. Corre la limpieza con 1, 2 y 4 procesos y mide el tiempo (speedup).
  4. Hace un bootstrap (cálculo pesado) para ver una tarea que sí se acelera.
Salida: salida/limpio.csv (datos limpios, entrada del paso 2) y dos imágenes en figuras/:
        7_benchmark_multiprocessing.png  y  9_bootstrap_ic95.png
"""
import time
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")            # dibuja a archivo, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ---------- 1. Parámetros ----------
BASE = Path(__file__).resolve().parent
DATOS = BASE / "data"
SALIDA = BASE / "salida"
FIG = BASE / "figuras"
PM25_MAX_VALIDO = 500.0   # más de 500 µg/m³ se considera error del sensor
MAX_HUECO_H = 3           # solo se rellenan huecos de hasta 3 horas

ZONAS_BOGOTA = {
    "GUAYMARAL": "Norte", "COLINA": "Norte", "USAQUEN": "Norte", "SUBA": "Norte", "LAS FERIAS": "Norte",
    "MINAMBIENTE": "Centro", "CENTRO DE ALTO RENDIMIENTO": "Centro", "MÓVIL 7MA": "Centro",
    "PUENTE ARANDA": "Centro", "BOLIVIA": "Centro", "P_CAMI - FONTIBÓN": "Centro", "MÓVIL FONTIBÓN": "Centro",
    "USME": "Sur", "TUNAL": "Sur", "CIUDAD BOLÍVAR": "Sur", "SAN CRISTOBAL": "Sur",
    "EL JAZMÍN": "Sur", "CARVAJAL - SEVILLANA": "Sur", "KENNEDY": "Sur",
}
ZONAS_BOYACA = {
    "MOVIL 1 BOMBEROS NOBSA": "Nobsa", "NAZARETH NOBSA": "Nobsa",
    "MOVIL 2 VOLCAN PAIPA": "Paipa", "MOVIL 3 KOICA PAIPA": "Paipa", "PAIPA GENSA": "Paipa",
    "PARQUE RECREACIONAL DEL NORTE SOGAMOSO": "Sogamoso",
}


# ---------- 2. Leer los datos ----------
def preparar(df, ciudad, mapa_zonas):
    """Deja la tabla con las columnas: ciudad, zona, estacion, ts (fecha-hora), pm25."""
    df["estacion"] = df["Estacion"].astype(str).str.replace('"', "", regex=False).str.strip()
    df["ciudad"] = ciudad
    df["zona"] = df["estacion"].map(mapa_zonas)
    df["ts"] = pd.to_datetime(df["Fecha inicial"], errors="coerce")
    df["pm25"] = pd.to_numeric(df["PM2.5"], errors="coerce")
    return df[["ciudad", "zona", "estacion", "ts", "pm25"]]


def cargar_datos():
    bog = pd.read_csv(DATOS / "reporte_sisaire (1).csv", dtype=str)
    boy = pd.read_excel(DATOS / "reporte_sisaire (2).xls", skiprows=9)   # las primeras 9 filas son encabezado
    return pd.concat([preparar(bog, "Bogotá", ZONAS_BOGOTA),
                      preparar(boy, "Boyacá", ZONAS_BOYACA)], ignore_index=True)


# ---------- 3. Limpiar UNA estación (esta es la tarea que se paraleliza) ----------
def limpiar_estacion(g):
    g = g.dropna(subset=["ts"]).drop_duplicates("ts").sort_values("ts").copy()
    g.loc[(g["pm25"] < 0) | (g["pm25"] > PM25_MAX_VALIDO), "pm25"] = np.nan   # valores imposibles -> vacío

    # serie con TODAS las horas (las que faltan quedan vacías) y se rellenan huecos cortos
    todas_las_horas = pd.date_range(g["ts"].min(), g["ts"].max(), freq="h")
    serie = g.set_index("ts")[["pm25"]].reindex(todas_las_horas)
    serie["pm25"] = serie["pm25"].interpolate(limit=MAX_HUECO_H, limit_area="inside")

    out = serie.reset_index().rename(columns={"index": "ts"})
    out["ciudad"] = g["ciudad"].iloc[0]
    out["zona"] = g["zona"].iloc[0]
    out["estacion"] = g["estacion"].iloc[0]
    out["fecha"] = out["ts"].dt.date
    out["hora"] = out["ts"].dt.hour
    out["mes"] = out["ts"].dt.month
    return out


# ---------- 4. Bootstrap: intervalo de confianza del PM2.5 medio (cálculo pesado) ----------
def bootstrap(tarea):
    estacion, mes, valores = tarea
    rng = np.random.default_rng(0)
    # 2000 remuestreos con reemplazo; en cada uno se calcula la media
    medias = valores[rng.integers(0, len(valores), size=(10000, len(valores)))].mean(axis=1)
    return {"estacion": estacion, "mes": mes, "media": valores.mean(),
            "ic95_inf": np.percentile(medias, 2.5), "ic95_sup": np.percentile(medias, 97.5)}


# ---------- 5. Gráficas de resultados ----------
def figura_benchmark(bench):
    """Speedup y eficiencia contra número de procesos."""
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4))
    for etapa, g in bench.groupby("etapa"):
        ejes[0].plot(g["procesos"], g["speedup"], marker="o", label=etapa)
        ejes[1].plot(g["procesos"], g["eficiencia"], marker="o", label=etapa)
    procesos = sorted(bench["procesos"].unique())
    ejes[0].plot(procesos, procesos, "k--", lw=1, label="ideal")
    ejes[0].set(title="Speedup (T1 / Tp)", xlabel="Procesos", ylabel="Speedup")
    ejes[1].axhline(1, color="k", ls="--", lw=1)
    ejes[1].set(title="Eficiencia (speedup / p)", xlabel="Procesos", ylabel="Eficiencia", ylim=(0, 1.1))
    ejes[0].legend(); ejes[1].legend()
    plt.tight_layout(); plt.savefig(FIG / "7_benchmark_multiprocessing.png", dpi=200); plt.close()


def figura_bootstrap(boot):
    """PM2.5 medio mensual con su intervalo de confianza del 95 % en 4 estaciones."""
    estaciones = ["CARVAJAL - SEVILLANA", "USAQUEN", "PAIPA GENSA", "PARQUE RECREACIONAL DEL NORTE SOGAMOSO"]
    orden = [11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    nombre = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun", 7: "Jul", 8: "Ago",
              9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}
    fig, ejes = plt.subplots(2, 2, figsize=(10, 6), sharey=True)
    for ax, e in zip(ejes.flat, estaciones):
        g = boot[boot["estacion"] == e].set_index("mes").reindex(orden)
        x = range(len(orden))
        ax.fill_between(x, g["ic95_inf"], g["ic95_sup"], alpha=0.3)
        ax.plot(x, g["media"], marker="o")
        ax.axhline(15, color="gray", ls="--", lw=1)                 # guía OMS
        ax.set_xticks(list(x)); ax.set_xticklabels([nombre[m] for m in orden], fontsize=8)
        ax.set_title(e.title(), fontsize=10)
    fig.suptitle("PM2.5 medio mensual con intervalo de confianza del 95 % (bootstrap)")
    plt.tight_layout(); plt.savefig(FIG / "9_bootstrap_ic95.png", dpi=200); plt.close()


# ---------- 6. Ejecutar y medir ----------
def correr(funcion, tareas, procesos):
    """Corre la función sobre cada tarea con N procesos y devuelve (resultados, segundos)."""
    t0 = time.perf_counter()
    if procesos == 1:
        res = [funcion(t) for t in tareas]
    else:
        with Pool(procesos) as pool:
            res = pool.map(funcion, tareas)
    return res, time.perf_counter() - t0


if __name__ == "__main__":      # esta línea es obligatoria en Windows cuando se usa multiprocessing
    SALIDA.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
    crudo = cargar_datos()
    print("Lecturas crudas:", len(crudo), "| estaciones:", crudo["estacion"].nunique())
    sin_zona = crudo[crudo["zona"].isna()]["estacion"].unique()
    if len(sin_zona):
        print("AVISO: estaciones sin zona en el diccionario:", sin_zona)
    crudo = crudo.dropna(subset=["zona"])

    # una tarea por estación
    tareas_limpieza = [g for _, g in crudo.groupby("estacion")]
    partes, _ = correr(limpiar_estacion, tareas_limpieza, 4)
    limpio = pd.concat(partes, ignore_index=True)
    limpio.to_csv(SALIDA / "limpio.csv", index=False)
    print("Filas limpias (malla horaria):", len(limpio), "->", SALIDA / "limpio.csv")

    # una tarea por estación y mes
    tareas_boot = [(e, int(m), g["pm25"].dropna().to_numpy())
                   for (e, m), g in limpio.groupby(["estacion", "mes"]) if g["pm25"].notna().sum() >= 24]
    res_boot, _ = correr(bootstrap, tareas_boot, 4)
    figura_bootstrap(pd.DataFrame(res_boot))
    print("Imagen del bootstrap ->", FIG / "9_bootstrap_ic95.png")

    # Benchmark: speedup = T1 / Tp   y   eficiencia = speedup / p
    filas = []
    for etapa, funcion, tareas in [("limpieza", limpiar_estacion, tareas_limpieza),
                                   ("bootstrap", bootstrap, tareas_boot)]:
        t1 = None
        for p in [1, 2, 4, 8]:
            tiempos = sorted(correr(funcion, tareas, p)[1] for _ in range(3))
            t = tiempos[1]                      # mediana de 3 corridas
            t1 = t if p == 1 else t1
            fila = {"etapa": etapa, "procesos": p, "tiempo_s": round(t, 3),
                    "speedup": round(t1 / t, 2), "eficiencia": round(t1 / t / p, 2)}
            filas.append(fila)
            print(fila)
    bench = pd.DataFrame(filas)
    figura_benchmark(bench)
    print("\nTABLA PARA EL INFORME:\n", bench.to_string(index=False))
    print("Imagen del benchmark ->", FIG / "7_benchmark_multiprocessing.png")
