"""PASO 2: calcular con Spark las tablas que usa Power BI.

Uso:   python 2_spark_tablas.py            -> genera las tablas (usa todos los núcleos)
       python 2_spark_tablas.py --bench    -> mide Spark con 1, 2, 4 y 8 núcleos y dibuja 8_benchmark_spark.png
Entrada: salida/limpio.csv      Salida: salida/diaria.csv, por_estacion.csv, por_zona_hora.csv
"""
import subprocess
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
SALIDA, FIG = BASE / "salida", BASE / "figuras"
OMS = 15.0     # guía OMS 2021, 24 h
COL = 37.0     # Resolución 2254 de 2017, 24 h
MIN_HORAS_DIA = 18


def procesar(nucleos, guardar=True):
    """Calcula las tablas con Spark y devuelve cuánto tardó (segundos)."""
    from pyspark.sql import SparkSession, Window
    from pyspark.sql import functions as F

    spark = (SparkSession.builder.master(f"local[{nucleos}]").appName("EcoRed")
             .config("spark.ui.showConsoleProgress", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    t0 = time.perf_counter()
    df = spark.read.csv(str(SALIDA / "limpio.csv"), header=True, inferSchema=True)
    filas = df.count()

    # 1. Promedio diario por estación (solo días con al menos 18 horas válidas)
    diaria = (df.groupBy("ciudad", "zona", "estacion", "fecha")
                .agg(F.avg("pm25").alias("pm25_prom"),
                     F.max("pm25").alias("pm25_max"),
                     F.count("pm25").alias("horas_validas"))
                .filter(F.col("horas_validas") >= MIN_HORAS_DIA)
                .withColumn("excede_oms", (F.col("pm25_prom") > OMS).cast("int"))
                .withColumn("excede_col", (F.col("pm25_prom") > COL).cast("int")))

    # 2. Resumen por estación + ranking dentro de cada ciudad (1 = la más contaminada)
    por_estacion = (diaria.groupBy("ciudad", "zona", "estacion")
                    .agg(F.count("*").alias("dias_validos"),
                         F.round(F.avg("pm25_prom"), 2).alias("pm25_prom"),
                         F.round(F.max("pm25_max"), 2).alias("pm25_dia_max"),
                         F.round(F.avg("excede_oms") * 100, 2).alias("pct_dias_excede_oms"),
                         F.round(F.avg("excede_col") * 100, 2).alias("pct_dias_excede_col")))
    ranking = Window.partitionBy("ciudad").orderBy(F.col("pm25_prom").desc())
    por_estacion = por_estacion.withColumn("ranking", F.rank().over(ranking))

    # 3. Perfil por hora del día (0 a 23) para cada zona
    por_zona_hora = (df.groupBy("ciudad", "zona", "hora")
                     .agg(F.round(F.avg("pm25"), 2).alias("pm25_prom"),
                          F.round(F.max("pm25"), 2).alias("pm25_max"),
                          F.count("pm25").alias("n_lecturas")))

    # Las tablas son pequeñas: se pasan a pandas (esto ejecuta el cálculo) y se guardan para Power BI
    for nombre, tabla in [("diaria", diaria), ("por_estacion", por_estacion), ("por_zona_hora", por_zona_hora)]:
        pdf = tabla.toPandas().round(2)
        if guardar:
            pdf.to_csv(SALIDA / f"{nombre}.csv", index=False)
    tiempo = time.perf_counter() - t0
    if guardar:
        print(f"Filas leídas por Spark: {filas:,} (requisito: >= 100,000)")
        print(f"Tablas guardadas en {SALIDA} | tiempo con {nucleos} núcleos: {tiempo:.2f} s")
    spark.stop()
    return tiempo


def benchmark():
    """Corre este mismo script con 1, 2, 4 y 8 núcleos (3 veces cada uno) y dibuja el resultado."""
    filas, t1 = [], None
    for n in [1, 2, 4, 8]:
        tiempos = []
        for _ in range(3):
            salida = subprocess.run([sys.executable, __file__, str(n), "--solo-tiempo"],
                                    capture_output=True, text=True).stdout
            tiempos.append(float([l for l in salida.splitlines() if l.startswith("TIEMPO=")][-1].split("=")[1]))
        t = sorted(tiempos)[1]                      # mediana
        t1 = t if n == 1 else t1
        fila = {"nucleos": n, "tiempo_s": round(t, 2), "speedup": round(t1 / t, 2), "eficiencia": round(t1 / t / n, 2)}
        filas.append(fila)
        print(fila)
    tabla = pd.DataFrame(filas)
    print("\nTABLA PARA EL INFORME:\n", tabla.to_string(index=False))

    FIG.mkdir(exist_ok=True)
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4))
    ejes[0].bar(tabla["nucleos"].astype(str), tabla["tiempo_s"], color="#2a78d6")
    ejes[0].set(title="Tiempo de Spark", xlabel="Núcleos", ylabel="Segundos")
    ejes[1].plot(tabla["nucleos"], tabla["speedup"], marker="o", label="Spark")
    ejes[1].plot(tabla["nucleos"], tabla["nucleos"], "k--", lw=1, label="ideal")
    ejes[1].set(title="Speedup de Spark (T1 / Tp)", xlabel="Núcleos", ylabel="Speedup"); ejes[1].legend()
    plt.tight_layout(); plt.savefig(FIG / "8_benchmark_spark.png", dpi=200); plt.close()
    print("Imagen del benchmark ->", FIG / "8_benchmark_spark.png")


if __name__ == "__main__":
    if "--bench" in sys.argv:
        benchmark()
    elif "--solo-tiempo" in sys.argv:           # lo usa benchmark(): mide sin guardar nada
        print(f"TIEMPO={procesar(sys.argv[1], guardar=False):.3f}")
    else:
        procesar(sys.argv[1] if len(sys.argv) > 1 else "*")
