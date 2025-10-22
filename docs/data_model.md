# Modelo Dimensional (Resumen)

Este modelo toma las tablas `orders` y `users` y las organiza en star schema pensada para ops-analytics de las órdenes y performance del marketplace.

## Entidades Clave

- Fact: `fact_orders`
  - Granularidad: una fila por orden (`order_id` en `orders`).
  - Métricas: `order_amount_local`, `order_tax_amount_local`, `order_total_local`, `order_amount_usd`, `order_line_qty`, `delivery_time_minutes`.
  - Tiempo: `order_date`, `delivered_date`, `order_date_id`, `delivered_date_id`, `order_yearmonth`.
  - Descriptivos: `state_name`, `country_code`, `country_name`, `city`, `currency_code`.
  - FK: `restaurant_key` --> `dim_restaurant` (clave sustituta). `user_id` queda como natural (se puede modelar `dim_user` a futuro con el mismo patrón que restaurantes).

- Dimensión: `dim_restaurant`
  - Clave sustituta: `restaurant_key`.
  - Clave natural: `restaurant_nk` (nombre + dirección + ciudad + país, normalizados).
  - Atributos: nombre, categoría, dirección, ciudad, país (código/nombre), `is_active`.
  - Permite segmentar la fact por metadatos del restaurante y geografía sin releer la fuente.

- Dimensión: `dim_exchange_rate`
  - Granularidad: última tasa de cambio por moneda (base USD) desde Open Exchange Rates.
  - Atributos: `rate`, `inverse_rate`, `rate_date`, `ingested_at`.
  - Habilita convertir montos locales a USD para comparabilidad entre países.

Dimensiones opcionales (mismo patrón):
- `dim_user` desde `users` (segmentación por categoría de usuario).
- `dim_date` para enriquecer calendario (feriados, semana ISO, etc.).
- `dim_geography` para separar atributos geo y reutilizarlos con otras facts.

## Catálogo de KPI

1. Volumen e ingresos de órdenes
   - `orders_qty`, `orders_amount_local`, `orders_amount_usd` agregados desde `fact_orders`.
   - Cortes por `country_name`, `city`, `order_yearmonth`.

2. Restaurantes de alto valor (Uruguay)
   - Cantidad de restaurantes por `restaurant_category` con ingresos mensuales (`order_total_local`) > 1000 en abril 2021.

3. Cadencia de recompra
   - Días promedio entre órdenes por usuario (ventanas), filtrando `total_orders >= 5` y promedio > 20 días.

4. Eficiencia de fulfilment
   - `AVG(delivery_time_minutes)` por país y mes, base del gráfico de Tableau.

Estos KPI cubren crecimiento e indicadores operativos: ingresos, performance de comercios, loyalty de usuarios y SLA. Al derivar todos de `fact_orders`, una sola fuente en Tableau alcanza para las vistas.

## Orden de Carga

1. `python -m src.load_exchange_rates` — refresca `dim_exchange_rate`.
2. `python -m src.load_dim_restaurant` — (re)construye `dim_restaurant`.
3. `python -m src.load_fact_orders` — genera la fact analítica.
4. `python -m src.run_quality_checks` — escribe el estado de calidad en `dq_check_results`.

La fact depende de las dimensiones para claves y tipos de cambio. Todos los scripts son idempotentes, es decir que al reejecutarlos se recrean las tablas de destino.
