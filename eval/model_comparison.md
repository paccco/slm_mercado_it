# Comparativa de modelos

**Sin resultados todavía.** Cada modelo ocupa una columna, y solo se añade si:

- se ha evaluado con las 100 ofertas de `sample_v1` (`"offers": 100` en `score`, dentro de `report.json`);
- usa el prompt v2 y el schema v2, como los demás de la tabla;
- los números salen de la primera parte de `report.md`, la que aplica las reglas del contrato.

`Baseline` es lo que se acierta respondiendo siempre el valor más común de la muestra. Sale de las etiquetas, no de un
modelo.

| | Baseline | _modelo y cuantización_ |
|---|---|---|
| Respuestas válidas | – | |
| `is_it_job` | 88,0 % | |
| `seniority` | 52,3 % | |
| `years_experience_min` | 40,9 % | |
| `years_experience_max` | 85,2 % | |
| `work_modes` | 34,1 % | |
| `onsite_days_per_week` | 77,3 % | |
| `education.min_level` | 58,0 % | |
| `education.requirement` | 59,1 % | |
| `education.accepts_equivalent_experience` | 80,7 % | |
| `salary` | 72,7 % | |
| `technologies.requirement` | 71,2 % | |
| `new_technologies` (F1) | – | |
| `new_technologies+requirement` (F1) | – | |
| `alternative_pairs` (F1) | – | |
| `languages` (F1) | – | |
| `languages+level+requirement` (F1) | – | |
| Hardware y segundos por oferta | – | |

`is_it_job` se mide en las 100 ofertas y el resto en las 88 que son de IT.
