"""Relatório PDF de descarte de equipamentos (reportlab)."""
import io
from collections import Counter
from datetime import date
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, KeepTogether
from .. import config as C

AZUL = colors.HexColor("#12304f")
CINZA = colors.HexColor("#eef2f6")
LINHA = colors.HexColor("#b9c4cf")


def br(v):
    try:
        return date.fromisoformat(str(v)[:10]).strftime("%d/%m/%Y") if v else "—"
    except ValueError:
        return str(v)

def p(texto, estilo):
    return Paragraph(escape(str(texto)) if texto not in (None, "") else "—", estilo)


class _Canvas(canvas.Canvas):
    """Canvas que escreve 'Página x de y' e o rodapé em todas as páginas."""
    def __init__(self, *a, **k):
        self._rodape = k.pop("rodape", "")
        super().__init__(*a, **k)
        self._estados = []

    def showPage(self):
        self._estados.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._estados)
        for e in self._estados:
            self.__dict__.update(e)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.grey)
            self.drawString(1.5 * cm, 1 * cm, self._rodape)
            self.drawRightString(landscape(A4)[0] - 1.5 * cm, 1 * cm, f"Página {self._pageNumber} de {total}")
            super().showPage()
        super().save()


def relatorio_descarte(lote, itens):
    """Gera o PDF de um lote de descarte e devolve os bytes."""
    ss = getSampleStyleSheet()
    n = ParagraphStyle("n", parent=ss["Normal"], fontName="Helvetica", fontSize=9, leading=11)
    pq = ParagraphStyle("pq", parent=n, fontSize=8, leading=10)
    cab = ParagraphStyle("cab", parent=pq, textColor=colors.white, fontName="Helvetica-Bold")
    rot = ParagraphStyle("rot", parent=n, textColor=colors.HexColor("#5b6975"), fontSize=8)
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=16, textColor=AZUL, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=n, fontName="Helvetica-Bold", fontSize=11, textColor=AZUL, spaceBefore=10, spaceAfter=4)
    centro = ParagraphStyle("c", parent=n, alignment=1)

    buf = io.BytesIO()
    larg = landscape(A4)[0] - 3 * cm
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                            topMargin=1.3 * cm, bottomMargin=1.8 * cm,
                            title=f"Descarte {lote['codigo']}", author=C.ORGAO)
    s = []
    s.append(p(C.ORGAO.upper(), ParagraphStyle("o", parent=n, fontName="Helvetica-Bold", fontSize=11, alignment=1)))
    s.append(p(C.SETOR, ParagraphStyle("st", parent=n, alignment=1, textColor=colors.HexColor("#5b6975"))))
    s.append(Spacer(1, 6))
    s.append(p("Relatório de Descarte de Equipamentos de TI", h1))

    situacao = lote["status"] + (" (rascunho, ainda não concluído)" if lote["status"] == C.DESC_EM_PREPARO else "")
    info = [
        [p("Código do lote", rot), p(lote["codigo"], n), p("Data de emissão", rot), p(br(date.today().isoformat()), n),
         p("Situação", rot), p(situacao, n)],
        [p("Data de abertura", rot), p(br(lote["criada"]), n), p("Data de conclusão", rot), p(br(lote["concluida"]), n),
         p("Processo / termo nº", rot), p(lote["processo"], n)],
        [p("Responsável técnico", rot), p(lote["responsavel"], n), p("Destino", rot), p(lote["destino"], n),
         p("Destinatário / empresa", rot), p(lote["destinatario"], n)],
    ]
    t = Table(info, colWidths=[3.2 * cm, 5.3 * cm, 3.2 * cm, 5.3 * cm, 3.6 * cm, larg - 20.6 * cm])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, LINHA), ("INNERGRID", (0, 0), (-1, -1), 0.25, LINHA),
                           ("BACKGROUND", (0, 0), (-1, -1), CINZA), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    s.append(t)

    s.append(p("Equipamentos a descartar", h2))
    cols = [1.0, 2.6, 3.2, 5.2, 3.6, 4.6, 3.8, 2.7]
    linhas = [[p(x, cab) for x in ("Nº", "Patrimônio", "Tipo", "Marca / modelo", "Nº de série", "Local de origem",
                                   "Motivo", "Condição")]]
    for i, it in enumerate(itens, 1):
        linhas.append([p(i, pq), p(it["patrimonio"], pq), p(it["tipo"], pq), p(it["descricao"], pq), p(it["serie"], pq),
                       p(it["local"], pq), p(it["motivo"], pq), p(it["condicao"], pq)])
    if not itens:
        linhas.append([p("Nenhum equipamento neste lote.", pq)] + [""] * 7)
    t = Table(linhas, colWidths=[c * cm for c in cols], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("GRID", (0, 0), (-1, -1), 0.25, LINHA),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CINZA]),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    s.append(t)

    por_tipo = Counter((it["tipo"] or "Sem tipo") for it in itens)
    resumo = [[p("Tipo", cab), p("Quantidade", cab)]] + [[p(k, pq), p(v, centro)] for k, v in sorted(por_tipo.items())]
    resumo.append([p("Total de equipamentos", pq), p(len(itens), centro)])
    rt = Table(resumo, colWidths=[6 * cm, 3 * cm], hAlign="LEFT")
    rt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("GRID", (0, 0), (-1, -1), 0.25, LINHA),
                            ("BACKGROUND", (0, -1), (-1, -1), CINZA)]))
    s.append(KeepTogether([p("Resumo por tipo", h2), rt]))

    if lote["obs"]:
        s.append(KeepTogether([p("Observações", h2), p(lote["obs"], n)]))
    if lote["status"] == C.DESC_CANCELADO:
        s.append(KeepTogether([p("Lote cancelado", h2), p(f"Em {br(lote['cancelada'])}: {lote['motivo_cancelamento']}", n)]))

    s.append(Spacer(1, 10))
    s.append(p("Declaro que os equipamentos relacionados acima foram avaliados e considerados inservíveis para uso "
               "no órgão, devendo receber o destino indicado neste relatório.", n))
    s.append(Spacer(1, 38))
    resp = f"Responsável técnico - {lote['responsavel']}" if lote["responsavel"] else "Responsável técnico"
    ass = Table([[p("_" * 42, centro), p("_" * 42, centro)],
                 [p(resp, centro), p("Autoridade responsável / Secretário(a)", centro)]], colWidths=[larg / 2, larg / 2])
    s.append(KeepTogether([ass]))

    rodape = f"{C.ORGAO} · Descarte {lote['codigo']} · gerado em {br(date.today().isoformat())}"
    doc.build(s, canvasmaker=lambda *a, **k: _Canvas(*a, rodape=rodape, **k))
    return buf.getvalue()
