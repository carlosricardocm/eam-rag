"""Construye el índice de memorias asociativas entrópicas (una por obra) a partir del corpus.

Uso:
  python build_index.py [--chunker propio|sentence|recursive|semantic] [--data ../datasets_csv]
                        [--out store] [--m 16] [--max-words 120]

Los embeddings SONAR se guardan en <out>/embeddings.npy; si ya existen y los
fragmentos no cambiaron, se reutilizan y sólo se reconstruyen las memorias.
--chunker elige el troceo (ver chunking.py). Por defecto, --out es store para el troceo
propio y store_<chunker> para los de chonkie, para no sobrescribir el índice actual.
Los parámetros del troceo se guardan en <out>/chunking.json.
"""
import argparse
import hashlib
import json
import os
import time

import numpy as np

from chunking import DEFAULTS, METHODS, describe
from corpus import build_chunks, load_works
from eam_store import EAMStore

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'datasets_csv'))
    ap.add_argument('--out', help='carpeta del índice (por defecto store o store_<chunker>)')
    ap.add_argument('--m', type=int, default=16, help='niveles de cuantización (rango de la memoria)')
    ap.add_argument('--chunker', choices=METHODS, default='propio', help='método de troceo (chunking.py)')
    ap.add_argument('--max-words', type=int, default=DEFAULTS['max_words'])
    ap.add_argument('--overlap', type=int, default=DEFAULTS['overlap'], help='propio: oraciones repetidas')
    ap.add_argument('--overlap-words', type=int, default=DEFAULTS['overlap_words'],
                    help='sentence: palabras de traslape (oraciones completas)')
    ap.add_argument('--threshold', type=float, default=DEFAULTS['threshold'],
                    help='semantic: percentil de los mínimos de similitud donde se corta')
    ap.add_argument('--similarity-window', type=int, default=DEFAULTS['similarity_window'])
    ap.add_argument('--batch-size', type=int, default=32)
    args = ap.parse_args()
    if args.out is None:
        args.out = os.path.join(HERE, 'store' if args.chunker == 'propio' else f'store_{args.chunker}')

    works = load_works(args.data)
    params = dict(max_words=args.max_words, overlap=args.overlap, overlap_words=args.overlap_words,
                  threshold=args.threshold, similarity_window=args.similarity_window)
    t = time.time()
    chunks = build_chunks(works, method=args.chunker, **params)
    print(f'{len(works)} obras, {len(chunks)} fragmentos (troceo {args.chunker}, {time.time() - t:.0f}s)')

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, 'chunking.json'), 'w', encoding='utf-8') as f:
        json.dump(describe(args.chunker, **params), f, indent=1, ensure_ascii=False)
    emb_path = os.path.join(args.out, 'embeddings.npy')
    sig_path = os.path.join(args.out, 'embeddings.sha1')
    sig = hashlib.sha1('\x00'.join(c.text for c in chunks).encode('utf-8')).hexdigest()
    if os.path.exists(emb_path) and os.path.exists(sig_path) and open(sig_path).read() == sig:
        emb = np.load(emb_path)
        print('Embeddings reutilizados:', emb.shape)
    else:
        from sonar_encoder import SonarEncoder
        enc = SonarEncoder()
        t = time.time()
        emb = enc.encode([c.text for c in chunks], args.batch_size, show_progress=True)
        print(f'Embeddings SONAR {emb.shape} en {time.time() - t:.0f}s ({enc.device})')
        np.save(emb_path, emb)
        with open(sig_path, 'w') as f:
            f.write(sig)

    store = EAMStore.build(works, chunks, emb, m=args.m)
    store.save(args.out)
    b = store.bank
    print(f'Memorias: {b.K} x ({b.m} x {b.n}); M = {b.counts.max()} fragmentos en la obra más grande')
    print('Guardado en', args.out)


if __name__ == '__main__':
    main()
