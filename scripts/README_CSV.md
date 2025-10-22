# Exportación de tablas SQLite a CSV (para Tableau)

Este módulo ofrece dos variantes reproducibles (Python y Bash) para exportar tablas desde `resources/dumps/peya.db` a archivos CSV en `resources/csv/`.

## Entradas
- Base SQLite: `resources/dumps/peya.db`
- Tablas a exportar:
  - `fact_orders`
  - `dim_restaurant`
  - `dq_check_results`

## Salidas
- Directorio: `resources/csv/`
  - `fact_orders.csv`
  - `dim_restaurant.csv`
  - `dq_check_results.csv`
  - `validation_orders_confirmed_by_country_month.csv` (query de validación)

Formato: UTF-8, separador coma, con encabezados, sin índice. No se alteran formatos de fechas en el export.


---

## Opción 1 - Python (pandas + sqlite3)
Requisitos: Python 3.8+ y `pip install -r requirements.txt` 

Comando:
```bash
python scripts/export_sqlite_to_csv.py --db resources/dumps/peya.db --out resources/csv
```


## Opción 2 - Bash (sqlite3 CLI, sin dependencias Python)
Requisitos: `sqlite3` instalado

Comandos:
```bash
chmod +x scripts/export_sqlite_to_csv.sh
scripts/export_sqlite_to_csv.sh resources/dumps/peya.db resources/csv
```

---

## Verificación de filas y conexión en Tableau
- Cada CSV incluye encabezados y ≥1 fila cuando la tabla existe.
- Conectar en Tableau: "Text file" --> seleccionar cada CSV. Relacionar `fact_orders` con `dim_restaurant` por `restaurant_key` (n:1). `dq_check_results` se puede usar como fuente separada para una hoja de calidad.

## Estructura esperada
```
/resources/dumps/peya.db
/resources/csv/fact_orders.csv
/resources/csv/dim_restaurant.csv
/resources/csv/dq_check_results.csv
/scripts/export_sqlite_to_csv.py
/scripts/export_sqlite_to_csv.sh
/scripts/README_CSV.md
```

## Notas
- Los scripts crean el directorio de salida si no existe.
- La consulta de validación usa `substr(order_date,1,4)||substr(order_date,6,2)` para derivar `yearmonth` a partir de la fecha en texto.
- Los CSV son estables y portables (UTF-8, coma, headers).

