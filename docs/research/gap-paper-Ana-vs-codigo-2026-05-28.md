# Gap Analysis — `paper_Ana_corregido.docx` vs. código real

**Fecha**: 2026-05-28
**Insumo paper**: `paper_Ana_corregido.docx` (corrección coautoral de Ana Garis, 2026-05-28) → extraído a `paper_Ana_corregido.extracted.md` con `pandoc` (1664 líneas).
**Código auditado**: `AI-NativeV3-main/` (monorepo, 11 servicios Python + packages compartidos).
**Método**: 4 verificaciones paralelas cluster-por-cluster contra el código real, con evidencia `archivo:línea`. Cada claim del paper clasificado como ✅ implementado / ⚠️ parcial / ❌ ausente / 🔵 diferido-confirmado.
**Género**: sucesor de `ppconarev.md` (paper viejo vs implementación) y de `PlanMejora.md` (PDF entregable vs código), ahora sobre la versión corregida de Ana.

> **Aclaración de fuentes de verdad**: el código es la fuente sobre *qué está implementado*. El paper es la fuente sobre *qué se afirma*. Este documento mapea las divergencias entre ambos. Las rutas `archivo:línea` son relativas a `AI-NativeV3-main/`.

---

## 0. Resumen ejecutivo

La pregunta original fue: *"¿qué elementos le faltan al código respecto de lo expuesto en el paper?"*. La respuesta es contraintuitiva y **buena para la tesis**:

- **El núcleo del Modelo N4 está completo y verificado**: CTR criptográfico, etiquetador N4 v1.2.0, clasificador de árbol explícito con 5 coherencias, 3 categorías, reproducibilidad bit-a-bit, BYOK, Ed25519, RLS, k-anonymity, templates+drift. Todo matchea con evidencia.
- **Los gaps genuinos (paper afirma, código no tiene) están concentrados en la capa de validación estadística (§VII)** — no en la formalización del modelo.
- **El riesgo más serio no es la falta sino la divergencia inversa**: en varios puntos **el código hace MÁS de lo que el paper dice** (CCD, Pyodide), lo que genera inexactitudes factuales que un comité doctoral puede marcar abriendo el repositorio.

**Prioridad de acción para la defensa**:

| Prioridad | Acción | Tipo |
|---|---|---|
| **P0** | Implementar **AC1 de Gwet + CI 95%** en `kappa_analysis.py` | Código acotado |
| **P0** | Reconciliar redacción de **CCD-piloto-1** (§IV-E) y **Pyodide** (§V-B) en el paper | Redacción |
| **P1** | Arreglar bug **`overuse`** en el contrato del evento CTR | Bug runtime |
| **P1** | Reformular claim **"LABELER_VERSION viaja en cada evento del CTR"** (§VII-B) | Redacción |
| **P2** | Selector intercoder, orquestador 3-pares, `has_drift` longitudinal, 1000→2000 sintéticos | Cierre operativo |

---

## 1. 🔴 Gaps genuinos — el paper afirma, el código NO lo tiene

Todos en la capa de validación estadística (§VI–VII). Ninguno toca la formalización del modelo.

| # | El paper afirma (§) | Estado en código | Evidencia | Gravedad |
|---|---|---|---|---|
| 1 | **AC1 de Gwet** como estadístico complementario robusto a prevalencia asimétrica (§VII-A) | ❌ **Ausente por completo** | `packages/platform-ops/.../kappa_analysis.py` calcula Cohen's κ + Po + Pe + matriz de confusión + interpretación Landis-Koch; búsqueda exhaustiva: cero matches de AC1/Gwet | **ALTA** |
| 2 | **κ con intervalo de confianza al 95%** (Tabla V + §VII-A textual) | ❌ **No se computa varianza ni CI** | Mismo archivo; no hay cálculo de error estándar ni IC | **ALTA** |
| 3 | **`select-intercoder-corpus.py`** — selector estratificado (200 eventos / 50 episodios) | ❌ **Especificado en ADR-046, nunca construido** | No existe el archivo ni referencias a él | MEDIA |
| 4 | **3 pares de kappa** reportados juntos (Clasif-vs-A1, vs-A2, A1-vs-A2) (§VII-A) | ⚠️ Solo computa **un par por llamada** | `KappaRating` es par único rater_a/rater_b; endpoint `POST /api/v1/analytics/kappa` envuelve un solo par; falta orquestación de los 3 | MEDIA |
| 5 | **Análisis de potencia n=64/grupo** (Cohen, d≥0,5, 80%, α=0,05) (§VI-B) | ❌ **Solo narrativa del paper** | Sin `statsmodels`/G*Power/notebook; n=64 existe solo como parámetro de diseño | BAJA (legítimo) |

### Detalle crítico — AC1 de Gwet (#1)

El paper lo presenta como **la respuesta anticipada al revisor** que objete que el kappa es sensible a la prevalencia (paradoja de Feinstein & Cicchetti, §VII-A):

> *"el protocolo reporta, junto al kappa de Cohen con su intervalo de confianza al 95%, dos estadísticos complementarios por cada par de anotadores: la proporción de acuerdo observado (Po) ... y el coeficiente AC1 de Gwet [10]"*

Estado real: **Po sí está implementado; AC1 no, y el CI tampoco.** Si un evaluador pide ver el AC1 sobre los datos del piloto, el código no lo produce. Es código acotado (la fórmula de AC1 es directa sobre la matriz de confusión) → cerrable en una sesión.

---

## 2. 🟠 Divergencias críticas — el paper dice X, el código dice Y

Más peligrosas que los gaps: son **inexactitudes factuales**, no ausencias declaradas. Un comité que abra el repo las detecta.

### 2.1 CCD-piloto-1: el paper se quedó viejo respecto del clasificador vigente ⚠️ **(la más importante)**

**Paper (§IV-E "Nota operativa sobre CCD" + §V)**:
> *"la clasificación automática del tipo de prompt en categorías epistemológicas —diferida a Eje B post-defensa— **no está implementada** ... los prompts se emiten con **etiqueta uniforme**"* y *"CCD-piloto-1 considera **únicamente las anotaciones explícitas** del estudiante"*.

**Código (contradice)**: desde el fix **v2.0.0 (2026-05-21)**:
- `apps/tutor-service/.../tutor_core.py:342-353` cablea `infer_prompt_kind()` en el camino vivo del CTR.
- `_PROMPT_KIND_MAPPING` mapea `reflective→exploracion`, `neutral→aclaracion_enunciado`, `direct→solicitud_directa`.
- `apps/classifier-service/.../ccd.py:113-144` — `_REFLECTIVE_KINDS` trata `exploracion` y `aclaracion_enunciado` como verbalizaciones reflexivas. CCD **consume prompts + anotaciones**, no solo anotaciones.

**Matiz que mitiga (parcialmente)**: el paper *puede* ser exacto para las **106 clasificaciones históricas** (pre-v2.0.0, annotations-only, con el bug `ccd_orphan_ratio≈1.0`). Pero NO describe el clasificador vigente.

**Acción**: reconciliar la redacción. Dos opciones:
- (a) Aclarar que "CCD-piloto-1" describe el **corpus histórico de 106 clasificaciones**, no el clasificador actual; o
- (b) Actualizar el paper para reconocer que v2.0.0 ya operacionaliza la clasificación de prompts.

⚠️ Nota adicional: los docstrings de `ccd.py:43-74` mantienen la distinción "CCD-piloto-1 vs CCD-conceptual" y afirman que solo `anotacion_creada` está activo — **ese docstring está STALE** respecto del fix v2.0.0 que está más arriba en el mismo archivo (`ccd.py:18-42`). Conviene también limpiar el docstring.

### 2.2 Pyodide: el paper lo da por diferido, pero está activo

**Paper (§V-B)**: *"sandbox client-side de ejecución de código con Pyodide, **diferido al piloto-2** por consideraciones de validación de seguridad"*.

**Código (lo contradice — understatement)**: Pyodide está **completamente implementado y activo**:
- `apps/web-student/src/components/CodeEditor.tsx` — Monaco + Pyodide 0.26.3 desde CDN, ejecuta Python en WASM.
- Renderizado en `apps/web-student/.../EpisodePage.tsx:532`.

**Reconciliación (ADR-033)**: Pyodide-only **es** el enfoque elegido y presente para piloto-1 (tests públicos corren client-side en el browser). Lo que SÍ está diferido a piloto-2 es el **sandbox server-side con aislamiento gVisor para ejecutar tests OCULTOS** (los tests ocultos se guardan como metadata, no se ejecutan).

**Acción**: reformular a — *"Pyodide client-side presente para auto-validación de tests públicos; ejecución aislada server-side de tests ocultos diferida a piloto-2 (ADR-033)"*. El paper conflaciona las dos cosas.

### 2.3 "LABELER_VERSION viaja en cada evento del CTR" — técnicamente inexacto

**Paper (§VII-B)**: *"La versión del etiquetador de niveles (LABELER_VERSION) **viaja en cada evento del CTR**"*.

**Código**: el etiquetador se aplica **en lectura** (invariante ADR-020: `n_level` derivado, NUNCA en payload — agregarlo rompería `self_hash`). `LABELER_VERSION = "1.2.0"` (`event_labeler.py:76`) se expone en la **Classification** (`n_level_distribution()` → `labeler_version`, ~línea 298), NO se almacena en cada evento. Los eventos CTR cargan `classifier_config_hash`/`prompt_system_hash`, nunca `labeler_version`.

**Acción**: defendible por diseño, pero la frase literal es incorrecta. Reformular a *"se aplica en la derivación de niveles en lectura y se versiona en la salida del clasificador"*.

### 2.4 🐛 Bug real destapado: categoría `overuse` no persiste en el CTR

No es divergencia paper↔código, es un **bug del código** que la auditoría encontró:
- `apps/tutor-service/.../guardrails.py:58-65` define **6 categorías** de detección adversa, incluyendo `overuse` (severity 1, ADR-043).
- Pero el contrato del evento `IntentoAdversoDetectadoPayload.category` (`packages/contracts/.../events.py:208-214`) es un `Literal` de **solo 5 categorías** — `overuse` está ausente.
- Como `CTRBaseEvent` usa `extra="forbid"` y modelos frozen, **un evento con `category="overuse"` fallaría la validación Pydantic en runtime**.

**Acción**: agregar `overuse` al `Literal` del payload. Bug de runtime, cerrar en código.

### 2.5 Desajustes menores

| Punto | Paper | Código | Evidencia |
|---|---|---|---|
| Versión corpus guardrails | narrativa cita v1.2.0 (ADR-043) | **v1.3.0** vigente (regex fuzzy, 2026-05-22) | `guardrails.py:56` |
| Exclusión longitudinal | "sin template id / **has_drift**" | excluye solo `template_id IS NULL`; drifted-con-template NO se excluyen | `packages/platform-ops/.../cii_longitudinal.py:92-95` (cero refs a `has_drift`) |
| Episodios sintéticos sensibilidad | "**2000** episodios sintéticos" | `g8a-sensitivity-analysis.py` default = **1000** (acepta `--episodes 2000`, sin artefacto comiteado de 2000) | `scripts/g8a-sensitivity-analysis.py:441`, `RANDOM_SEED=42` ✅ |

---

## 3. 🟢 Confirmado coherente — el código respalda al paper

El núcleo del modelo está sólido y matchea. Verificado con evidencia.

### 3.1 Cognitive Trace Record (CTR) — §V-A
- ✅ `compute_self_hash` y `compute_chain_hash` en runtime (`ctr-service/.../hashing.py`) y en el package auditor (`contracts/.../hashing.py`), fórmulas byte-idénticas.
- ✅ `self_hash` con `ensure_ascii=False`; `chain_hash` orden `self+prev` (`f"{self_hash}{prev}"`).
- ✅ `GENESIS_HASH = "0"*64` consistente en `models/base.py:33` y contracts.
- ✅ Append-only: worker usa `insert(...).on_conflict_do_nothing`, sin UPDATE/DELETE de eventos.

### 3.2 Etiquetador N4 — §IV-B
- ✅ `LABELER_VERSION = "1.2.0"` exacto (`event_labeler.py:76`).
- ✅ Historia v1.0.0/v1.1.0/v1.2.0 documentada (`event_labeler.py:72-75` + docstring 20-55).
- ✅ Función pura `label_event(event_type, payload, context=None)` (`event_labeler.py:135`); cero `n_level` en payloads.
- ✅ Los 4 overrides con constantes exactas:
  - `pasted_external`/`copied_from_tutor` → N4 (`_EDICION_CODIGO_N4_ORIGINS`, línea 111; lógica 151-154).
  - anotación ≤120s desde apertura → N1 (`ANOTACION_N1_WINDOW_SECONDS = 120.0`, línea 80).
  - anotación ≤60s desde respuesta tutor → N4 (`ANOTACION_N4_WINDOW_SECONDS = 60.0`, línea 81; N4 gana sobre N1 en solape).
  - `tests_ejecutados`: `test_count_failed==0` & delta≥60s → N4; si no → N3 (`TESTS_EJECUTADOS_N4_MIN_DELTA_SECONDS = 60.0`, línea 88; lógica 185-201).

> **Nota ontología (Tabla 1)**: los tipos de evento reales son **genéricos** (`lectura_enunciado`, `anotacion_creada`, `edicion_codigo`, `codigo_ejecutado`, `tests_ejecutados`, `prompt_enviado`, `tutor_respondio`, `intento_adverso_detectado`, etc.). La taxonomía fina del paper (p.ej. "pseudocódigo en comentarios", "revisión de invariante", "ejemplos elaborados") es **conceptual**, no operacionalizada como tipos de evento distintos — se mapea a los tipos genéricos o queda como matiz de payload. No es un gap (el paper no afirma que cada ítem sea un tipo de evento), pero conviene tenerlo claro si el comité pregunta por la granularidad real.

### 3.3 Clasificador N4 — §V-B
- ✅ Árbol explícito if/elif/else (`classifier-service/.../tree.py:56-168`), docstring: "Nada de black boxes".
- ✅ **5 coherencias planas**: `CT`/`ct_summary` (`ct.py:97-127`), `ccd_mean` + `ccd_orphan_ratio` (`ccd.py:198-205`), `cii_stability` (Jaccard de prompts consecutivos, `cii.py:74-84`) + `cii_evolution` (pendiente de longitud de prompt, `cii.py:54-63`). Persistidas como columnas separadas (`pipeline.py:153-157`).
- ✅ **3 categorías** con `apropiacion_superficial` como **rama default** (`tree.py`: delegacion_pasiva L96, apropiacion_reflexiva L121, superficial default L150).
- ✅ Explicación textual por clasificación (`reason` + `features['branch']`, `tree.py:100-105,129-135,152-157`; persistido en `Classification.appropriation_reason`).
- ✅ `classifier_config_hash` canónico (`pipeline.py:39-55`: `json.dumps(..., sort_keys=True, ensure_ascii=False, separators=(",",":"))` → sha256).
- ✅ Test golden de reproducibilidad (`tests/unit/test_pipeline_reproducibility.py`).
- ⚠️ **CII longitudinal** (`cii_longitudinal.py:38`, `MIN_EPISODES_FOR_LONGITUDINAL = 3` ✅; group-by `template_id`, orphan skip `template_id is None` L92-95). Gap menor: NO excluye `has_drift` (ver 2.5).
- ⚠️ **CT ratio ≈1:1**: `ct.py:119` `balance = 1.0 - abs(prompt_exec_ratio - 0.5)*2` (pico en 0.5 = 1:1). Es literal inline, no constante nombrada; el docstring lo marca como "operacionalización del implementador, no derivación de literatura cognitiva" — consistente con la "Nota operativa sobre CT" del paper.

### 3.4 Hashes versionados — §VII-B
- ✅ `chunks_used_hash` fórmula **exacta** (`retrieval.py:148-157`): `sha256("|".join(sorted(str(i) for i in ids)).encode("utf-8")).hexdigest()`. Viaja de `prompt_enviado` a `tutor_respondio` del mismo turno (verificado same-turn).
- ✅ `guardrails_corpus_hash` fórmula **exacta** (`guardrails.py:233-249`): `json.dumps({...}, sort_keys=True, ensure_ascii=False, separators=(",",":"))` → sha256. `GUARDRAILS_CORPUS_VERSION` evolutivo (v1.3.0).

### 3.5 Capacidades de plataforma — §V-B
- ✅ **BYOK** AES-256-GCM (`platform-ops/.../crypto.py:28,53`, `MASTER_KEY_SIZE=32`, nonce 12 bytes AEAD) + resolución jerárquica materia→facultad→tenant→env_fallback (`ai-gateway/.../byok.py:178-359`) + sentinel UUID v5 (`byok.py:604-647`).
- ✅ **Ed25519** side-channel (`integrity-attestation-service/.../signing.py:76`; XADD a `attestation.requests` en `ctr-service/.../attestation_producer.py:34,84`, fail-soft, no bloquea cierre). Firma el `final_chain_hash`, independiente de la cadena SHA-256.
- ✅ **RLS** `set_tenant_rls` → `SET LOCAL app.current_tenant` (`platform-ops/.../real_datasources.py:555`); variante bind-param-safe en BYOK (`byok.py:114-129`).
- ✅ **TP templates** auto-instanciación + drift (`academic-service/.../models/operacional.py:258,319` con CHECK `ck_tp_drift_needs_template`; `services/tarea_practica_service.py:91,140-149`).
- ✅ **Generación TP por IA** con prompt versionado (`academic-service/.../routes/tareas_practicas.py:227` POST /generate; prompt `ai-native-prompts/prompts/tp_generator/v1.0.0/system.md`; ADR-036).
- ✅ **Reflexión post-cierre excluida** del feature extraction (`classifier-service/.../pipeline.py:63-68`: `_EXCLUDED_FROM_FEATURES = frozenset({"reflexion_completada", "tp_entregada", "tp_calificada"})`).
- ✅ **k-anonymity** `MIN_STUDENTS_FOR_QUARTILES = 5` con gate "insufficient_data" (`cii_alerts.py:30,47-58`; endpoints `analytics.py:1147-1169`).
- ✅ **Tutor SSE socrático** + guardrails + `intento_adverso_detectado` side-channel (`tutor-service/.../routes/episodes.py:285-307`; `tutor_core.py:375,418`; severity≥3 inyecta refuerzo).

### 3.6 Instrumentos de validación — §VI–VIII
- ✅ **EFA** marcado "Pendiente" (Tabla 6) → matchea: funciones puras KMO/Bartlett/parallel-analysis implementadas (`scripts/factorial-analysis-coherences.py`), pero `main()` levanta `NotImplementedError` (bloqueado por A1, solo `--dry-run`).
- ✅ **3 instrumentos cuasi-experimentales** como **esqueletos técnicos reales con contenido placeholder**, exactamente como declaran los docs del proyecto (`academic-service/.../instrumentos_content.py`, migración `20260517_0001_instrumentos_research.py`, frontend `InstrumentosPage.tsx`):
  - Cuestionario IA previa: schema real, texto `[PLACEHOLDER GARIS]`.
  - Pretest autoeficacia (Lishinski 2016): 12 de 28 ítems placeholder, scoring `v0.1.0-draft`.
  - Test de transferencia: 3 de 5 problemas, `evaluate_*` retorna `False` por diseño ("para no inflar métricas espurias").
- ✅ **Protocolo de entrevistas** Braun & Clarke 2006 documentado (`docs/research/protocolo-entrevistas-piloto.md` v1.0.0 DRAFT).
- ✅ **`reclassify-legacy-106.py`** (acción A1) completo, idempotente, `--dry-run`; requiere DB real del piloto + classifier/ctr-service arriba.

---

## 4. Apéndice — método y trazabilidad

- Extracción: `pandoc "paper_Ana_corregido.docx" -t markdown -o paper_Ana_corregido.extracted.md` (pandoc 3.8.3).
- Verificación: 4 agentes en paralelo, cada uno sobre un cluster (CTR+hashing+labeler / Clasificador+coherencias / Capacidades plataforma / Instrumentos+stats), con búsqueda + lectura directa del código y reporte `archivo:línea`.
- **Caveat institucional**: el `paper_Ana_corregido.docx` aún dice **"piloto UNSL 2026"** y afiliación "Universidad Nacional de San Luis" (§I), pese al cambio masivo UNSL→UTN del 2026-05-20 sobre los `.md`. Es binario, no se editó. Si la versión formal exige consistencia institucional, re-exportar desde los `.md` actualizados. (Esto NO es un gap código↔paper, es consistencia documental — ver bloque "Cambio institucional" en `CLAUDE.md`.)

---

## 5. Checklist de cierre

**Estado al 2026-05-29 (sesión de cierre P0/P1):**

- [x] **P0** — AC1 de Gwet implementado en `kappa_analysis.py` (`_compute_ac1`, Gwet 2008) + expuesto en `analytics-service` `POST /api/v1/analytics/kappa`. 7 tests nuevos pasando.
- [x] **P0** — CI 95% de κ agregado (`_kappa_standard_error`, varianza asintótica Fleiss/Cohen/Everitt 1969). Campos `kappa_se`, `kappa_ci_95`, `ac1`, `ac1_interpretation` aditivos.
- [x] **P0** — Redacción CCD-piloto-1 actualizada en `paper-draft.md:121` (verificado ground-truth en `tutor_core.py:344`: `infer_prompt_kind` cableado al path vivo desde 2026-05-21). Nueva nota distingue **heurística determinística viva** vs **clasificador semántico diferido a Eje B**, y ajusta qué valida el κ. ⚠️ **Pendiente confirmación Garis** sobre el claim de validación κ (ver nota abajo).
- [x] **P0** — Pyodide: ya estaba correcto en `paper-final.md:67,70` (públicos client-side / hidden diferidos). `paper-draft.md:70` fila N3 es genérica (no dice "diferido" — no está mal). El claim viejo "diferido" vive solo en `paper_Ana_corregido.docx` (binario) y el PDF → re-exportar.
- [x] **P1** — Bug `overuse`: el `Literal` de `IntentoAdversoDetectadoPayload.category` ya incluye las 6 categorías (`events.py:208-220`); test `test_intento_adverso_categories.py` (8 passed) + 38 tests de hashing/golden OK. Sin migración (payload es JSONB, sin CHECK constraint). Hashes históricos intactos.
- [x] **P1 → MOOT** — "LABELER_VERSION viaja en cada evento del CTR" (§VII-B): la frase inexacta vive SOLO en `paper_Ana_corregido.docx` (binario), NO en los `.md` editables. `paper-draft.md:304` / `paper-final.md:302` describen `LABELER_VERSION` neutralmente en tabla de constantes. Nada que reformular en fuente editable; se corrige solo al re-exportar la docx.
- [x] **P1** — Docstring stale en `ccd.py:50-81` reconciliado: la "DISTINCION FORMAL" ahora dice que CCD-piloto-1 VIGENTE usa anotaciones + prompts reflexivos (heurística `infer_prompt_kind` desde v2.0.0), y que lo diferido a Eje B es el sustento SEMÁNTICO (CCD-conceptual), no la activación de la rama. Solo docstring, cero cambio de lógica; 21 tests CCD/pipeline (incl. reproducibilidad) pasan.

**Drift adicional encontrado y corregido el 2026-05-29 (auditoría CLAUDE.md interno):**

- [x] **P0** — `GUARDRAILS_CORPUS_VERSION` drifteado en TRES lugares: código está en **1.3.0** (regex fuzzy `{e<=1}`, 2026-05-22), pero el apéndice de constantes del paper decía "1.2.0 (vigente)". Corregido en `paper-draft.md:305` y `paper-final.md:303` → 1.3.0. **Nota**: `PlanMejora.md` (2026-05-17) confirmó match exacto de las 12 constantes del Apéndice A, pero el código bumpeó a 1.3.0 el 2026-05-22 — drift de 5 días post-confirmación.
- [x] **P0/P1** — CLAUDE.md INTERNO (`AI-NativeV3-main/CLAUDE.md`) drifteado: (a) presentaba guardrails 1.2.0 como vigente → agregado v1.3.0; (b) silencio sobre el cableado v2.0.0 de `prompt_kind` → nota agregada en invariante de coherencias; (c) "3 frontends" → 4 (agregado `web-landing` :5172) en Stack, `make dev`, tabla de puertos, sección help-system. Todos verificados contra código antes de editar.
- [x] **P3 (hardening)** — `scripts/check-claude-md.py` endurecido: +3 chequeos (`GUARDRAILS_CORPUS_VERSION` string-equality, `LABELER_VERSION` string-equality, conteo `apps/web-*`). `make check-claude-md` ahora corre 6 checks verdes (antes 3). Esta clase de drift (versiones pinned + conteo de frontends) ya no pasa silenciosa. **Quedan 2 [SKIP] pre-existentes** (conteo de servicios y migraciones Alembic) cuyos patrones regex no matchean el fraseo actual del CLAUDE.md interno — fuera del scope; ajustables si se quiere cobertura total.

**Fix de test roto (2026-05-29):**

- [x] **bug test** — `test_acuerdo_sustancial_clasificador_vs_humano` (`packages/platform-ops/tests/test_kappa.py`) estaba **fallando** (fixture daba κ=0,6774 pero asserta >0,70, por marginales sesgadas que inflaban Pe a 0,38). Corregido el FIXTURE (no el assert): nueva matriz n=30 con marginales balanceadas → Pe=1/3, **κ=0,75** (sustancial genuino, no-degenerado). Archivo `test_kappa.py` ahora 17/17 verde.
- [x] **P2 (esqueleto)** — `scripts/select-intercoder-corpus.py` implementado con `--dry-run` funcional end-to-end. CLI completo (spec §2.1), 4 modos (internal-calibration/protocol-a/protocol-b/full), genera fichas YAML + ground-truth CSVs + metadata.json en formato real usando datos sintéticos etiquetados por el **labeler real** (`label_event`). Estratificación + writers compartidos dry-run/real (conectar DB = único trabajo restante). Las **4 decisiones metodológicas abiertas** surfaceadas como constantes nombradas + en `metadata.json` (NO hardcodeadas). Path real-DB stubbeado con guard (requiere env vars + A1 cerrada). Validación §2.4 OK: 50/50/50/50 ground-truth, campos de etiquetador vacíos, content truncado a 40, reproducible bit-a-bit por seed. **Pendiente para correr de verdad**: A1 (DB real) + firma de las 4 decisiones (Cortez+Garis).
- [x] **P2** — Orquestador 3-pares de kappa implementado: `compute_three_pair_reliability(classifier, a1, a2, categories, threshold=0.70)` → `ThreePairReliability` (3 `KappaResult` nombrados + veredicto H3 **transparente**: expone `pairs_kappa_above_threshold`, `h3_table_v_met`, y por par las 3 booleanas κ/AC1/Po sin colapsar a un gate opaco). Genérico para Protocolo A (4 cat N1-N4) y B (3 cat). Aditivo (17+9 tests previos OK) + 13 tests nuevos. Archivo: `packages/platform-ops/src/platform_ops/kappa_analysis.py`.
- [x] **endpoint** — `POST /api/v1/analytics/three-pair-reliability` agregado en `analytics-service`, espejando `/kappa` (misma auth por headers, mismo manejo de errores, audit-log `three_pair_reliability_computed`). Response model expone los 3 pares + veredicto H3 transparente (no colapsa a pass/fail opaco). **Sin cambio de ROUTE_MAP** (el prefijo `/api/v1/analytics` ya lo cubre). 6 tests de endpoint nuevos + 9 de kappa = 15 verde.
- [x] **detector** — `check-claude-md.py` ahora **7 verificados, 0 skip**: chequeo de servicios arreglado (bold markers opcionales en regex); chequeo muerto de migraciones removido con justificación (CLAUDE.md no hace ningún claim numérico de migraciones → no había nada que verificar).
- [ ] **P2** — Excluir `has_drift` del cálculo longitudinal (o reformular el paper).
- [x] **P2 → FALSA ALARMA (verificado)** — El artefacto `docs/adr/023-sensitivity-analysis.md` **YA estaba a N=2000** (header: `episodios=2000, anotaciones totales=5137`). Re-corrida `uv run python scripts/g8a-sensitivity-analysis.py --episodes 2000` (seed 42, 48219 eventos) → **byte-for-byte idéntica** al ADR comiteado. Determinismo y robustez confirmados: el baseline (120s/60s) es estable; los swings grandes (-52% N1) aparecen solo en extremos fuera de la banda operativa (esperado, no inestabilidad). Agregada nota datada de reproducción al ADR. **Único caveat humano**: el `--episodes` DEFAULT del script es 1000 — quien regenere SIN el flag obtiene una tabla de 1000 que no matchea el paper; mantener `--episodes 2000` explícito en cualquier runbook de regeneración.

> **⚠️ Nota crítica para sesión con Garis (CCD/κ)**: la edición de `paper-draft.md:121` ahora afirma que el κ del piloto-1 valida CCD-piloto-1 **con su diferenciación heurística vigente**. Esto es coherente con que las 106 históricas se re-clasificarán (A1) bajo v2.0.0 (que usa prompt-kinds). PERO el κ del Protocolo B **aún no se corrió** (bloqueado por A2 intercoder), y la "DISTINCION FORMAL" del docstring de `ccd.py:50-74` todavía dice que valida la versión annotations-only. Decisión académica a confirmar con Ana: **¿el κ futuro valida CCD con prompt-kinds heurísticos o annotations-only?** La redacción aplicada asume la primera. Si Ana prefiere la segunda, revertir a una formulación de "alcance histórico".
