# Dependency licenses

Refract is licensed under **AGPL-3.0**. Every dependency must be license-compatible and
is recorded here before use.

Inventory generated on 2026-12-20 and updated 2026-12-27 from the resolved environments
(`backend/uv.lock`, `frontend/pnpm-lock.yaml`). Transitive packages are grouped by
license; re-run the audit commands at the bottom when dependencies change.

## Compatibility notes

All licenses listed below are OSI-approved or otherwise AGPL-3.0-compatible in the way
they are used:

- **MIT, BSD-2-Clause, BSD-3-Clause, ISC, MIT-0, Apache-2.0, PSF-2.0, Python-2.0,
  BlueOak-1.0.0, 0BSD, Zlib, CC0-1.0**: permissive; compatible.
- **MPL-2.0** (`certifi`, `pathspec`, `hypothesis` dev-only): file-level weak copyleft;
  used unmodified as dependencies, compatible with AGPL-3.0.
- **LGPL-3.0-only** (`psycopg`, `psycopg-binary`): dynamically imported dependency;
  LGPL-3.0 is compatible with GPL/AGPL-3.0 and can be swapped (e.g. psycopg-c) with
  source available from PyPI.
- **CC-BY-4.0** (`caniuse-lite`): browser-compatibility data used at build time only;
  attribution is via the package and this record.
- **MIT OR AFL-2.1** (`simplejson`, transitive via Kaleido): used under the MIT option;
  compatible.
- Container base images: `python:3.12-slim` (Python Software Foundation License, Debian
  packages), `node:20-alpine` (MIT, Alpine packages), `postgres:16-alpine` (PostgreSQL
  License, Alpine packages), `ghcr.io/astral-sh/uv` (uv is Apache-2.0/MIT dual-licensed;
  builder stage only).
- **Chromium and fonts (runtime image):** Debian `chromium` (BSD-3-Clause and
  third-party permissive licenses) is installed as a separate system program used by
  Kaleido for headless static graph rendering; it is not linked into Refract.
  `fonts-liberation` is installed under the SIL Open Font License 1.1 for text
  rendering in exported images; both are AGPL-3.0-compatible as used here.
- **Grid library:** `@glideapps/glide-data-grid` 6.0.3 (MIT) selected in ADR 0002;
  no commercial/Enterprise features are used.
- **Graphing libraries:** `plotly` 6.9.0 and its `narwhals` 2.31.0 dependency (MIT) build
  Plotly figure JSON in Python; `plotly.js-dist-min` 4.3.1 (MIT) renders those figures in
  the browser. `kaleido` 1.5.2 (MIT) renders PNG/SVG/PDF exports through headless
  Chromium, with MIT-licensed `choreographer`, `logistro`, and `platformdirs`
  dependencies plus `simplejson` (MIT OR AFL-2.1, used under MIT). See ADRs 0005 and
  0006. Update this file before each addition.
- **Scientific Python:** NumPy, SciPy, statsmodels, and pandas are BSD-3-Clause
  (NumPy ships permissive bundled components under BSD-3-Clause/0BSD/MIT/Zlib/CC0-1.0);
  patsy and wrapt are BSD-2-Clause; formulaic and interface-meta are MIT;
  python-dateutil is BSD-3-Clause; tzdata is Apache-2.0; Hypothesis is MPL-2.0 and
  test-only. R is used only to generate committed golden fixtures (GPL R packages are
  test tooling, not distributed or linked with Refract). Update this file before each
  addition.

## Backend (Python) — direct dependencies

| Package | Version | License |
| --- | --- | --- |
| fastapi | 0.168.3 | MIT |
| uvicorn | 0.58.0 | BSD-3-Clause |
| pydantic | 2.14.4 | MIT |
| pydantic-settings | 2.16.4 | MIT |
| SQLAlchemy | 2.1.10 | MIT |
| alembic | 1.20.1 | MIT |
| psycopg[binary] | 3.3.10 | LGPL-3.0-only |
| argon2-cffi | 25.1.0 | MIT |
| numpy | 2.5.5 | BSD-3-Clause (bundled permissive licenses) |
| scipy | 1.18.1 | BSD-3-Clause |
| statsmodels | 0.15.0 | BSD-3-Clause |
| plotly | 6.9.0 | MIT |
| kaleido | 1.5.2 | MIT |
| openpyxl | 3.1.5 | MIT |
| pytest (dev) | 8.4.2 | MIT |
| httpx (dev) | 0.29.0 | BSD-3-Clause |
| ruff (dev) | 0.17.8 | MIT |
| mypy (dev) | 1.20.2 | MIT |
| hypothesis (dev) | 6.177.1 | MPL-2.0 |
| scipy-stubs (dev) | 1.18.1.1 | BSD-3-Clause |

## Backend — resolved dependencies (grouped by license)

All 66 resolved backend distributions (direct and transitive) fall into these groups:

- **MIT (34):** alembic, annotated-doc, annotated-types, anyio, argon2-cffi,
  argon2-cffi-bindings, choreographer, fastapi, formulaic, h11, httptools, iniconfig,
  interface-meta, kaleido, librt, logistro, Mako, mypy, mypy_extensions, narwhals,
  platformdirs, plotly, pluggy, pydantic, pydantic-settings, pydantic_core, pytest,
  PyYAML, ruff, SQLAlchemy, typing-inspection, uvloop, watchfiles
- **BSD-3-Clause (17):** click, httpcore, httpx, idna, MarkupSafe, numpy-typing-compat,
  optype, pandas, pycparser, python-dateutil, python-dotenv, scipy, scipy-stubs,
  starlette, statsmodels, uvicorn, websockets
- **BSD-2-Clause (3):** Pygments, patsy, wrapt
- **LGPL-3.0-only (2):** psycopg, psycopg-binary
- **MPL-2.0 (3):** certifi, hypothesis, pathspec
- **Apache-2.0 (3):** opentelemetry-api, sortedcontainers, tzdata
- **Apache-2.0 OR BSD-2-Clause (1):** packaging
- **MIT-0 (1):** cffi
- **PSF-2.0 (1):** typing_extensions
- **MIT OR AFL-2.1 (1):** simplejson
- **Composite permissive (1):** numpy (BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0)

Full resolved versions are pinned in `backend/uv.lock`.

## Frontend (JavaScript/TypeScript) — direct dependencies

| Package | Version | License |
| --- | --- | --- |
| react | 18.3.1 | MIT |
| react-dom | 18.3.1 | MIT |
| react-router-dom | 6.30.6 | MIT |
| @tanstack/react-query | 5.108.9 | MIT |
| @glideapps/glide-data-grid | 6.0.3 | MIT |
| plotly.js-dist-min | 4.3.1 | MIT |
| vite (dev) | 5.4.21 | MIT |
| typescript (dev) | 5.9.3 | Apache-2.0 |
| eslint (dev) | 9.39.5 | MIT |
| @eslint/js (dev) | 9.39.5 | MIT |
| typescript-eslint (dev) | 8.76.0 | MIT |
| @vitejs/plugin-react (dev) | 4.7.0 | MIT |
| eslint-plugin-react-hooks (dev) | 5.2.0 | MIT |
| eslint-plugin-react-refresh (dev) | 0.4.26 | MIT |
| globals (dev) | 15.15.0 | MIT |

## Frontend — transitive dependencies (resolved, grouped by license)

- **MIT (~171):** @babel/*, @esbuild/linux-x64, @eslint-community/*, @eslint/eslintrc,
  @glideapps/glide-data-grid, @jridgewell/*, @linaria/*, @remix-run/router,
  @rolldown/pluginutils, @rollup/rollup-linux-x64-*, @tanstack/query-core,
  @types/babel__*, @types/estree, @types/json-schema, @types/prop-types, @types/react,
  @types/react-dom, @typescript-eslint/*, @vitejs/plugin-react, acorn, acorn-jsx, ajv,
  ansi-styles, balanced-match, brace-expansion, browserslist, callsites, chalk,
  color-convert, color-name, concat-map, convert-source-map, cross-spawn, csstype,
  debug, deep-is, esbuild, escalade, escape-string-regexp, eslint, eslint-plugin-*,
  fast-deep-equal, fast-json-stable-stringify, fast-levenshtein, fdir, file-entry-cache,
  find-up, flat-cache, gensync, globals, has-flag, ignore, import-fresh, imurmurhash,
  is-extglob, is-glob, js-tokens, js-yaml, jsesc, json-buffer, json-schema-traverse,
  json-stable-stringify-without-jsonify, json5, keyv, levn, locate-path, lodash,
  lodash.merge, loose-envify, marked, ms, nanoid, natural-compare, node-releases,
  optionator, p-limit, p-locate, parent-module, path-exists, path-key, picomatch,
  plotly.js-dist-min, postcss, prelude-ls, punycode, react, react-dom,
  react-number-format, react-refresh, react-responsive-carousel, react-router,
  react-router-dom, resolve-from, rollup, scheduler, shebang-command, shebang-regex,
  strip-json-comments, supports-color, tinyglobby, ts-api-utils, type-check,
  typescript-eslint, update-browserslist-db, vite, word-wrap, yocto-queue
- **Apache-2.0 (13):** @eslint/config-array, @eslint/config-helpers, @eslint/core,
  @eslint/object-schema, @eslint/plugin-kit, @humanfs/core, @humanfs/node,
  @humanfs/types, @humanwhocodes/module-importer, @humanwhocodes/retry,
  baseline-browser-mapping, eslint-visitor-keys, typescript
- **ISC (10):** electron-to-chromium, flatted, glob-parent, isexe, lru-cache, minimatch,
  picocolors, semver, which, yallist
- **BSD-2-Clause (6):** eslint-scope, espree, esrecurse, estraverse, esutils, uri-js
- **BlueOak-1.0.0 (2):** @isaacs/nonrecursive-glob-match, minimatch (11.0.19)
- **BSD-3-Clause (2):** esquery, source-map-js
- **0BSD (1):** tslib
- **Python-2.0 (1):** argparse
- **CC-BY-4.0 (1):** caniuse-lite (build-time browser data)

Full resolved versions are pinned in `frontend/pnpm-lock.yaml`.

## Re-running the audit

```bash
# Backend: list installed distributions and licenses
cd backend && uv run python -c "import importlib.metadata as m; [print(d.metadata.get('Name'), d.version, d.metadata.get('License-Expression') or d.metadata.get('License')) for d in m.distributions()]"

# Frontend: inspect resolved package licenses (example with pnpm)
cd frontend && pnpm licenses list --json
```
