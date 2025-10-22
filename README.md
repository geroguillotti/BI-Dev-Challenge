# BI Developer Challenge - Solución End to End

![Vista Tableau](docs/sample_tableau.png)

Esta solución toma la base provista, la transforma en un modelo dimensional listo para analytics y construye las vistas solicitadas en Tableau. Todos los componentes son reproducibles y están documentados para facilitar su revisión o reutilización.

## Resumen de la arquitectura

- **Origen**: `resources/dumps/peya.db` (tablas `orders` y `users`).
- **ETL en Python** (`src/`): crea `dim_exchange_rate`, `dim_restaurant`, `fact_orders` y `dq_check_results` con validaciones incluidas.
- **Calidad de datos** (`qa/`): recalcula los KPI clave y compara contra expectativas opcionales.
- **Consumo**: Tableau Desktop con conexión directa a SQLite o al export CSV.
- **Documentación y EDA**: notebook y markdowns que describen decisiones de modelado, KPIs y hallazgos.

## Modelo dimensional

![Modelo de datos](docs/MODEL.jpg)

El modelo sigue un esquema estrella con `fact_orders` en el centro y dimensiones de restaurantes, tipos de cambio y controles de calidad alrededor, optimizado para las queries y para Tableau.

## Árbol del repositorio

```
├─ src/                      # Scripts ETL y checks (python -m ...)
├─ scripts/                  # Utilidades CLI (CSV y QA)
├─ analytics/                # Consultas de analytics y export de KPI
├─ notebooks/                # EDA previo a la construcción del dashboard
├─ docs/                     # Modelo dimensional y marco de calidad
├─ resources/
│  ├─ dumps/peya.db          # Base SQLite lista para Tableau
│  └─ csv/                   # Versión CSV equivalente
├─ qa/                       # Reporte de QA y evidencias
├─ tableau/                  # Workbook empaquetado (.twbx)
├─ SOLUTION.md               # Runbook ejecutivo
├─ README.md                 # Este documento
└─ requirements.txt          # Dependencias Python (pandas, numpy, matplotlib, requests)
```

## Preparación del entorno

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Pipeline ETL (SQLite)

Todos los scripts se ejecutan desde la raíz del proyecto.

```bash
# Ejecuta tasas FX, dimensión, fact y checks
python -m src.load_exchange_rates    # dim_exchange_rate
python -m src.load_dim_restaurant    # dim_restaurant
python -m src.load_fact_orders       # fact_orders
python -m src.run_quality_checks     # dq_check_results
```

Características destacadas:
- Idempotencia: cada ejecución recrea la tabla target desde la fuente original.
- Claves sustitutas para restaurantes (`restaurant_key`) y derivación de atributos temporales (`order_yearmonth`, `order_date_id`).
- Delivery time calculado en minutos y validado con umbral configurable (1440 minutos).
- Conversión a USD usando la API de Open Exchange Rates (clave configurable con `PEYA_OXR_API_KEY`).
- Resultados de calidad conservados en `dq_check_results` para seguimiento práctico.

## Export a CSV para Tableau (opcional)

```bash
python scripts/export_sqlite_to_csv.py --db resources/dumps/peya.db --out resources/csv
# o sin dependencias Python
scripts/export_sqlite_to_csv.sh resources/dumps/peya.db resources/csv
```

Genera:
- `resources/csv/fact_orders.csv`
- `resources/csv/dim_restaurant.csv`
- `resources/csv/dq_check_results.csv`
- `resources/csv/validation_orders_confirmed_by_country_month.csv` (query de control)

Estos archivos pueden cargarse en Tableau como Text file y relacionarse por `restaurant_key` (n:1).

## QA de KPIs

```bash
python scripts/generate_qa_report.py
```

Salidas en `qa/`:
- `qa_report.md` con BANs, checks de duplicados, outliers y percentiles.
- `series_line.csv`, `series_bars.csv`, `outliers_summary.csv`, `kpis_recalc.csv` como evidencia.

Si se quiere comparar con valores esperados, copiar `qa/expected.json.sample` a `qa/expected.json` y editar los KPI esperados (con una tolerancia ±1 %). La siguiente ejecución indicará OK o FAIL por cada métrica.

## Tableau Desktop

### SQLite
1. Abrir Tableau Desktop y seleccionar `Archivo > Nueva fuente de datos > SQLite`.
2. Elegir `resources/dumps/peya.db`.
3. Relacionar `fact_orders` con `dim_restaurant` por `restaurant_key` (relación n:1).
4. Crear un extract (`Data > Extract`) para mejorar performance.
5. Abrir `tableau/peya-bi-dev-challenge.twbx`.

### CSV
1. Fuente de datos: `Texto (CSV)`.
2. Cargar `resources/csv/fact_orders.csv` y `resources/csv/dim_restaurant.csv`.
3. Relacionar por `restaurant_key`.
4. Asegurarse de que `order_date` y `order_month` queden como Date/Time.

### Parámetros y filtros clave
- `state_name = 'CONFIRMED'` (aplicado en los scripts y replicado en Tableau).
- Umbral de outliers: 1440 minutos (parámetro en el dashboard para transparencia).
- KPI BANs del último mes: promedio de delivery, órdenes confirmadas y monto en USD.
- Gráficas principales: línea de tiempo de delivery validado y barras apiladas de órdenes confirmadas por país/mes.

## Notebook EDA

- `notebooks/analysis_pre_tableau.ipynb` realiza el perfilado inicial y genera gráficos de soporte.
- Busca automáticamente la base `resources/dumps/peya.db`.
- Guarda las imágenes en `notebooks/eda_artifacts/`.

## Documentación complementaria

- `docs/data_model.md`: describe el modelo dimensional, atributos principales y KPIs soportados.
- `docs/data_quality_model.md`: explica el marco de calidad, checks implementados y sugerencias de expansión.



Ejemplo (macOS / Linux):

```bash
zip -r nombre-apellido-bi-dev-challenge.zip \
  README.md SOLUTION.md requirements.txt \
  src scripts analytics notebooks docs qa resources tableau
```

Verifica después de comprimir que `peya.db` y el `.twbx` estén incluidos y que los scripts se ejecuten correctamente siguiendo los pasos anteriores.


## Principales hallazgos

- Tasa de confirmación global superior a 90 por ciento con outliers en delivery controlados (ninguno > 1440 min tras el filtrado).
- Uruguay y Brasil concentran la mayor parte del monto local en julio 2021, mientras que Paraguay presenta bajo volumen y requiere seguimiento.
- Promedio de delivery inferior a 11 minutos en todos los países al cierre del período, con benchmarks claros para comparar contra el SLA propuesto.
- Los checks de calidad confirmaron ausencia de duplicados y completitud de tasas de conversión USD.

## Recomendaciones

- Materializar `dim_user` y `dim_date` para analytics de retención y calendarios extendidos.
- Versionar histórico de tasas FX para movimientos retroactivos.
- Automatizar el pipeline con un orquestador (como Airflow) reutilizando estos scripts.
