# Marco de Calidad de Datos

Para monitorear la salud del modelo de analytics, el flujo materializa un “control plane” dentro de SQLite con dos componentes:

1. Repositorio de checks - Implementado en `src/run_quality_checks.py`. Cada check define:
   - Nombre y descripción de la regla.
   - Consulta SQL que devuelve el valor observado.
   - Comparador y umbral esperado para decidir PASS/FAIL.
   - Severidad (`ERROR` o `WARNING`) según impacto.

2. Tabla de resultados - `dq_check_results` guarda el último resultado de cada check con timestamp.

## Validaciones actuales

- `fact_orders_vs_source_count`: asegura que todas las órdenes de la fuente llegan a la fact. Compara `COUNT(DISTINCT order_id)` en `orders` vs. filas en `fact_orders`.
- `fact_orders_null_restaurant_key`: mapea problemas de dimensión. Cuenta filas sin `restaurant_key`.
- `fact_orders_negative_amounts`: evita montos negativos por corrupción.
- `fact_orders_missing_usd_conversion`: verifica enriquecimiento FX. Monto local > 0 pero USD faltante.
- `fact_orders_delivery_time_outliers`: detecta tiempos de entrega > 24h.

Como los resultados persisten en SQLite, se pueden visualizar junto a los KPI de negocio en Tableau, alineando data governance quality con la operación del día a día.
