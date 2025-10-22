#!/usr/bin/env bash
# Exporta tablas desde SQLite a CSVs (UTF-8, con encabezados) usando sqlite3 CLI.
# Uso:
#   chmod +x scripts/export_sqlite_to_csv.sh
#   scripts/export_sqlite_to_csv.sh resources/dumps/peya.db resources/csv

set -euo pipefail

DB_PATH=${1:-}
OUT_DIR=${2:-}

if [[ -z "$DB_PATH" || -z "$OUT_DIR" ]]; then
  echo "Uso: $0 <ruta_db.sqlite> <directorio_salida>" >&2
  exit 1
fi

if [[ ! -f "$DB_PATH" ]]; then
  echo "[ERROR] No existe la base: $DB_PATH" >&2
  exit 2
fi

mkdir -p "$OUT_DIR"

table_exists() {
  local tbl="$1"
  local exists
  exists=$(sqlite3 "$DB_PATH" "SELECT 1 FROM sqlite_master WHERE type='table' AND name='$tbl' LIMIT 1;") || true
  if [[ "$exists" == "1" ]]; then
    return 0
  else
    return 1
  fi
}

export_table() {
  local tbl="$1"
  local out_file="$OUT_DIR/$tbl.csv"
  if table_exists "$tbl"; then
    sqlite3 -header -csv "$DB_PATH" "SELECT * FROM $tbl;" > "$out_file"
    local cnt
    cnt=$(sqlite3 "$DB_PATH" "SELECT COUNT(*) FROM $tbl;")
    echo "[OK] Exportado $tbl: $cnt filas → $out_file"
  else
    echo "[WARN] Tabla no encontrada: $tbl"
  fi
}

export_validation() {
  local out_file="$OUT_DIR/validation_orders_confirmed_by_country_month.csv"
  local sql="SELECT country_name, country_code, substr(order_date,1,4)||substr(order_date,6,2) AS yearmonth, SUM(CASE WHEN state_name='CONFIRMED' THEN 1 ELSE 0 END) AS orders_confirmed FROM fact_orders GROUP BY country_name, country_code, yearmonth ORDER BY yearmonth, country_name;"
  if table_exists "fact_orders"; then
    sqlite3 -header -csv "$DB_PATH" "$sql" > "$out_file"
    local cnt
    cnt=$(wc -l < "$out_file" | awk '{print $1}')
    # Restar una por el encabezado si hay datos
    if [[ "$cnt" -gt 0 ]]; then
      cnt=$((cnt-1))
    fi
    echo "[OK] Exportado validación: $cnt filas → $out_file"
  else
    echo "[WARN] No se generó validación: fact_orders no existe"
  fi
}

export_table "fact_orders"
export_table "dim_restaurant"
export_table "dq_check_results"
export_validation

echo "[DONE] Export completado. Directorio: $OUT_DIR"

