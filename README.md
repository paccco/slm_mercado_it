# slm_mercado_it

Proyecto en desarrollo para extraer datos estructurados del texto de las ofertas de empleo IT con un modelo de lenguaje
pequeño (SLM): seniority, años de experiencia, tecnologías obligatorias y deseables, idiomas, modalidad y salario. Completará
el análisis de [modelos_mercado_it](https://github.com/paccco/modelos_mercado_it), que hoy detecta las tecnologías con regex.

**Estado:** la extracción todavía no está hecha. Lo que funciona es el evaluador, que mide cuánto acierta un modelo. Faltan
elegir el modelo y construir el proceso que tratará todas las ofertas.

**100 ofertas** etiquetadas y revisadas una a una · **11 campos y 5 listas** medidos por separado · **84 tests**

| Repo | Qué hace |
|---|---|
| [estudio_mercado_its](https://github.com/paccco/estudio_mercado_its) | Ingesta: scraper diario, S3 y carga en bronze |
| [modelos_mercado_it](https://github.com/paccco/modelos_mercado_it) | Modelado: silver y gold |
| **slm_mercado_it** (este) | Extracción con IA (en desarrollo) |

## El problema

Una regex encuentra la palabra "Python", pero no entiende qué dice la oferta de ella. No resuelve:

- **Si es obligatoria o deseable.** En la muestra, 207 de las 719 tecnologías que detecta la regex (29 %) no son un
  requisito: son deseables, solo se mencionan o ni siquiera son esa tecnología.
- **Las alternativas.** "Power BI o Tableau" pide una de las dos, no las dos.
- **Lo que no está en su diccionario.** Las 100 ofertas nombran otras 489 tecnologías, contando cada una por oferta.
- **Seniority, años, estudios, idiomas y modalidad**, que cada oferta escribe a su manera.

**Por qué un modelo pequeño.** Por volumen, por coste y para no depender de una nube. Son unas 50.600 entradas distintas y 52 millones de tokens de histórico (estimación del
13 de diciembre de 2026), y cada día llegan ofertas nuevas. La tarea es acotada, con un JSON de forma fija, y un modelo
pequeño se puede ejecutar en una GPU propia o alquilada en cualquier nube. Queda por demostrar que acierte lo suficiente:
para eso está el evaluador.

## Ejemplo

Fragmento de la oferta [092](eval/sample_v1/offers/092.md):

> Requisitos imprescindibles:
> - Más de 3 años de experiencia como Data Analyst.
> - […]
> - Amazon QuickSight avanzado o, en su defecto, experiencia equivalente con Power BI, Qlik Sense, QlikView o Tableau.
> - […]
> - Inglés C1.
>
> Tecnologías y conocimientos valorables:
> - […]
> - Java.
>
> Modalidad: 100 % remoto.

La regex devuelve una lista plana en la que Java y Power BI pesan lo mismo. Esto es parte del JSON correcto,
[la etiqueta revisada](eval/sample_v1/labels/092.json), no la respuesta de un modelo. Faltan, entre
otros campos, Python, SQL, Pandas y Spark:

```json
{
  "seniority": "unknown",
  "years_experience_min": 3,
  "technologies": [
    {"name": "Java", "requirement": "nice_to_have", "alternative_group": null},
    {"name": "Power BI", "requirement": "required", "alternative_group": 1},
    {"name": "Tableau", "requirement": "required", "alternative_group": 1}
  ],
  "new_technologies": [
    {"name": "Amazon QuickSight", "requirement": "required", "alternative_group": 1},
    {"name": "Qlik Sense", "requirement": "required", "alternative_group": 1},
    {"name": "QlikView", "requirement": "required", "alternative_group": 1}
  ],
  "languages": [{"language": "en", "level": "C1", "requirement": "required"}],
  "work_modes": ["remote"]
}
```

El mismo `alternative_group` significa que basta con una de ellas.

## Cómo encaja

```mermaid
flowchart LR
    IN[("silver.int_offer_slm_inputs__prepared<br/>título, texto y tecnologías de la regex")]
    subgraph hoy["Funciona"]
        S["Muestra<br/>100 ofertas etiquetadas"] --> E["slm-eval"]
        M["Modelo<br/>vLLM o llama.cpp"] <-->|"prompt y JSON forzado"| E
        E --> V["Validación<br/>schema y reglas"] --> R["report.md<br/>acierto por campo"]
    end
    subgraph pendiente["Pendiente"]
        P["Proceso por lotes<br/>con caché"] --> OUT[("bronze.t_slm_extractions_b")]
        OUT --> G["gold en modelos_mercado_it"]
    end
    IN -.-> P
    R -.->|"elige el modelo"| P
```

| Funciona | Pendiente |
|---|---|
| Contrato, schema v2 y prompt v2 | Comparar modelos con las 100 ofertas |
| Muestra de 100 ofertas revisada | Elegir modelo y afinar el prompt |
| Evaluador, tests y CI | Proceso que lee de silver y escribe en `bronze.t_slm_extractions_b` |

## Cómo se hizo la muestra

1. **Sorteo.** Son 100 ofertas repartidas por portal e idioma: 68 de LinkedIn, 24 de Glassdoor y 8 de Indeed; 44 en español
   y 56 en inglés. Incluye a propósito casos difíciles: 26 con nombres ambiguos (Go, Oracle, R, Spring, Swift) y 7 en las
   que la regex no detectaba nada. Por eso no representa el mercado: sirve para medir modelos.
2. **Etiquetas propuestas por Claude**, siguiendo las reglas del prompt.
3. **Revisión mía, una a una.** Aprobé 78 y dejé notas en 22. Las notas se aplicaron o resolvieron, y varias se
   extendieron a toda la muestra.

Las decisiones y las notas están en
[`docs/slm/eval/sample_v1/`](https://github.com/paccco/modelos_mercado_it/tree/dev/docs/slm/eval/sample_v1) de
modelos_mercado_it. Como las propuso un modelo, las etiquetas pueden conservar algún sesgo suyo que la revisión no viera.

## Resultados

Todavía no hay. Solo se publicarán evaluaciones con las 100 ofertas: las pruebas hechas hasta ahora usan 2 y solo
comprueban que el evaluador funciona. La [tabla comparativa](eval/model_comparison.md) está preparada, con el mínimo que
cada modelo tiene que superar en cada campo.

## Decisiones

**El SLM completará la regex, no la sustituirá.** Recibirá la lista que detectó la regex y clasificará cada tecnología. Las
que falten irán aparte, en `new_technologies`, y no entrarán solas en el diccionario.

**JSON forzado y validado.** El servidor solo puede responder con la forma del schema. Las reglas que el schema no expresa
se comprueban después. Una respuesta que las incumple cuenta como fallo en todos sus campos, porque en producción se
descartaría.

**API compatible con OpenAI, sin servicios propios de una nube.** Permite cambiar de vLLM a llama.cpp, o de proveedor, sin
tocar la lógica.

**Seniority solo si la oferta dice el nivel.** Descarté deducirlo de los años de experiencia: sería inventar un dato que la
oferta no da. Por eso 46 de las 88 ofertas de IT llevan `unknown`.

## Evaluar un modelo

Hace falta [uv](https://docs.astral.sh/uv/) y un servidor con la API de chat de OpenAI y salida forzada con
`response_format`. Este ejemplo usa llama.cpp en Docker, con un modelo GGUF descargado en `models/`.

```bash
uv sync
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/models:/models:ro" ghcr.io/ggml-org/llama.cpp:server \
  -m /models/<modelo>.gguf -c 12288 -np 1
```

Y en otra terminal:

```bash
uv run slm-eval --model <modelo-y-cuantización> --limit 2   # prueba rápida
uv run slm-eval --model <modelo-y-cuantización>             # las 100
uv run slm-eval --rescore runs/<ejecución>                  # vuelve a medir sin llamar al modelo
```

Reserva unos 12.000 tokens de contexto por petición: el prompt fijo ocupa más de 5.000. Con las ofertas más largas de
producción (16.000 caracteres) hará falta algo más.

También se puede configurar con `SLM_BASE_URL`, `SLM_MODEL` y `SLM_API_KEY`. Cada ejecución guarda en `runs/` (fuera de
git) las respuestas, `report.json` y `report.md`.

### Cómo se mide

- El informe trae aparte la medida sin aplicar las reglas del contrato, para ver qué falla.
- En las ofertas que no son de IT solo cuenta `is_it_job`.
- `Baseline` es lo que se acertaría respondiendo siempre el valor más común: un modelo que no lo supera no aporta nada
  en ese campo.
- Las alternativas se comparan por parejas de tecnologías, no por el número de grupo.

## Estructura y desarrollo

| Ruta | Qué es |
|---|---|
| `contract/` | Contrato con `modelos_mercado_it`: entrada, salida, reglas, schema v2 y prompt v2 |
| `eval/sample_v1/` | 100 ofertas etiquetadas y revisadas |
| `eval/model_comparison.md` | Tabla comparativa de modelos |
| `src/slm_mercado_it/` | Prompt, cliente, validación y medición |

`contract/` y `eval/sample_v1/` son copias de `docs/slm/` de `modelos_mercado_it`. Si cambia algo,
hay que cambiarlo en los dos repos.

```bash
uv run pytest && uv run ruff check .
```

Ramas como en `modelos_mercado_it`: `feat/<tema>` sale de `dev` y vuelve a `dev` por PR; `main` es producción.
