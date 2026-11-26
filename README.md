# EcoRed — Analítica de PM2.5 en Bogotá y Boyacá

Proyecto Integrador, IV semestre (2026-2), Universidad Santo Tomás, Tunja.
Autor: Nicolás Santiago Castro Yanquen.

EcoRed mide la brecha entre la norma colombiana de PM2.5 (37 µg/m³ en 24 h, Res. 2254 de 2017) y la guía de la OMS (15 µg/m³ en 24 h) en Bogotá y Boyacá. Integra tres partes:

- **Redes:** red segmentada en Cisco Packet Tracer (3 routers, VLSM, OSPF).
- **Procesamiento:** limpieza y *bootstrap* en paralelo con `multiprocessing`, y agregación con Apache Spark.
- **Visualización:** EDA con Matplotlib y Seaborn, y un tablero en Power BI.

## Estructura

```
codigo/
  data/                       datos crudos del SISAIRE (IDEAM), nov 2025 – oct 2026
    reporte_sisaire (1).csv   Bogotá (19 estaciones)
    reporte_sisaire (2).xls   Boyacá (6 estaciones)
  impieza_paralela.py         PASO 1: limpieza paralela + bootstrap + benchmark
  spark_tablas.py             PASO 2: tablas con Spark (+ benchmark con --bench)
  graficas.py                 PASO 3: figuras del EDA
  salida/                     resultados (limpio.csv, diaria.csv, por_estacion.csv, por_zona_hora.csv)
  figuras/                    figuras 1–9
power BI/ecoredd.pbix         tablero (2 páginas)
redes/ECORED.pkt              topología de Packet Tracer
redes/capturas informe/       capturas de ping, show ip ospf neighbor y show ip route
requirements.txt
```

## Requisitos

- Python 3.10 o superior.
- Java 8, 11 o 17, que necesita PySpark. La variable `JAVA_HOME` debe estar configurada.
- Las librerías de `requirements.txt`:

```bash
pip install -r requirements.txt
```

## Ejecución

Ejecuta los pasos en orden, desde la carpeta `codigo/`:

```bash
cd codigo

# PASO 1 — limpieza en paralelo, bootstrap y medición de speedup/eficiencia
python impieza_paralela.py
#   -> salida/limpio.csv
#   -> figuras/7_benchmark_multiprocessing.png y figuras/9_bootstrap_ic95.png
#   -> imprime en consola la tabla de tiempos, speedup y eficiencia (1, 2, 4 y 8 procesos)

# PASO 2 — tablas para Power BI con Spark (modo local, todos los núcleos)
python spark_tablas.py
#   -> salida/diaria.csv, salida/por_estacion.csv, salida/por_zona_hora.csv
python spark_tablas.py --bench
#   -> figuras/8_benchmark_spark.png (Spark con 1, 2, 4 y 8 núcleos)

# PASO 3 — figuras del análisis exploratorio
python graficas.py
#   -> figuras/1_histograma.png ... figuras/6_ciclo_diario.png
```

El PASO 1 tarda varios minutos, porque repite cada configuración 3 veces para medir el tiempo.

En Windows, el bloque `if __name__ == "__main__":` de `impieza_paralela.py` es obligatorio para que `multiprocessing` funcione. Ya está incluido.

## Parámetros principales

| Parámetro | Valor | Dónde |
|---|---|---|
| Valor máximo válido de PM2.5 | 500 µg/m³ | `impieza_paralela.py` |
| Hueco máximo que se interpola | 3 h | `impieza_paralela.py` |
| Remuestreos del bootstrap | 10 000 por estación y mes | `impieza_paralela.py` |
| Horas mínimas para un día válido | 18 | `spark_tablas.py` |
| Umbral OMS / norma | 15 / 37 µg/m³ | `spark_tablas.py` |

## Tablero en Power BI

1. Abre `power BI/ecoredd.pbix` en Power BI Desktop.
2. Si cambiaste de carpeta, ve a *Transformar datos → Configuración de origen de datos* y apunta las tablas a los CSV de `codigo/salida/`.
3. Pulsa *Actualizar*. La página **bogota** muestra los KPI, la matriz zona × hora, la serie diaria y el ranking. La página **Bogota vs Boyaca** compara las dos regiones.

## Red en Packet Tracer

1. Abre `redes/ECORED.pkt` en Cisco Packet Tracer.
2. Haz estas pruebas de verificación:
   - En R-Centro: `show ip ospf neighbor`. Los vecinos deben estar en estado FULL.
   - En R-Sur: `show ip route`. Deben aparecer rutas `O` con métrica [110/2].
   - Desde el sensor N1: `ping 192.168.20.34`.

## Fuente de datos

IDEAM, Subsistema de Información sobre Calidad del Aire (SISAIRE): http://sisaire.ideam.gov.co
