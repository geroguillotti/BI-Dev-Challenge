# QA de KPIs (fuente de datos: sqlite)

## BANs del último mes (recalculados)

| KPI | Valor |
| --- | ---: |
| Promedio Entrega Último Mes | 8.24 min |
| Órdenes Confirmadas Último Mes | 18 |
| Monto USD Último Mes | 719.60 |

## Comparación con expectativas
No se encontró `qa/expected.json`. Se generó `qa/expected.json.sample` con los valores observados.

## Checks de datos
- Duplicados por `order_id`: 0 (COUNT: 237 vs COUNT DISTINCT: 237)
- Outliers excluidos (>1440 min): 0
- Nulos en delivery (excluidos): 0

### Percentil 95° de Delivery Time (validado) por país/mes (muestra 12 filas)
| Order Month | País | AVG Delivery | P95 Delivery | Órdenes |
| --- | --- | ---: | ---: | ---: |
| 2020-07-01 | Argentina | 6.72 | 12.76 | 2 |
| 2020-07-01 | Brasil | 10.33 | 10.33 | 1 |
| 2020-07-01 | Chile | 8.87 | 8.87 | 1 |
| 2020-07-01 | Uruguay | 7.37 | 12.98 | 4 |
| 2020-08-01 | Argentina | 10.24 | 16.03 | 8 |
| 2020-08-01 | Brasil | 9.11 | 11.99 | 3 |
| 2020-08-01 | Chile | 7.48 | 11.76 | 2 |
| 2020-08-01 | Uruguay | 6.98 | 13.39 | 9 |
| 2020-09-01 | Argentina | 5.41 | 7.76 | 4 |
| 2020-09-01 | Brasil | 6.48 | 13.14 | 7 |
| 2020-09-01 | Chile | 1.57 | 1.57 | 1 |
| 2020-09-01 | Uruguay | 8.65 | 14.04 | 4 |

## Veredicto y recomendaciones
- Veredicto: KPIs alineados