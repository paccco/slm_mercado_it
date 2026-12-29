# slm_mercado_it

Extrae campos de las ofertas de empleo IT con un modelo de lenguaje pequeño. Lee
`silver.int_offer_slm_inputs__prepared` y escribe `bronze.t_slm_extractions_b` en MotherDuck; el resto del data
warehouse es de [`modelos_mercado_it`](https://github.com/paccco/modelos_mercado_it) (dbt).

**Estado:** solo existe el evaluador (`slm-eval`), que no se conecta a MotherDuck. No proceses ofertas en bloque hasta
haber elegido modelo con las cifras de la muestra.

## Dónde está cada cosa
- `contract/contract.md`: entrada, salida, reglas de validación y calendario. Léelo antes de tocar el proceso.
- `contract/prompt_v<n>.md`: única copia del prompt; el código lo lee de ahí. Si un cambio altera las respuestas,
  crea la versión siguiente y sube `prompt_version`.
- `eval/sample_v1/`: 100 ofertas con su etiqueta, revisadas por Pacc. No cambies una etiqueta sin su visto bueno.
- `README.md`: cómo evaluar un modelo y cómo se mide.

## Comandos
```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check src tests .claude
uv run slm-eval --model <modelo-y-cuantización> --limit 2
```
No lances `ruff format .`: también da formato a los `.md`, y `contract/` y `eval/` tienen que seguir idénticos al original.

## Reglas
- **Nunca escribas en `db_prod`.** Se trabaja en `db_dev`; producción la lanza Pacc con el token de `sa_prod`. La
  base de datos se elige con `MOTHERDUCK_DATABASE`, nunca fija en el código.
- `contract/` y `eval/sample_v1/` son copias de `docs/slm/` de `modelos_mercado_it`: un cambio va en los dos repos.
- Portable entre nubes: nada de servicios propios de AWS en la lógica. El modelo se llama por la API compatible con
  OpenAI, con `response_format` (vLLM quitó `guided_json` en la 0.12).
- Secretos solo en `.env` (fuera de git). Para usarlos: `uv run --env-file .env <comando>`. No los leas ni los imprimas.
- Código e identificadores en inglés; comentarios, documentación y commits en español.
- Ramas: gitflow. `feat/<tema>` sale de `dev` y vuelve a `dev` por PR; `release/<versión>` va de `dev` a `main` y a
  `dev`; `hotfix/<tema>` sale de `main` y va a los dos. Nunca commit ni push a `main`.

## Hooks activos (`.claude/hooks/`)
- `guard_prod.py`: bloquea `MOTHERDUCK_DATABASE=db_prod` y el SQL de escritura contra `db_prod`. Solo ve el texto del
  comando, no lo que haga un script ni lo que diga `.env`: la regla vale aunque el hook no salte.
- `guard_git.py`: bloquea commit y push en `main` y los push forzados.
- `guard_secrets.py`: bloquea leer `.env` y `~/.aws`, e imprimir tokens.
- `post_edit.py`: `ruff` al guardar un `.py`.

Miran el texto del comando entero, así que un mensaje de commit que cite esos patrones también se bloquea: escríbelo en
un fichero y usa `git commit -F` o `gh pr create --body-file`.
