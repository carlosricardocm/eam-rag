# Genera FamiliaridadTroceo.pdf: el barrido de σ y ε de FamiliaridadSigma.pdf repetido con los fragmentos
# de los chunkers de chonkie (sentence, recursive, semantic), frente a la similitud coseno con los mismos
# fragmentos. Lee, para cada método, el índice store_<método> y results/familiarity_sigma_<método>.json:
#   python build_index.py --chunker <método>
#   python compare_familiarity.py --chunker <método>
# El troceo propio (store y results/familiarity_sigma.json) aparece como referencia en el resumen.
import collections
import json
import os

import numpy as np
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(HERE, 'results')
OUT = os.path.join(ROOT, 'FamiliaridadTroceo.pdf')
FONTS = r'C:\Windows\Fonts'
TITLE = 'Familiaridad con los troceos de chonkie'

pdfmetrics.registerFont(TTFont('Arial', os.path.join(FONTS, 'arial.ttf')))
pdfmetrics.registerFont(TTFont('Arial-Bold', os.path.join(FONTS, 'arialbd.ttf')))
pdfmetrics.registerFont(TTFont('Arial-Italic', os.path.join(FONTS, 'ariali.ttf')))
pdfmetrics.registerFont(TTFont('Arial-BoldItalic', os.path.join(FONTS, 'arialbi.ttf')))
registerFontFamily('Arial', normal='Arial', bold='Arial-Bold', italic='Arial-Italic', boldItalic='Arial-BoldItalic')

INK = colors.HexColor('#1f2933')
ACCENT = colors.HexColor('#1d4e89')
MUTED = colors.HexColor('#52606d')
RULE = colors.HexColor('#cbd2d9')
HILITE = colors.HexColor('#e3ecf7')
COSBG = colors.HexColor('#f1f3f5')

base = ParagraphStyle('base', fontName='Arial', fontSize=10.5, leading=15, textColor=INK,
                      alignment=TA_JUSTIFY, spaceAfter=6)
S = {
    'body': base,
    'h1': ParagraphStyle('h1', parent=base, fontName='Arial-Bold', fontSize=17, leading=22,
                         textColor=ACCENT, spaceBefore=0, spaceAfter=4, alignment=0),
    'sub': ParagraphStyle('sub', parent=base, fontSize=9.5, leading=13, textColor=MUTED, spaceAfter=12, alignment=0),
    'h2': ParagraphStyle('h2', parent=base, fontName='Arial-Bold', fontSize=13, leading=17,
                         textColor=ACCENT, spaceBefore=12, spaceAfter=6, alignment=0, keepWithNext=1),
    'bullet': ParagraphStyle('bullet', parent=base, leftIndent=16, bulletIndent=4, spaceAfter=3),
    'formula': ParagraphStyle('formula', parent=base, fontSize=11, leading=18, alignment=TA_CENTER,
                              spaceBefore=2, spaceAfter=8),
    'caption': ParagraphStyle('caption', parent=base, fontName='Arial-Italic', fontSize=9,
                              leading=12, textColor=MUTED, alignment=TA_CENTER, spaceBefore=4, spaceAfter=10),
    'cell': ParagraphStyle('cell', parent=base, fontSize=9.5, leading=12, alignment=TA_CENTER, spaceAfter=0),
    'cellbold': ParagraphStyle('cellbold', parent=base, fontName='Arial-Bold', fontSize=9.5, leading=12,
                               alignment=TA_CENTER, spaceAfter=0),
    'cellleft': ParagraphStyle('cellleft', parent=base, fontSize=9.5, leading=12, alignment=0, spaceAfter=0),
    'head': ParagraphStyle('head', parent=base, fontName='Arial-Bold', fontSize=9.5, leading=12,
                           alignment=TA_CENTER, spaceAfter=0, textColor=colors.white),
}


def P(t, s='body'):
    return Paragraph(t, S[s])


def B(items):
    return [Paragraph(i, S['bullet'], bulletText='•') for i in items]


def C(t, s='cell'):
    return Paragraph(t, S[s])


def fmt(v):
    return f'{v:.2f}'


def on_page(canv, doc):
    canv.saveState()
    canv.setFont('Arial', 8)
    canv.setFillColor(MUTED)
    canv.drawString(2.2 * cm, 1.3 * cm, TITLE)
    canv.drawRightString(letter[0] - 2.2 * cm, 1.3 * cm, f'{doc.page}')
    canv.setStrokeColor(RULE)
    canv.line(2.2 * cm, 1.6 * cm, letter[0] - 2.2 * cm, 1.6 * cm)
    canv.restoreState()


# ------------------------------------------------------------------ datos
OBRAS = ('obra@1', 'obra@3', 'obra@5')
METHODS = [  # (clave, nombre, carpeta del índice, resultados)
    ('propio', 'Propio', 'store', 'familiarity_sigma'),
    ('sentence', 'SentenceChunker', 'store_sentence', 'familiarity_sigma_sentence'),
    ('recursive', 'RecursiveChunker', 'store_recursive', 'familiarity_sigma_recursive'),
    ('semantic', 'SemanticChunker', 'store_semantic', 'familiarity_sigma_semantic'),
]


def load(key, name, store, res):
    D = json.load(open(os.path.join(RES, f'{res}.json'), encoding='utf-8'))
    meta = json.load(open(os.path.join(HERE, store, 'store.json'), encoding='utf-8'))
    cpath = os.path.join(HERE, store, 'chunking.json')
    chunking = json.load(open(cpath, encoding='utf-8')) if os.path.exists(cpath) else dict(method='propio')
    words = np.array([len(c['text'].split()) for c in meta['chunks']])
    fam = [r for r in D['results'] if r['criterio'] == 'familiarity']
    return dict(key=key, name=name, D=D, cfg=meta['config'], chunking=chunking, M=max(collections.Counter(c['work_id'] for c in meta['chunks']).values()),
                n_chunks=len(meta['chunks']), words=words,
                row={(r['sigma'], r['eps']): r for r in fam},
                sigmas=sorted({r['sigma'] for r in fam}), eps=sorted({r['eps'] for r in fam}, reverse=True),
                cos=next(r for r in D['results'] if r['criterio'] == 'coseno'))


R = {k: load(k, *rest) for k, *rest in METHODS}
CHONKIE = [R[k] for k in ('sentence', 'recursive', 'semantic')]
DEF_SIGMA, DEF_EPS = R['propio']['cfg']['sigma'], R['propio']['cfg']['eps']
for r in R.values():
    assert (r['cfg']['sigma'], r['cfg']['eps']) == (DEF_SIGMA, DEF_EPS), r['name']
D0 = R['propio']['D']


def floor(M, sigma=DEF_SIGMA, m=16):
    """Mínimo de W_j: M · G(m - 1) con la gaussiana de ancho σ·m."""
    return M * np.exp(-(m - 1) ** 2 / (2 * (sigma * m) ** 2))


def spread(r, s):
    """Máxima diferencia entre las filas de ε de un mismo σ, con los valores redondeados como en la tabla."""
    return max(abs(round(r['row'][s, a][k], 2) - round(r['row'][s, b][k], 2))
               for a in r['eps'] for b in r['eps'] for k in OBRAS)


# ------------------------------------------------------------------ tablas
def sigma_table(r):
    head = ['σ', 'ε', *OBRAS]
    rows = [[C(h, 'head') for h in head]]
    style = [('GRID', (0, 0), (-1, -1), 0.4, RULE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
             ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
             ('BACKGROUND', (0, 0), (-1, 0), ACCENT)]
    for sigma in r['sigmas']:
        first = len(rows)
        for eps in r['eps']:
            x = r['row'][sigma, eps]
            st = 'cellbold' if (sigma, eps) == (DEF_SIGMA, DEF_EPS) else 'cell'
            rows.append([C(f'{sigma:g}', 'cellbold' if sigma == DEF_SIGMA else 'cell'), C(f'{eps:g}', st)]
                        + [C(fmt(x[k]), st) for k in OBRAS])
        style.append(('SPAN', (0, first), (0, len(rows) - 1)))
        if sigma == DEF_SIGMA:
            style.append(('BACKGROUND', (0, first), (-1, len(rows) - 1), HILITE))
    i = len(rows)
    rows.append([C('Similitud coseno (vector database)', 'cellbold'), '']
                + [C(fmt(r['cos'][k]), 'cellbold') for k in OBRAS])
    style += [('SPAN', (0, i), (1, i)), ('BACKGROUND', (0, i), (-1, i), COSBG),
              ('LINEABOVE', (0, i), (-1, i), 1.2, ACCENT)]
    t = Table(rows, colWidths=[3.0 * cm, 3.0 * cm, 2.6 * cm, 2.6 * cm, 2.6 * cm], repeatRows=1)
    t.setStyle(TableStyle(style))
    return t


def chunk_table():
    head = ['troceo', 'fragmentos', 'palabras por fragmento (media)', 'fragmentos de menos de 20 palabras',
            '<i>M</i> (máx. fragmentos de una obra)', 'traslape']
    rows = [[C(h, 'head') for h in head]]
    overlap = {'propio': '1 oración', 'sentence': 'oraciones, hasta 25 palabras', 'recursive': 'no',
               'semantic': 'no'}
    for r in R.values():
        rows.append([C(r['name'], 'cellleft'), C(f'{r["n_chunks"]:,}'), C(f'{r["words"].mean():.0f}'),
                     C(f'{np.mean(r["words"] < 20):.1%}'.replace('%', '&nbsp;%')), C(f'{r["M"]}'),
                     C(overlap[r['key']])])
    t = Table(rows, colWidths=[3.2 * cm, 2.4 * cm, 2.6 * cm, 2.8 * cm, 2.9 * cm, 2.9 * cm])
    t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), 0.4, RULE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                           ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
                           ('BACKGROUND', (0, 0), (-1, 0), ACCENT), ('BACKGROUND', (0, 1), (-1, 1), COSBG)]))
    return t


def best_sigma(r, k='obra@1'):
    """σ con el mayor obra@k (con ε por defecto); en empate, el de mayor obra@5."""
    return max(r['sigmas'], key=lambda s: (round(r['row'][s, DEF_EPS][k], 2), r['row'][s, DEF_EPS]['obra@5']))


def summary_table():
    head1 = ['troceo', f'familiaridad, σ = {DEF_SIGMA:g}, ε = {DEF_EPS:g}', '', '',
             'familiaridad, mejor σ (obra@1)', '', '', '', 'similitud coseno', '', '']
    head2 = ['', *OBRAS, 'σ', *OBRAS, *OBRAS]
    rows = [[C(h, 'head') for h in head1], [C(h, 'head') for h in head2]]
    style = [('GRID', (0, 0), (-1, -1), 0.4, RULE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
             ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
             ('BACKGROUND', (0, 0), (-1, 1), ACCENT), ('SPAN', (0, 0), (0, 1)), ('SPAN', (1, 0), (3, 0)),
             ('SPAN', (4, 0), (7, 0)), ('SPAN', (8, 0), (10, 0)),
             ('BACKGROUND', (1, 2), (3, -1), HILITE), ('BACKGROUND', (8, 2), (10, -1), COSBG),
             ('LINEBEFORE', (1, 0), (1, -1), 1.2, ACCENT), ('LINEBEFORE', (4, 0), (4, -1), 1.2, ACCENT),
             ('LINEBEFORE', (8, 0), (8, -1), 1.2, ACCENT)]
    for r in R.values():
        d, sb = r['row'][DEF_SIGMA, DEF_EPS], best_sigma(r)
        b = r['row'][sb, DEF_EPS]
        rows.append([C(r['name'], 'cellleft'), *[C(fmt(d[k])) for k in OBRAS], C(f'{sb:g}'),
                     *[C(fmt(b[k])) for k in OBRAS], *[C(fmt(r['cos'][k])) for k in OBRAS]])
    t = Table(rows, colWidths=[3.2 * cm] + [1.3 * cm] * 3 + [1.25 * cm] + [1.3 * cm] * 6)
    t.setStyle(TableStyle(style))
    return t


# ------------------------------------------------------------------ texto
def method_bullets(r):
    d = {s: r['row'][s, DEF_EPS] for s in r['sigmas']}
    sb = best_sigma(r)
    sp = {s: spread(r, s) for s in r['sigmas']}
    moves = [s for s in r['sigmas'] if sp[s] > 1e-9]
    dflt = (', el valor por defecto' if sb == DEF_SIGMA
            else f'; con σ = {DEF_SIGMA:g}, el valor por defecto, da {fmt(d[DEF_SIGMA]["obra@1"])}')
    v5 = {s: round(d[s]['obra@5'], 2) for s in r['sigmas']}
    lo5, hi5 = min(v5, key=v5.get), [s for s in r['sigmas'] if v5[s] == max(v5.values())]
    out = [f'obra@1 es máximo con σ = {sb:g} ({fmt(d[sb]["obra@1"])}){dflt}. obra@5 va de {v5[lo5]:.2f} '
           f'(σ&nbsp;=&nbsp;{lo5:g}) a {max(v5.values()):.2f} (σ&nbsp;=&nbsp;{" y ".join(f"{s:g}" for s in hi5)}).']
    if moves:
        same = [s for s in r['sigmas'] if all(sp[t] < 1e-9 for t in r['sigmas'] if t >= s)]
        out.append(f'ε mueve obra@K a lo más {max(sp.values()):.2f}, sólo con σ '
                   f'{"=" if len(moves) == 1 else "≤"} {max(moves):g}'
                   + (f'; con σ&nbsp;≥&nbsp;{min(same):g} las tres filas de cada σ son idénticas.' if same else '.'))
    else:
        out.append('Las tres filas de ε de cada σ son idénticas.')
    out.append(f'Coseno: {fmt(r["cos"]["obra@1"])}, {fmt(r["cos"]["obra@3"])} y {fmt(r["cos"]["obra@5"])} '
               f'(obra@1, @3, @5).')
    return out


def describe_chunker(r):
    c = r['chunking']
    if r['key'] == 'sentence':
        return (f'Oraciones completas hasta {c["max_words"]} palabras; cada fragmento repite las últimas '
                f'oraciones del anterior, hasta {c["overlap_words"]} palabras.')
    if r['key'] == 'recursive':
        return (f'Corta por párrafos; si un trozo pasa de {c["max_words"]} palabras, por oraciones y luego '
                f'por palabras. Sin traslape.')
    return (f'Corta donde cambia el tema: compara cada oración con las {c["similarity_window"]} anteriores '
            f'(coseno de embeddings SONAR) y corta en los mínimos de similitud (umbral {c["threshold"]:g}); los '
            f'grupos de más de {c["max_words"]} palabras se parten por oraciones. Sin traslape.')


def at(r, s=DEF_SIGMA):
    return r['row'][s, DEF_EPS]


def triple(x):
    return ' / '.join(fmt(x[k]) for k in OBRAS)


P0, SEN, REC, SEM = (R[k] for k in ('propio', 'sentence', 'recursive', 'semantic'))
best = {k: best_sigma(r) for k, r in R.items()}
top = {k: at(r, best[k])['obra@1'] for k, r in R.items()}
sem_max = {k: max(at(SEM, s)[k] for s in SEM['sigmas']) for k in OBRAS}
cos_rng = {k: (min(r['cos'][k] for r in CHONKIE), max(r['cos'][k] for r in CHONKIE)) for k in OBRAS}
eps_max = max(spread(r, s) for r in R.values() for s in r['sigmas'])
# Lo que afirma el texto; si los resultados cambian, el script falla en lugar de escribir algo falso.
assert max(top, key=top.get) == 'semantic' and at(SEM)['obra@1'] > at(P0)['obra@1']
assert sem_max['obra@1'] > SEM['cos']['obra@1'] and sem_max['obra@5'] < SEM['cos']['obra@5']
assert all(at(r)[k] < at(P0)[k] for r in (SEN, REC) for k in OBRAS)
assert all(P0['cos'][k] >= r['cos'][k] for r in CHONKIE for k in OBRAS)
assert best['semantic'] < best['propio'] and top['semantic'] < P0['cos']['obra@1']
low = SEM['sigmas'][0]

lectura = B([
    f'<b>SemanticChunker es el único que mejora la familiaridad.</b> obra@1 llega a {fmt(top["semantic"])} con σ = '
    f'{best["semantic"]:g}, frente a {fmt(top["propio"])} del troceo propio (con σ = {best["propio"]:g}); con '
    f'σ = {DEF_SIGMA:g} da {triple(at(SEM))} (obra@1 / @3 / @5) frente a {triple(at(P0))}.',
    f'Con SemanticChunker la familiaridad supera al coseno con los mismos fragmentos en obra@1 '
    f'({fmt(sem_max["obra@1"])} frente a {fmt(SEM["cos"]["obra@1"])}), empata en obra@3 '
    f'({fmt(sem_max["obra@3"])} frente a {fmt(SEM["cos"]["obra@3"])}) y queda abajo en obra@5 '
    f'({fmt(sem_max["obra@5"])} frente a {fmt(SEM["cos"]["obra@5"])}). Su mejor obra@1 '
    f'({fmt(top["semantic"])}) queda {P0["cos"]["obra@1"] - top["semantic"]:.2f} por debajo del mejor coseno de '
    f'todos, el del troceo propio ({fmt(P0["cos"]["obra@1"])}).'
    if round(sem_max['obra@3'], 2) == round(SEM['cos']['obra@3'], 2) else
    f'Con SemanticChunker la familiaridad supera al coseno con los mismos fragmentos en obra@1 '
    f'({fmt(sem_max["obra@1"])} frente a {fmt(SEM["cos"]["obra@1"])}) y queda abajo en obra@5 '
    f'({fmt(sem_max["obra@5"])} frente a {fmt(SEM["cos"]["obra@5"])}).',
    f'SentenceChunker y RecursiveChunker empeoran la familiaridad en las tres columnas: con σ = {DEF_SIGMA:g}, '
    f'{triple(at(SEN))} y {triple(at(REC))}, frente a {triple(at(P0))} del troceo propio. RecursiveChunker es el '
    f'peor (obra@1 máximo {fmt(top["recursive"])}).',
    f'La similitud coseno empeora con los tres chunkers de chonkie: obra@1 baja de {fmt(P0["cos"]["obra@1"])} a '
    f'{fmt(cos_rng["obra@1"][0])}–{fmt(cos_rng["obra@1"][1])} y obra@5 de {fmt(P0["cos"]["obra@5"])} a '
    f'{fmt(cos_rng["obra@5"][0])}–{fmt(cos_rng["obra@5"][1])}.',
    f'Con SemanticChunker el mejor σ es más bajo: es máximo con σ = {best["semantic"]:g} (sus fragmentos son más '
    f'cortos, {SEM["words"].mean():.0f} palabras en promedio, y <i>M</i> = {SEM["M"]}) y con σ = {low:g} ya da '
    f'obra@1 = {fmt(at(SEM, low)["obra@1"])}, frente a {fmt(at(P0, low)["obra@1"])} del troceo propio.',
    f'ε entre {min(P0["eps"]):g} y {max(P0["eps"]):g} sigue sin importar: en los cuatro troceos mueve obra@K a lo '
    f'más {eps_max:.2f}.',
    f'Con {D0["n_validas"]} preguntas, cada pregunta vale {1 / D0["n_validas"]:.3f}: una diferencia de 0.01 a 0.03 '
    'son de una a tres preguntas.',
])

story = [
    P(TITLE, 'h1'),
    P(f'EAM-RAG · {D0["n_obras"]} obras · {D0["n_validas"]} preguntas sobre el corpus · SentenceChunker, '
      f'RecursiveChunker y SemanticChunker (chonkie {CHONKIE[0]["chunking"].get("chonkie", "")})', 'sub'),
    P('Es el mismo barrido de σ y ε que en <i>Familiaridad: barrido de σ y ε</i>, pero con los fragmentos de '
      'los tres chunkers de chonkie en lugar del troceo propio. Para cada método se construyó un índice nuevo: '
      f'se trocearon las {D0["n_obras"]} obras (máximo {CHONKIE[0]["chunking"]["max_words"]} palabras por '
      'fragmento, receta en español), se calcularon los embeddings SONAR de los fragmentos (n = 1024 rasgos), '
      'se cuantizaron por cuantiles en m = 16 niveles (cortes calculados con los fragmentos de ese método) y '
      'se registraron en la memoria de su obra. Cada obra <i>k</i> se puntúa con la familiaridad'),
    P('<i>F</i> = Σ<sub>j</sub> log(<i>W</i><sub>j</sub> + ε),&nbsp;&nbsp;&nbsp;&nbsp;'
      '<i>W</i><sub>j</sub> = Σ<sub>i</sub> <i>R</i>[i, j] · <i>G</i>(i, v<sub>j</sub>) · <i>M</i> / '
      '<i>N</i><sub>k</sub>', 'formula'),
    P('donde <i>R</i> son los conteos de la memoria, <i>G</i> una gaussiana de ancho σ · m centrada en el valor '
      'de la pregunta en el rasgo <i>j</i>, <i>N</i> los fragmentos registrados en la obra y <i>M</i> el máximo '
      'entre las obras, que cambia con el troceo. No se usa el umbral min_z. <b>obra@K</b> es la fracción de las '
      f'{D0["n_validas"]} preguntas cuya obra correcta queda entre las K primeras obras distintas del ranking. '
      'La similitud coseno usa los mismos fragmentos y embeddings: el puntaje de cada obra es el coseno máximo '
      'entre la pregunta y sus fragmentos.'),
    Spacer(1, 2),
    KeepTogether([chunk_table(),
                  P('Fila gris: el troceo propio del índice actual, como referencia.', 'caption')]),
    KeepTogether([P('Resumen', 'h2'), summary_table(),
                  P(f'En azul, la configuración por defecto (σ = {DEF_SIGMA:g}, ε = {DEF_EPS:g}); en gris, la '
                    'similitud coseno con los fragmentos de cada troceo. «Mejor σ» es el que da el mayor obra@1 '
                    f'con ε = {DEF_EPS:g}.', 'caption')]),
    P('Lectura', 'h2'), *lectura,
]

for r in CHONKIE:
    story += [PageBreak(), P(r['name'], 'h2'), P(describe_chunker(r)),
              KeepTogether([sigma_table(r),
                            P(f'{r["n_chunks"]:,} fragmentos, <i>M</i> = {r["M"]}. Filas resaltadas: σ = '
                              f'{DEF_SIGMA:g} (en negritas, ε = {DEF_EPS:g}).', 'caption')]),
              *B(method_bullets(r))]

doc = SimpleDocTemplate(OUT, pagesize=letter, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                        topMargin=2.0 * cm, bottomMargin=2.2 * cm, title=TITLE, author='EAM-RAG')
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(f'PDF: {OUT}')
