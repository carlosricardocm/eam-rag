# Índice de memorias asociativas entrópicas: una memoria por obra.
#
#   - Los embeddings SONAR de los fragmentos se cuantizan por cuantiles en m niveles y se
#     registran (abstraen) en la memoria de su obra.
#   - La pregunta, codificada también con SONAR y cuantizada, se usa como cue: cada memoria lo
#     puntúa con criterion='familiarity' (MemoryBank.familiarity, por defecto) o
#     criterion='loglik' (MemoryBank.log_likelihood), y las obras se ordenan por ese puntaje.
#   - En el RAG (rag.py), el LLM recibe el texto completo de las mejores obras (retrieve_works).
#
# En disco (carpeta store o store_<chunker>, ver build_index.py):
#   memories.npz : códigos cuantizados de los fragmentos (codes) y cortes de los cuantiles (q_edges);
#                  las memorias se reconstruyen al cargar registrando los códigos.
#   store.json   : configuración, obras (sin texto) y fragmentos.

import json
import os
from dataclasses import asdict, dataclass

import numpy as np

from associative import MemoryBank
from corpus import Chunk, Work

CRITERIA = ('familiarity', 'loglik')


@dataclass
class Hit:
    """Obra recuperada para el prompt del LLM."""
    work_id: int
    author: str
    title: str
    text: str
    score: float        # puntaje del criterio con que se ordenó
    familiarity: float  # familiaridad de la pregunta en la memoria de la obra
    certainty: float    # certeza media de la memoria (promedio de c_j sobre los rasgos)


class Quantizer:
    """Cuantiza embeddings reales a enteros en [0, m): cortes por rasgo en los cuantiles del corpus
    (niveles equiprobables, máxima entropía por rasgo)."""

    def __init__(self, m: int, edges=None):
        self.m, self.edges = m, edges

    def fit(self, X: np.ndarray):
        qs = np.linspace(0, 1, self.m + 1)[1:-1]
        self.edges = np.quantile(X, qs, axis=0).T.astype(np.float32)  # (n, m-1)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(X)
        codes = np.empty(X.shape, dtype=np.uint8)
        for j in range(X.shape[1]):
            codes[:, j] = np.searchsorted(self.edges[j], X[:, j], side='right')
        return codes


class EAMStore:
    def __init__(self, works, chunks, quantizer, codes, config):
        self.works, self.chunks = works, chunks
        self.quantizer, self.codes, self.config = quantizer, codes, config
        self.chunks_of = {}
        for c in chunks:
            self.chunks_of.setdefault(c.work_id, []).append(c.chunk_id)
        self.bank = MemoryBank(len(works), codes.shape[1], quantizer.m, config['sigma'])
        for w, ids in self.chunks_of.items():
            self.bank.register(w, codes[ids])
        self.duplicates = {}
        self._certainty = None

    @property
    def certainty(self):
        """Certeza media de cada memoria: (K,). Las memorias no cambian tras construirse."""
        if self._certainty is None:
            self._certainty = self.bank.certainty().mean(axis=1)
        return self._certainty

    @classmethod
    def build(cls, works, chunks, embeddings, m=16, criterion='familiarity', sigma=0.3, eps=0.01):
        """sigma: fracción de m."""
        quantizer = Quantizer(m).fit(embeddings)
        config = dict(m=m, criterion=criterion, sigma=sigma, eps=eps)
        return cls(works, chunks, quantizer, quantizer.transform(embeddings), config)

    def set_params(self, **kw):
        """Cambia criterion, sigma o eps sin reconstruir las memorias."""
        self.config.update(kw)
        if 'sigma' in kw:
            self.bank.sigma = kw['sigma']

    def scores(self, query_emb, criterion=None):
        """Puntaje de cada obra para la pregunta (mayor es mejor): (K,)."""
        criterion = criterion or self.config['criterion']
        cue = self.quantizer.transform(query_emb)[0]
        if criterion == 'familiarity':
            return self.bank.familiarity(cue, eps=self.config['eps'])
        if criterion == 'loglik':
            return self.bank.log_likelihood(cue, eps=self.config['eps'])
        raise ValueError(f'Criterio desconocido: {criterion}. Disponibles: {", ".join(CRITERIA)}')

    def rank_works(self, query_emb, criterion=None):
        """(obras de mejor a peor, puntaje de cada obra)."""
        score = self.scores(query_emb, criterion)
        return np.argsort(-score, kind='stable'), score

    def retrieve_works(self, query_emb, top_works: int, texts, criterion=None):
        """Para el RAG: las top_works obras distintas mejor puntuadas, con su texto íntegro
        (texts[work_id], de load_texts)."""
        criterion = criterion or self.config['criterion']
        order, score = self.rank_works(query_emb, criterion)
        fam = score if criterion == 'familiarity' else self.scores(query_emb, 'familiarity')
        return [Hit(w, self.works[w].author, self.works[w].title, texts[w], float(score[w]),
                    float(fam[w]), float(self.certainty[w]))
                for w in self.distinct_works(order, top_works)]

    def distinct_works(self, ranked, k: int):
        """Las k primeras obras de `ranked` sin repetir texto: se salta una obra si su texto está
        contenido en otra ya elegida o la contiene (p. ej. un fragmento publicado aparte, o el mismo
        texto con dos autores). Las repeticiones las marca load_texts()."""
        chosen = []
        for w in ranked:
            w = int(w)
            if not any(w in self.duplicates.get(c, ()) for c in chosen):
                chosen.append(w)
            if len(chosen) == k:
                break
        return chosen

    def load_texts(self, data_dir: str):
        """Texto íntegro de cada obra (el índice sólo guarda los fragmentos). Relee el corpus,
        verifica que las obras coinciden con el índice y marca las obras cuyo texto está contenido
        una en otra (self.duplicates)."""
        import re
        from corpus import load_works
        full = load_works(data_dir)
        if [w.link for w in full] != [w.link for w in self.works]:
            raise RuntimeError('El corpus no coincide con el índice; reconstrúyalo con build_index.py')
        norm = [re.sub(r'\W+', ' ', w.text.lower()).strip() for w in full]
        self.duplicates = {}
        for i, a in enumerate(norm):
            for j, b in enumerate(norm):
                if i != j and len(a) > 200 and a[:300] in b:
                    self.duplicates.setdefault(i, set()).add(j)
                    self.duplicates.setdefault(j, set()).add(i)
        return [w.text for w in full]

    # ---------------------------------------------------------- persistencia
    def save(self, path: str):
        os.makedirs(path, exist_ok=True)
        np.savez_compressed(os.path.join(path, 'memories.npz'), codes=self.codes, q_edges=self.quantizer.edges)
        with open(os.path.join(path, 'store.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(config=self.config,
                           works=[{k: v for k, v in asdict(w).items() if k != 'text'} for w in self.works],
                           chunks=[asdict(c) for c in self.chunks]),
                      f, ensure_ascii=False)

    @classmethod
    def load(cls, path: str):
        d = np.load(os.path.join(path, 'memories.npz'))
        with open(os.path.join(path, 'store.json'), encoding='utf-8') as f:
            meta = json.load(f)
        config = {k: meta['config'][k] for k in ('m', 'criterion', 'sigma', 'eps')}
        works = [Work(text='', **w) for w in meta['works']]
        chunks = [Chunk(**c) for c in meta['chunks']]
        return cls(works, chunks, Quantizer(config['m'], d['q_edges']), d['codes'], config)
