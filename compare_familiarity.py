"""Experimento: barrido de σ y ε de la familiaridad (y, si se pide, de la log-verosimilitud) para
encontrar la obra de cada pregunta, frente a la similitud coseno con los mismos fragmentos.

Para cada una de las preguntas sobre el corpus (questions.json, las que tienen título) se ordenan
las obras por el puntaje de su memoria y se mide obra@1, obra@3 y obra@5: la fracción de preguntas
cuya obra correcta queda entre las K primeras obras distintas del ranking.
  - familiarity: sum_j log(W_j + ε), con W_j = sum_i R[i, j] G(i, v_j) M / N_k
                 (MemoryBank.familiarity).
  - loglik     : mean_j log(sum_i R[i, j] G(i, v_j) / N_k + ε) (MemoryBank.log_likelihood).
  - coseno     : referencia (vector database); el puntaje de cada obra es el coseno máximo entre
                 la pregunta y sus fragmentos, con los mismos embeddings SONAR.

Uso (primero el índice: python build_index.py --chunker <troceo>):
  python compare_familiarity.py [--chunker propio|sentence|recursive|semantic]
                                [--criteria familiarity loglik]
                                [--sigma 0.1 0.15 0.2 0.25 0.3 0.35 0.4] [--eps 0.1 0.01 0.001]
                                [--name familiarity_sigma]
Lee el índice store (troceo propio) o store_<chunker> y escribe results/<name>.json y .md;
por defecto, <name> es familiarity_sigma o familiarity_sigma_<chunker>.
"""
import argparse
import json
import os
import sys

import numpy as np

from chunking import METHODS
from eam_store import CRITERIA, EAMStore

HERE = os.path.dirname(os.path.abspath(__file__))
KS = (1, 3, 5)


def cosine_scores(emb_norm, work_of, n_works, q):
    """Vector database: puntaje de cada obra = coseno máximo entre la pregunta y sus fragmentos."""
    sims = emb_norm @ (q / np.linalg.norm(q))
    s = np.full(n_works, -np.inf)
    np.maximum.at(s, work_of, sims)
    return s


def evaluate(st, ev, targets, score):
    """obra@K para cada K de KS. score: embedding de la pregunta -> puntaje por obra."""
    hit = {K: [] for K in KS}
    for e, t in zip(ev, targets):
        order = np.argsort(-score(e), kind='stable')
        for K in KS:
            hit[K].append(t in st.distinct_works(order, K))
    return {f'obra@{K}': float(np.mean(hit[K])) for K in KS}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--chunker', choices=METHODS, default='propio')
    ap.add_argument('--store', help='carpeta del índice (por defecto store o store_<chunker>)')
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'datasets_csv'))
    ap.add_argument('--questions', default=os.path.join(HERE, 'questions.json'))
    ap.add_argument('--out', default=os.path.join(HERE, 'results'))
    ap.add_argument('--criteria', nargs='+', choices=CRITERIA, default=['familiarity'])
    ap.add_argument('--sigma', type=float, nargs='+', default=[0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4])
    ap.add_argument('--eps', type=float, nargs='+', default=[0.1, 0.01, 0.001])
    ap.add_argument('--name', help='nombre de los archivos en --out')
    args = ap.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    suffix = '' if args.chunker == 'propio' else f'_{args.chunker}'
    store = args.store or os.path.join(HERE, f'store{suffix}')
    name = args.name or f'familiarity_sigma{suffix}'

    valid = [q for q in json.load(open(args.questions, encoding='utf-8')) if q.get('title')]
    st = EAMStore.load(store)
    st.load_texts(args.data)  # marca las obras repetidas para distinct_works
    key = {(w.title.lower(), w.author.lower()): w.work_id for w in st.works}
    targets = [key[(q['title'].lower(), q['author'].lower())] for q in valid]

    from sonar_encoder import SonarEncoder
    ev = SonarEncoder().encode([q['q'] for q in valid])

    def show(r):
        sig = '-' if r['sigma'] is None else f"{r['sigma']:g}"
        eps = '-' if r['eps'] is None else f"{r['eps']:g}"
        print(f"σ={sig:<5} ε={eps:<6} {r['criterio']:12s} " + ' '.join(f"@{K} {r[f'obra@{K}']:.2f}" for K in KS))

    # Referencia: similitud coseno con los mismos embeddings; no depende de σ ni de ε.
    emb = np.load(os.path.join(store, 'embeddings.npy'))
    emb_norm = emb / np.linalg.norm(emb, axis=1, keepdims=True)
    work_of = np.array([c.work_id for c in st.chunks])
    r_cos = dict(criterio='coseno', sigma=None, eps=None,
                 **evaluate(st, ev, targets, lambda e: cosine_scores(emb_norm, work_of, len(st.works), e)))
    show(r_cos)

    results = []
    for sigma in args.sigma:
        for eps in args.eps:
            st.set_params(sigma=sigma, eps=eps)
            for crit in args.criteria:
                r = dict(criterio=crit, sigma=sigma, eps=eps,
                         **evaluate(st, ev, targets, lambda e: st.scores(e[None, :], crit)))
                results.append(r)
                show(r)
    results.append(r_cos)

    with open(os.path.join(args.out, f'{name}.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(troceo=args.chunker, n_validas=len(valid), n_obras=len(st.works),
                       n_fragmentos=len(st.chunks), m=st.quantizer.m, results=results), f, indent=1,
                  ensure_ascii=False)

    def cell(v):
        return '—' if v is None else f'{v:g}'

    md = [f'# Barrido de σ y ε ({", ".join(args.criteria)}); troceo {args.chunker}', '',
          f'{len(valid)} preguntas sobre el corpus; {len(st.works)} obras; {len(st.chunks)} fragmentos; '
          f'm = {st.quantizer.m}.', '',
          '| σ | ε | criterio | ' + ' | '.join(f'obra@{K}' for K in KS) + ' |',
          '|---' * (3 + len(KS)) + '|']
    md += [f"| {cell(r['sigma'])} | {cell(r['eps'])} | {r['criterio']} | "
           + ' | '.join(f"{r[f'obra@{K}']:.2f}" for K in KS) + ' |' for r in results]
    with open(os.path.join(args.out, f'{name}.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(md) + '\n')


if __name__ == '__main__':
    main()
