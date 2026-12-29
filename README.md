# slm_mercado_it

Extrae campos de las ofertas de empleo IT (seniority, años, tecnologías pedidas, idiomas, modalidad, salario…) con un
modelo de lenguaje pequeño. Lee y escribe en el data warehouse que modela
[`modelos_mercado_it`](https://github.com/paccco/modelos_mercado_it).

**Estado:** solo está el evaluador, que sirve para elegir modelo y afinar el prompt. El proceso que lee de silver y
escribe en `bronze.t_slm_extractions_b` viene después.

## Estructura

| Ruta | Qué es |
|---|---|
| `contract/` | Contrato con `modelos_mercado_it`: entrada, salida, reglas, schema v2 y prompt v2 |
| `eval/sample_v1/` | 100 ofertas etiquetadas y revisadas |
| `src/slm_mercado_it/` | Prompt, cliente, validación y medición |

`contract/` y `eval/sample_v1/` son copias de `docs/slm/` de `modelos_mercado_it` (commit `20fd3db`). Si cambia algo,
hay que cambiarlo en los dos repos.

## Evaluar un modelo

Hace falta un servidor con la API de chat de OpenAI y salida forzada con `response_format` (vLLM o llama.cpp).
Reserva unos 12.000 tokens de contexto por petición: el prompt fijo ocupa más de 5.000. Con las ofertas más largas de
producción (16.000 caracteres) hará falta algo más.

```bash
uv sync
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/models:/models:ro" ghcr.io/ggml-org/llama.cpp:server \
  -m /models/<modelo>.gguf -c 12288 -np 1
uv run slm-eval --model <modelo-y-cuantización> --limit 2   # prueba rápida
uv run slm-eval --model <modelo-y-cuantización>             # las 100
uv run slm-eval --rescore runs/<ejecución>                  # vuelve a medir sin llamar al modelo
```

También se puede configurar con `SLM_BASE_URL`, `SLM_MODEL` y `SLM_API_KEY`. Cada ejecución guarda en `runs/` (fuera de
git) las respuestas, `report.json` y `report.md`.

## Cómo se mide

- Una respuesta que no cumple el schema o las reglas del contrato cuenta como fallo en todos sus campos, porque en
  producción se descarta. El informe trae aparte la medida sin aplicar las reglas, para ver qué falla.
- En las ofertas que no son de IT solo cuenta `is_it_job`.
- `Baseline` es lo que se acertaría respondiendo siempre el valor más común: un modelo que no lo supera no aporta nada
  en ese campo.
- Las alternativas se comparan por parejas de tecnologías, no por el número de grupo.

## Desarrollo

```bash
uv run pytest && uv run ruff check .
```

Ramas como en `modelos_mercado_it`: `feat/<tema>` sale de `dev` y vuelve a `dev` por PR; `main` es producción.
