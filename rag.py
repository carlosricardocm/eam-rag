"""RAG con Memorias Asociativas Entrópicas.

  pregunta --SONAR--> cue --EAM (una memoria por obra)--> las mejores obras
           --> texto completo de esas obras --augmentation--> OpenAI (GPT) --> respuesta

La EAM ordena las obras por la familiaridad de la pregunta en su memoria (o por la
log-verosimilitud, con --criterion loglik) y el LLM recibe el texto íntegro de las --top-works
mejores obras distintas. La API key de OpenAI se lee de .env (ver config.py).

Uso:
  python rag.py "¿Qué enfermedad sufre Dahlmann tras golpearse la frente?"
  python rag.py --chunker semantic "..."   # memorias del índice store_semantic
  python rag.py --criterion loglik "..."
  python rag.py --no-llm "..."             # sólo recuperación + prompt aumentado, sin llamar al LLM
  python rag.py                            # modo interactivo
"""
import argparse
import os
import sys

from chunking import METHODS
from eam_store import CRITERIA, EAMStore
from generator import MODEL, answer, build_prompt

HERE = os.path.dirname(os.path.abspath(__file__))


def show_hits(hits, criterion):
    for i, h in enumerate(hits, 1):
        loglik = f'loglik={h.score:.4f}  ' if criterion == 'loglik' else ''
        print(f'  [{i}] {h.author} - «{h.title}»  {loglik}familiaridad={h.familiarity:.2f}  '
              f'certeza={h.certainty:.4f}  ({len(h.text.split()):,} palabras)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('query', nargs='*')
    ap.add_argument('--chunker', choices=METHODS, default='propio',
                    help='troceo con que se construyeron las memorias (índice store o store_<chunker>)')
    ap.add_argument('--store', help='carpeta del índice (por defecto según --chunker)')
    ap.add_argument('--data', default=os.path.join(HERE, '..', 'datasets_csv'),
                    help='corpus original (texto completo de las obras)')
    ap.add_argument('--top-works', type=int, default=3, help='obras que recibe el LLM')
    ap.add_argument('--criterion', choices=CRITERIA, help='por defecto, el del índice (familiarity)')
    ap.add_argument('--sigma', type=float, help='por defecto, el del índice (0.3)')
    ap.add_argument('--eps', type=float, help='por defecto, el del índice (0.01)')
    ap.add_argument('--model', default=MODEL)
    ap.add_argument('--no-llm', action='store_true', help='no llamar al LLM; imprimir el prompt aumentado')
    args = ap.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    store = EAMStore.load(args.store or os.path.join(HERE, 'store' if args.chunker == 'propio'
                                                      else f'store_{args.chunker}'))
    store.set_params(**{k: getattr(args, k) for k in ('criterion', 'sigma', 'eps') if getattr(args, k) is not None})
    texts = store.load_texts(args.data)  # texto de las obras; también marca las obras repetidas
    from sonar_encoder import SonarEncoder
    encoder = SonarEncoder()
    cfg = store.config
    print(f"EAM: {len(store.works)} obras, criterio {cfg['criterion']}, σ = {cfg['sigma']:g}, ε = {cfg['eps']:g}")

    def run(query):
        hits = store.retrieve_works(encoder.encode(query), args.top_works, texts)
        print('\nRecuperación (EAM):')
        show_hits(hits, cfg['criterion'])
        if args.no_llm:
            print('\nPrompt aumentado:\n' + build_prompt(query, hits))
            return
        print('\nRespuesta:')
        answer(query, hits, args.model, stream_to=sys.stdout)
        print()

    if args.query:
        run(' '.join(args.query))
        return
    while True:
        try:
            q = input('\nPregunta> ').strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q:
            run(q)


if __name__ == '__main__':
    main()
