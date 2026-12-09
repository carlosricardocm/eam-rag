# Genera FamiliaridadSigma.pdf: barrido de σ y ε del criterio familiarity frente a la similitud coseno,
# con obra@1, obra@3 y obra@5, con el troceo propio. Lee el índice store y
# results/familiarity_sigma.json, que produce:
#   python compare_familiarity.py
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
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(HERE, 'results')
OUT = os.path.join(ROOT, 'FamiliaridadSigma.pdf')
FONTS = r'C:\Windows\Fonts'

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
    'head': ParagraphStyle('head', parent=base, fontName='Arial-Bold', fontSize=9.5, leading=12,
                           alignment=TA_CENTER, spaceAfter=0, textColor=colors.white),
}


def P(t, s='body'):
    return Paragraph(t, S[s])


def B(items):
    return [Paragraph(i, S['bullet'], bulletText='•') for i in items]


def on_page(canv, doc):
    canv.saveState()
    canv.setFont('Arial', 8)
    canv.setFillColor(MUTED)
    canv.drawString(2.2 * cm, 1.3 * cm, 'Familiaridad: barrido de σ y ε')
    canv.drawRightString(letter[0] - 2.2 * cm, 1.3 * cm, f'{doc.page}')
    canv.setStrokeColor(RULE)
    canv.line(2.2 * cm, 1.6 * cm, letter[0] - 2.2 * cm, 1.6 * cm)
    canv.restoreState()


# ------------------------------------------------------------------ datos
D = json.load(open(os.path.join(RES, 'familiarity_sigma.json'), encoding='utf-8'))
META = json.load(open(os.path.join(HERE, 'store', 'store.json'), encoding='utf-8'))
CFG = META['config']
M = max(collections.Counter(c['work_id'] for c in META['chunks']).values())  # fragmentos de la obra más grande
FAM = [r for r in D['results'] if r['criterio'] == 'familiarity']
COS = next(r for r in D['results'] if r['criterio'] == 'coseno')
SIGMAS = sorted({r['sigma'] for r in FAM})
EPS = sorted({r['eps'] for r in FAM}, reverse=True)
ROW = {(r['sigma'], r['eps']): r for r in FAM}
DEF_SIGMA, DEF_EPS = CFG['sigma'], CFG['eps']


def fmt(v):
    return f'{v:.2f}'


# ------------------------------------------------------------------ tabla
OBRAS = ('obra@1', 'obra@3', 'obra@5')
head = ['σ', 'ε', *OBRAS]
rows = [[Paragraph(h, S['head']) for h in head]]
style = [('GRID', (0, 0), (-1, -1), 0.4, RULE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
         ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
         ('BACKGROUND', (0, 0), (-1, 0), ACCENT)]
for sigma in SIGMAS:
    first = len(rows)
    for eps in EPS:
        r = ROW[sigma, eps]
        st = 'cellbold' if (sigma, eps) == (DEF_SIGMA, DEF_EPS) else 'cell'
        rows.append([Paragraph(f'{sigma:g}', S['cellbold' if sigma == DEF_SIGMA else 'cell']),
                     Paragraph(f'{eps:g}', S[st])]
                    + [Paragraph(fmt(r[k]), S[st]) for k in OBRAS])
    style.append(('SPAN', (0, first), (0, len(rows) - 1)))
    if sigma == DEF_SIGMA:
        style.append(('BACKGROUND', (0, first), (-1, len(rows) - 1), HILITE))
cos_row = len(rows)
rows.append([Paragraph('Similitud coseno (vector database)', S['cellbold']), '']
            + [Paragraph(fmt(COS[k]), S['cellbold']) for k in OBRAS])
style += [('SPAN', (0, cos_row), (1, cos_row)), ('BACKGROUND', (0, cos_row), (-1, cos_row), COSBG),
          ('LINEABOVE', (0, cos_row), (-1, cos_row), 1.2, ACCENT)]
table = Table(rows, colWidths=[3.0 * cm, 3.0 * cm, 2.6 * cm, 2.6 * cm, 2.6 * cm], repeatRows=1)
table.setStyle(TableStyle(style))

# ------------------------------------------------------------------ cifras para el texto
d = {s: ROW[s, DEF_EPS] for s in SIGMAS}
best_at1 = max(SIGMAS, key=lambda s: d[s]['obra@1'])


def spread(s):
    """Máxima diferencia entre las filas de ε de un mismo σ, con los valores redondeados como en la tabla."""
    return max(abs(round(ROW[s, a][k], 2) - round(ROW[s, b][k], 2)) for a in EPS for b in EPS for k in OBRAS)


obra_spread = {s: spread(s) for s in SIGMAS}
obra_moves = [s for s in SIGMAS if obra_spread[s] > 1e-9]
all_same = min(s for s in SIGMAS if all(obra_spread[t] < 1e-9 for t in SIGMAS if t >= s))
s_def = DEF_SIGMA * 16
floor = M * np.exp(-15 ** 2 / (2 * s_def ** 2))

story = [
    P('Familiaridad: barrido de σ y ε', 'h1'),
    P(f'EAM-RAG · {D["n_obras"]} obras · {D["n_validas"]} preguntas sobre el corpus '
      f'· una memoria asociativa entrópica por obra', 'sub'),
    P('Cada obra tiene su memoria, con los embeddings SONAR de sus fragmentos (n = 1024 rasgos) cuantizados '
      'por cuantiles en m = 16 niveles. Para una pregunta, cada obra <i>k</i> se puntúa con la familiaridad'),
    P('<i>F</i> = Σ<sub>j</sub> log(<i>W</i><sub>j</sub> + ε),&nbsp;&nbsp;&nbsp;&nbsp;'
      '<i>W</i><sub>j</sub> = Σ<sub>i</sub> <i>R</i>[i, j] · <i>G</i>(i, v<sub>j</sub>) · <i>M</i> / '
      '<i>N</i><sub>k</sub>', 'formula'),
    P(f'donde <i>R</i> son los conteos de la memoria, <i>G</i> una gaussiana de ancho σ · m centrada en el '
      f'valor de la pregunta en el rasgo <i>j</i>, <i>N</i> los fragmentos registrados en la obra y <i>M</i> el '
      f'máximo entre las obras ({M}). No se usa el umbral min_z. <b>obra@K</b> es la fracción de las '
      f'{D["n_validas"]} preguntas cuya obra correcta queda entre las K primeras obras distintas del ranking.'),
    Spacer(1, 4),
    KeepTogether([table,
                  P(f'Filas resaltadas: σ = {DEF_SIGMA:g}, la configuración por defecto (en negritas, ε = '
                    f'{DEF_EPS:g}). En la similitud coseno, el puntaje de cada obra es el coseno máximo entre la '
                    f'pregunta y sus fragmentos, con los mismos embeddings; no depende de σ ni de ε.', 'caption')]),
    P('Lectura', 'h2'),
    *B([
        f'σ es lo que más cambia el resultado: obra@5 pasa de {fmt(d[SIGMAS[0]]["obra@5"])} con σ = {SIGMAS[0]:g} '
        f'a {fmt(d[SIGMAS[-1]]["obra@5"])} con σ = {SIGMAS[-1]:g}, y obra@1 es máximo con σ = {best_at1:g} '
        f'({fmt(d[best_at1]["obra@1"])}).',
        f'ε entre {min(EPS):g} y {max(EPS):g} casi no cambia nada: mueve obra@K a lo más '
        f'{max(obra_spread.values()):.2f} y sólo con σ {"=" if len(obra_moves) == 1 else "≤"} '
        f'{max(obra_moves):g}; con σ&nbsp;≥&nbsp;{all_same:g} las tres '
        f'filas de cada σ son idénticas. Con σ = {DEF_SIGMA:g}, ninguna <i>W</i> baja de <i>M</i> · '
        f'<i>G</i>(15) = {floor:.2f}, así que sumarle {max(EPS):g} o menos no cambia el orden de las obras.',
        f'La similitud coseno sigue arriba en las tres columnas: obra@1 {fmt(COS["obra@1"])}, obra@3 '
        f'{fmt(COS["obra@3"])} y obra@5 {fmt(COS["obra@5"])}, frente a {fmt(d[DEF_SIGMA]["obra@1"])}, '
        f'{fmt(d[DEF_SIGMA]["obra@3"])} y {fmt(d[DEF_SIGMA]["obra@5"])} de la familiaridad con σ = '
        f'{DEF_SIGMA:g} y ε = {DEF_EPS:g}.',
    ]),
]

doc = SimpleDocTemplate(OUT, pagesize=letter, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                        topMargin=2.0 * cm, bottomMargin=2.2 * cm, title='Familiaridad: barrido de σ y ε',
                        author='EAM-RAG')
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(f'PDF: {OUT}')
