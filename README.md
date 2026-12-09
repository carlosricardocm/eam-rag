# Familiaridad con Memorias Asociativas Entrópicas (EAM)

Dos partes: un **RAG con LLM** en el que las memorias asociativas sustituyen a la vector database
(`rag.py`), y el **experimento de familiaridad**, sin LLM, con el que se eligieron sus parámetros.

En el experimento, cada obra del corpus (693 obras de `../datasets_csv`) tiene su
propia memoria asociativa entrópica, y para cada pregunta las obras se ordenan por la **familiaridad**
de la pregunta en su memoria. Se mide si la obra correcta queda entre las primeras (obra@1, obra@3,
obra@5) para un barrido de σ y ε, con cuatro troceos de las obras, y se compara con la similitud
coseno (vector database) sobre los mismos fragmentos.

```
pregunta ──SONAR──► cue (1024 rasgos cuantizados por cuantiles en m = 16 niveles)
                       │
obras ──troceo──► fragmentos ──SONAR──► una memoria por obra (693 memorias de 16 × 1024)
                       │
                       ▼
         puntaje de cada obra: familiaridad (o log-verosimilitud) ──► ranking de obras ──► obra@K
```

## Criterios

Para la memoria de la obra *k* (conteos `R[i, j]`, `N_k` fragmentos registrados, `M` = máximo de
`N_k` entre las obras) y un cue `v`, con `G(i, v_j)` una gaussiana de ancho σ·m centrada en `v_j`:

- **Familiaridad** (`MemoryBank.familiarity`, criterio por defecto):
  `F = Σ_j log(W_j + ε)`, con `W_j = Σ_i R[i, j] · G(i, v_j) · M / N_k`.
- **Log-verosimilitud** (`MemoryBank.log_likelihood`):
  `L = mean_j log(Σ_i R[i, j] · G(i, v_j) / N_k + ε)`.

Como `W_j = M · f_j` (con `f_j` la fracción de fragmentos cerca del cue), la familiaridad con ε
ordena igual que la log-verosimilitud con ε / M. Valores por defecto: σ = 0.3, ε = 0.01.

## Archivos

| archivo | qué hace |
|---|---|
| `corpus.py` | carga las obras (`load_works`) y el troceo propio (`chunk_work`) |
| `chunking.py` | troceo con chonkie: `SentenceChunker`, `RecursiveChunker`, `SemanticChunker` |
| `sonar_encoder.py` | embeddings SONAR (`cointegrated/SONAR_200_text_encoder`, `spa_Latn`) |
| `associative.py` | `MemoryBank`: K memorias apiladas, `familiarity` y `log_likelihood` |
| `eam_store.py` | índice: cuantización por cuantiles, una memoria por obra, puntaje de las obras |
| `build_index.py` | trocea, calcula los embeddings y guarda el índice (`store` o `store_<troceo>`) |
| `compare_familiarity.py` | el experimento: barrido de σ y ε, obra@K y referencia coseno |
| `rag.py` | RAG: la EAM elige las obras y el LLM responde con su texto completo |
| `generator.py` | prompt de *augmentation* y llamada a OpenAI (streaming) |
| `config.py`, `.env.example` | carga `OPENAI_API_KEY` y `OPENAI_MODEL` desde `.env` |
| `make_familiarity_pdf.py` | `../FamiliaridadSigma.pdf` (troceo propio) |
| `make_familiarity_chunkers_pdf.py` | `../FamiliaridadTroceo.pdf` (troceos de chonkie) |
| `questions.json` | 100 preguntas; las 89 con `title` son sobre el corpus y se usan en el experimento |

## Instalación

Entorno conda `eamrag` (Python 3.11, PyTorch con CUDA):

```bash
conda create -n eamrag python=3.11
conda activate eamrag
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
```

En macOS (sin CUDA, corre en CPU) se usa `requirements-macos.txt`: PyTorch sólo llega a la
2.2.2 en Mac Intel, y esa versión necesita NumPy 1.x. chonkie 1.7.0 declara `numpy>=2`, así que
se instala aparte sin dependencias (las suyas ya están en `requirements-macos.txt`); los troceos
sentence, recursive y semantic funcionan con NumPy 1.26. `pip check` avisará de ese conflicto.

```bash
conda create -n eamrag python=3.11
conda activate eamrag
pip install -r requirements-macos.txt
pip install --no-deps chonkie==1.7.0
```

SONAR: el paquete oficial `sonar-space` depende de fairseq2, que no corre en Windows, así que se usa
el port a HuggingFace con los mismos pesos (mean-pooling).

## RAG con LLM

```
pregunta ──SONAR──► cue ──EAM (familiaridad)──► 3 mejores obras ──► texto completo de las obras
         ──augmentation──► OpenAI (GPT) ──► respuesta (o "No lo sé.")
```

Hace falta una API key de OpenAI en `eam_rag/.env` (plantilla en `.env.example`; el `.env` está en
`.gitignore`). Una variable de entorno del sistema con el mismo nombre tiene prioridad.

```
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-5.5        # opcional
```

```bash
cd eam_rag
python build_index.py                  # una vez: el índice store/ (troceo propio)
python rag.py "¿Qué enfermedad sufre Dahlmann tras golpearse la frente?"
python rag.py --chunker semantic "..."   # memorias de store_semantic/
python rag.py --criterion loglik "..."   # log-verosimilitud en vez de familiaridad
python rag.py --top-works 5 "..."        # número de obras que recibe el LLM (3 por defecto)
python rag.py --no-llm "..."             # sólo recuperación + prompt aumentado, sin llamar al LLM
python rag.py                            # modo interactivo
```

Las obras se eligen con el criterio, σ y ε del índice (familiaridad, 0.3 y 0.01); `--sigma` y
`--eps` los cambian. Se saltan las obras cuyo texto ya está contenido en otra elegida.

## Reproducir el experimento

```bash
cd eam_rag
# 1. Índices (uno por troceo; los embeddings se reutilizan si los fragmentos no cambian)
python build_index.py                         # troceo propio   -> store/
python build_index.py --chunker sentence      # SentenceChunker -> store_sentence/
python build_index.py --chunker recursive     # RecursiveChunker -> store_recursive/
python build_index.py --chunker semantic      # SemanticChunker -> store_semantic/ (≈6 min)

# 2. Barrido de σ (0.1–0.4) y ε (0.1, 0.01, 0.001) -> results/familiarity_sigma[_<troceo>].json y .md
python compare_familiarity.py
python compare_familiarity.py --chunker sentence
python compare_familiarity.py --chunker recursive
python compare_familiarity.py --chunker semantic

# Familiaridad frente a log-verosimilitud (troceo propio) -> results/familiarity_loglik.json y .md
python compare_familiarity.py --criteria familiarity loglik --eps 0.01 --name familiarity_loglik

# 3. PDFs
python make_familiarity_pdf.py
python make_familiarity_chunkers_pdf.py
```

Todos los troceos usan un máximo de 120 palabras por fragmento. El índice guarda en
`memories.npz` los códigos cuantizados de los fragmentos y los cortes de los cuantiles; las memorias
se reconstruyen al cargarlo.

## Resultados (σ = 0.3, ε = 0.01)

| troceo | fragmentos | familiaridad obra@1 / @3 / @5 | coseno obra@1 / @3 / @5 |
|---|---|---|---|
| propio | 11,185 | 0.60 / 0.70 / 0.71 | 0.70 / 0.78 / 0.83 |
| SentenceChunker | 10,395 | 0.58 / 0.63 / 0.69 | 0.64 / 0.78 / 0.81 |
| RecursiveChunker | 9,605 | 0.51 / 0.61 / 0.66 | 0.60 / 0.74 / 0.79 |
| SemanticChunker | 20,409 | 0.65 / 0.72 / 0.76 | 0.62 / 0.74 / 0.78 |

Con SemanticChunker la familiaridad llega a obra@1 = 0.69 con σ = 0.25. Las tablas completas están
en `results/` y en los PDFs.
