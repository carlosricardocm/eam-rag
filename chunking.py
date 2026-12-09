# Troceo (chunking) de las obras con la biblioteca chonkie (https://github.com/chonkie-inc/chonkie).
#
# Métodos (todos con el tamaño medido en palabras, igual que el troceo propio de corpus.py):
#   propio    : corpus.chunk_work. Oraciones consecutivas hasta ~max_words palabras y la
#               última oración repetida al inicio del siguiente fragmento.
#   sentence  : chonkie.SentenceChunker. Oraciones completas hasta chunk_size palabras, con
#               traslape de oraciones completas de hasta overlap_words palabras.
#   recursive : chonkie.RecursiveChunker. Divide por párrafos; si un trozo no cabe, por
#               oraciones; luego por palabras. Sin traslape.
#   semantic  : chonkie.SemanticChunker. Corta donde cambia el tema: compara cada oración con
#               las `similarity_window` anteriores (similitud coseno de embeddings SONAR, el
#               mismo codificador que usa la recuperación) y corta en los mínimos locales de esa
#               curva; los grupos que pasan de chunk_size palabras se parten por oraciones.
#               Sin traslape.
# sentence, recursive y semantic usan la receta en español de chonkie (delimitadores
# '. ', '! ', '? ', '¡', '¿' y saltos de línea).

METHODS = ('propio', 'sentence', 'recursive', 'semantic')

DEFAULTS = dict(max_words=120,         # tamaño máximo del fragmento, en palabras
                overlap=1,             # propio: oraciones repetidas entre fragmentos
                overlap_words=25,      # sentence: traslape (p75 de palabras por oración)
                threshold=0.8,         # semantic: percentil de los mínimos de similitud que se cortan
                similarity_window=3)   # semantic: oraciones previas con que se compara cada oración


def _embeddings_base():
    from chonkie.embeddings import BaseEmbeddings
    return BaseEmbeddings


def sonar_embeddings(encoder=None, batch_size=64):
    """Embeddings SONAR con la interfaz de chonkie. El tokenizer es por palabras, así que
    chunk_size del SemanticChunker se mide en palabras."""
    from chonkie.tokenizer import WordTokenizer

    class SonarEmbeddings(_embeddings_base()):
        def __init__(self):
            super().__init__()
            if encoder is None:
                from sonar_encoder import SonarEncoder
                self.encoder = SonarEncoder()
            else:
                self.encoder = encoder
            self.batch_size = batch_size

        def embed(self, text):
            return self.embed_batch([text])[0]

        def embed_batch(self, texts):
            if not texts:
                return []
            return list(self.encoder.encode(list(texts), self.batch_size))

        @property
        def dimension(self):
            return self.encoder.dim

        def get_tokenizer(self):
            return WordTokenizer()

        def __repr__(self):
            return 'SonarEmbeddings()'

    return SonarEmbeddings()


def make_chunker(method, max_words=DEFAULTS['max_words'], overlap_words=DEFAULTS['overlap_words'],
                 threshold=DEFAULTS['threshold'], similarity_window=DEFAULTS['similarity_window'],
                 encoder=None):
    """Chunker de chonkie para `method` ('sentence', 'recursive' o 'semantic')."""
    from chonkie import RecursiveChunker, SemanticChunker, SentenceChunker
    if method == 'sentence':
        return SentenceChunker.from_recipe('default', lang='es', tokenizer='word',
                                           chunk_size=max_words, chunk_overlap=overlap_words)
    if method == 'recursive':
        return RecursiveChunker.from_recipe('default', lang='es', tokenizer='word', chunk_size=max_words)
    if method == 'semantic':
        delim = SentenceChunker.from_recipe('default', lang='es').delim
        return SemanticChunker(embedding_model=sonar_embeddings(encoder), chunk_size=max_words,
                               threshold=threshold, similarity_window=similarity_window, delim=delim)
    raise ValueError(f'Método de troceo desconocido: {method}. Disponibles: {", ".join(METHODS)}')


def chunk_texts(texts, method, chunker=None, **kw):
    """Lista de fragmentos (lista de str) por cada texto. `kw`: parámetros de make_chunker
    (o, para 'propio', max_words y overlap)."""
    if method == 'propio':
        from corpus import Work, chunk_work
        mw = kw.get('max_words', DEFAULTS['max_words'])
        ov = kw.get('overlap', DEFAULTS['overlap'])
        return [chunk_work(Work(0, '', '', '', '', t), mw, ov) for t in texts]
    kw.pop('overlap', None)
    chunker = chunker or make_chunker(method, **kw)
    out = []
    for t in texts:
        pieces = [p for p in (c.text.strip() for c in chunker.chunk(t)) if p]
        out.append(pieces or [t.strip()])      # nunca una obra sin fragmentos
    return out


def describe(method, **kw):
    """Parámetros efectivos de un método, para guardarlos con el índice."""
    p = {k: kw.get(k, v) for k, v in DEFAULTS.items()}
    keep = {'propio': ('max_words', 'overlap'), 'sentence': ('max_words', 'overlap_words'),
            'recursive': ('max_words',), 'semantic': ('max_words', 'threshold', 'similarity_window')}[method]
    d = dict(method=method, **{k: p[k] for k in keep})
    if method != 'propio':
        import chonkie
        d.update(chonkie=chonkie.__version__, receta='default/es')
    if method == 'semantic':
        d['embeddings'] = 'SONAR (cointegrated/SONAR_200_text_encoder)'
    return d
