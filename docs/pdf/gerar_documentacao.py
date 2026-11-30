"""Gera docs/Guardiao_Hidrico_Documentacao_Tecnica.pdf.

Uso, a partir da raiz do repositório:
    .venv/Scripts/python.exe -m pip install -r docs/pdf/requirements.txt
    .venv/Scripts/python.exe docs/pdf/gerar_documentacao.py

Os números do documento (linhas de código, testes, rotas, versões) são lidos do próprio repositório
na hora da geração. As capturas de tela vêm de docs/img/.
"""
from __future__ import annotations

import io
import json
import math
import re
from datetime import date
from html import escape
from pathlib import Path

from PIL import Image as PILImage
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

RAIZ = Path(__file__).resolve().parents[2]
IMG = RAIZ / "docs" / "img"
SAIDA = RAIZ / "docs" / "Guardiao_Hidrico_Documentacao_Tecnica.pdf"

# ================================================================ fontes
FONTES = Path("C:/Windows/Fonts")
try:
    for nome, arq in [("Segoe", "segoeui.ttf"), ("Segoe-Bold", "segoeuib.ttf"), ("Segoe-Italic", "segoeuii.ttf"),
                      ("Segoe-BoldItalic", "segoeuiz.ttf"), ("Segoe-Semi", "seguisb.ttf"),
                      ("Mono", "consola.ttf"), ("Mono-Bold", "consolab.ttf"),
                      ("Mono-Italic", "consolai.ttf"), ("Mono-BoldItalic", "consolaz.ttf")]:
        pdfmetrics.registerFont(TTFont(nome, str(FONTES / arq)))
    registerFontFamily("Segoe", normal="Segoe", bold="Segoe-Bold", italic="Segoe-Italic", boldItalic="Segoe-BoldItalic")
    registerFontFamily("Mono", normal="Mono", bold="Mono-Bold", italic="Mono-Italic", boldItalic="Mono-BoldItalic")
    F, FB, FS, FI, FM = "Segoe", "Segoe-Bold", "Segoe-Semi", "Segoe-Italic", "Mono"
except Exception:  # fora do Windows: fontes padrão do PDF
    F, FB, FS, FI, FM = "Helvetica", "Helvetica-Bold", "Helvetica-Bold", "Helvetica-Oblique", "Courier"

# ================================================================ cores
INK = colors.HexColor("#0F172A")
MUT = colors.HexColor("#64748B")
LINHA = colors.HexColor("#DCE1E7")
CLARO = colors.HexColor("#EEF2F6")
FUNDO = colors.HexColor("#F4F6F8")
PRI = colors.HexColor("#0E7490")
PRI_CLARO = colors.HexColor("#E6F3F6")
OK = colors.HexColor("#15803D")
INFO = colors.HexColor("#1D4ED8")
WARN = colors.HexColor("#B45309")
BAD = colors.HexColor("#B91C1C")
OK_F, WARN_F, BAD_F, INFO_F = (colors.HexColor(c) for c in ("#ECFDF3", "#FFF7E8", "#FEF1F1", "#EEF3FE"))

PAGINA_L, PAGINA_A = A4
MARGEM_X, MARGEM_TOPO, MARGEM_BASE = 2.0 * cm, 2.3 * cm, 2.0 * cm
W = PAGINA_L - 2 * MARGEM_X

# ================================================================ dados do repositório


def linhas(*padroes: str) -> int:
    total = 0
    for padrao in padroes:
        for arq in RAIZ.glob(padrao):
            if "node_modules" not in arq.parts and "__pycache__" not in arq.parts:
                total += sum(1 for _ in arq.open(encoding="utf-8", errors="ignore"))
    return total


INO = (RAIZ / "firmware/GuardiaoHidrico/GuardiaoHidrico.ino").read_text(encoding="utf-8")
DASH = (RAIZ / "firmware/GuardiaoHidrico/dashboard.h").read_text(encoding="utf-8")
HTML_BYTES = len(DASH[DASH.index('R"rawliteral(') + 13: DASH.rindex(")rawliteral")].encode("utf-8"))
VERSAO_FW = re.search(r'#define FIRMWARE_VERSAO "([^"]+)"', INO).group(1)
N_ROTAS = len(re.findall(r"server\.on\(", INO))
N_TESTES = sum(len(re.findall(r"^\s+def test_", p.read_text(encoding="utf-8"), re.M))
               for p in (RAIZ / "app/tests").glob("test_*.py"))
L_INO = linhas("firmware/GuardiaoHidrico/GuardiaoHidrico.ino")
L_DASH = linhas("firmware/GuardiaoHidrico/dashboard.h")
L_PY = linhas("app/*.py", "app/core/*.py", "app/adapters/*.py", "app/ui/*.py")
L_TESTES = linhas("app/tests/*.py")
L_APP = linhas("mobile/src/**/*.ts", "mobile/src/**/*.tsx")


def versao_npm(pacote: str, padrao: str) -> str:
    try:
        return json.loads((RAIZ / "mobile/node_modules" / pacote / "package.json").read_text(encoding="utf-8"))["version"]
    except Exception:
        return padrao


def versao_py(modulo: str, padrao: str) -> str:
    try:
        return __import__(modulo).__version__
    except Exception:
        return padrao


import reportlab  # noqa: E402  (versão para a tabela de ferramentas)
import sys  # noqa: E402

V = {
    "python": sys.version.split()[0], "streamlit": versao_py("streamlit", "1.50.0"),
    "plotly": versao_py("plotly", "6.3.1"), "reportlab": reportlab.Version,
    "expo": versao_npm("expo", "58.0.14"), "rn": versao_npm("react-native", "0.88.0"),
    "react": versao_npm("react", "19.3.0"), "ts": versao_npm("typescript", "6.0.3"),
    "router": versao_npm("expo-router", "58.0.23"), "bp": versao_npm("expo-build-properties", "58.0.12"),
}
try:
    import sqlite3
    V["sqlite"] = sqlite3.sqlite_version
except Exception:
    V["sqlite"] = "3.x"

# ================================================================ estilos
ST = {
    "corpo": ParagraphStyle("corpo", fontName=F, fontSize=9.6, leading=14.2, textColor=INK, spaceAfter=6),
    "h1": ParagraphStyle("H1", fontName=FB, fontSize=18, leading=22, textColor=INK, spaceAfter=4, keepWithNext=1),
    "h2": ParagraphStyle("H2", fontName=FS, fontSize=12, leading=16, textColor=INK, spaceBefore=12, spaceAfter=5,
                         keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName=FB, fontSize=8, leading=11, textColor=MUT, spaceBefore=8, spaceAfter=3,
                         keepWithNext=1),
    "intro": ParagraphStyle("intro", fontName=F, fontSize=10.5, leading=15.5, textColor=MUT, spaceAfter=10),
    "legenda": ParagraphStyle("legenda", fontName=FI, fontSize=8, leading=10.5, textColor=MUT, alignment=TA_CENTER,
                              spaceBefore=3, spaceAfter=10),
    "cel": ParagraphStyle("cel", fontName=F, fontSize=8.2, leading=10.8, textColor=INK),
    "cab": ParagraphStyle("cab", fontName=FB, fontSize=7.4, leading=9.5, textColor=MUT),
    "cod": ParagraphStyle("cod", fontName=FM, fontSize=7.5, leading=9.6, textColor=INK),
    "item": ParagraphStyle("item", fontName=F, fontSize=9.6, leading=14, textColor=INK, leftIndent=13,
                           bulletIndent=2, spaceAfter=2.5),
    "nota": ParagraphStyle("nota", fontName=F, fontSize=9, leading=13, textColor=INK),
    "toc1": ParagraphStyle("toc1", fontName=FS, fontSize=9.8, leading=15.5, textColor=INK, spaceBefore=1.5),
    "toc2": ParagraphStyle("toc2", fontName=F, fontSize=8.8, leading=12.2, textColor=MUT, leftIndent=16),
}

# ================================================================ blocos de texto
story: list = []
_num = {"h1": 0, "h2": 0, "rot": ""}


def c(txt: str) -> str:
    """Trecho de código no meio do texto."""
    return f'<font name="{FM}" size="8.6" color="#0E5A70">{escape(txt)}</font>'


def p(txt: str, estilo: str = "corpo"):
    story.append(Paragraph(txt, ST[estilo]))


def h1(titulo: str, rotulo: str | None = None, intro: str | None = None):
    if rotulo is None:
        _num["h1"] += 1
        rotulo = str(_num["h1"])
    _num["h2"] = 0
    _num["rot"] = rotulo
    story.append(PageBreak())
    par = Paragraph(f'<font color="#0E7490">{rotulo}</font>&nbsp;&nbsp;{titulo}', ST["h1"])
    par._toc = (0, f"{rotulo}&nbsp;&nbsp;{titulo}")
    story.append(par)
    story.append(Table([[""]], colWidths=[W], rowHeights=[2],
                       style=[("LINEABOVE", (0, 0), (-1, 0), 1.6, PRI)]))
    story.append(Spacer(1, 8))
    if intro:
        p(intro, "intro")


def h2(titulo: str):
    _num["h2"] += 1
    rot = f"{_num['rot']}.{_num['h2']}" if _num["rot"] else ""
    par = Paragraph(f'<font color="#0E7490">{rot}</font>&nbsp;&nbsp;{titulo}' if rot else titulo, ST["h2"])
    par._toc = (1, f"{rot}&nbsp;&nbsp;{titulo}" if rot else titulo)
    story.append(par)


def h3(titulo: str):
    story.append(Paragraph(titulo.upper(), ST["h3"]))


def itens(lista, numerada: bool = False):
    for i, t in enumerate(lista, 1):
        story.append(Paragraph(t, ST["item"], bulletText=f"{i}." if numerada else "•"))
    story.append(Spacer(1, 4))


def _com_titulo(partes: list) -> KeepTogether:
    """Junta o subtítulo anterior (se houver) ao bloco, para não ficar sozinho no pé da página."""
    if story and isinstance(story[-1], Paragraph) and story[-1].style.name in ("H2", "h3"):
        partes.insert(0, story.pop())
    return KeepTogether(partes)


def tabela(linhas_: list[list[str]], larguras: list[float], cab: bool = True, zebra: bool = False):
    dados = []
    for i, linha in enumerate(linhas_):
        estilo = ST["cab"] if (cab and i == 0) else ST["cel"]
        dados.append([Paragraph(str(x), estilo) for x in linha])
    t = Table(dados, colWidths=[W * f for f in larguras], repeatRows=1 if cab else 0)
    estilos = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINHA),
        ("BOX", (0, 0), (-1, -1), 0.6, LINHA),
    ]
    if cab:
        estilos += [("BACKGROUND", (0, 0), (-1, 0), CLARO), ("LINEBELOW", (0, 0), (-1, 0), 0.8, LINHA)]
    if zebra:
        for r in range(1 if cab else 0, len(dados)):
            if r % 2 == 0:
                estilos.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#FAFBFC")))
    t.setStyle(TableStyle(estilos))
    if story and isinstance(story[-1], Paragraph) and story[-1].style.name in ("H2", "h3"):
        story.append(KeepTogether([story.pop(), t]))      # subtítulo nunca fica sozinho
    else:
        story.append(t)                                   # tabelas longas continuam na página seguinte
    story.append(Spacer(1, 9))
    return t


def codigo(txt: str, legenda: str | None = None):
    bloco = Table([[Preformatted(txt.strip("\n"), ST["cod"])]], colWidths=[W])
    bloco.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FUNDO), ("BOX", (0, 0), (-1, -1), 0.6, LINHA),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    partes = [bloco]
    if legenda:
        partes.append(Paragraph(legenda, ST["legenda"]))
    else:
        partes.append(Spacer(1, 9))
    story.append(_com_titulo(partes))


def nota(txt: str, cor=PRI, fundo=PRI_CLARO):
    t = Table([[Paragraph(txt, ST["nota"])]], colWidths=[W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fundo), ("LINEBEFORE", (0, 0), (0, 0), 3, cor),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(t)
    story.append(Spacer(1, 10))


def _imagem(im, largura: float, altura: float) -> Image:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    buf.seek(0)
    return Image(buf, width=largura, height=altura)


def figura(arquivo: str, largura: float, legenda: str, corte: tuple | None = None):
    """Imagem de docs/img, opcionalmente recortada (esq, topo, dir, base em px)."""
    caminho = IMG / arquivo
    im = PILImage.open(caminho)
    if corte:
        im = im.crop(corte)
    wpx, hpx = im.size
    img = _imagem(im, largura, largura * hpx / wpx)
    moldura = Table([[img]], colWidths=[largura + 2])
    moldura.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINHA),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story.append(_com_titulo([moldura, Paragraph(legenda, ST["legenda"])]))


def figuras_lado(arquivos: list[str], legenda: str, corte_altura: int | None = None, rotulos=None,
                 largura_total: float = W):
    gap = 8
    larg = (largura_total - gap * (len(arquivos) - 1)) / len(arquivos)
    celulas, sub = [], []
    for i, a in enumerate(arquivos):
        im = PILImage.open(IMG / a)
        if corte_altura:
            im = im.crop((0, 0, im.size[0], min(corte_altura, im.size[1])))
        wpx, hpx = im.size
        celulas.append(_imagem(im, larg - 2, (larg - 2) * hpx / wpx))
        sub.append(Paragraph(rotulos[i] if rotulos else "", ST["legenda"]))
    t = Table([celulas, sub] if rotulos else [celulas], colWidths=[larg] * len(arquivos))
    t.setStyle(TableStyle([("BOX", (0, 0), (0, 0), 0.6, LINHA)] +
                          [("BOX", (i, 0), (i, 0), 0.6, LINHA) for i in range(len(arquivos))] +
                          [("LEFTPADDING", (0, 0), (-1, -1), 1), ("RIGHTPADDING", (0, 0), (-1, -1), 1),
                           ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(_com_titulo([t, Paragraph(legenda, ST["legenda"])]))


def diagrama(d: Drawing, legenda: str):
    story.append(_com_titulo([d, Paragraph(legenda, ST["legenda"])]))


# ================================================================ desenho de diagramas


def caixa(d, x, y, w, h, titulo, linhas_=(), borda=PRI, fundo=colors.white, cor_titulo=INK, tam=8.6,
          tam_l=7.3, alinhar="meio"):
    d.add(Rect(x, y, w, h, rx=5, ry=5, strokeColor=borda, fillColor=fundo, strokeWidth=0.9))
    meio = x + w / 2
    n = len(linhas_)
    bloco = 11 + 10 * n
    ty = y + h / 2 + bloco / 2 - 9 if alinhar == "meio" else y + h - 13
    d.add(String(meio, ty, titulo, fontName=FB, fontSize=tam, fillColor=cor_titulo, textAnchor="middle"))
    for i, linha in enumerate(linhas_):
        d.add(String(meio, ty - 11 - i * 10, linha, fontName=F, fontSize=tam_l, fillColor=MUT, textAnchor="middle"))


def seta(d, x1, y1, x2, y2, cor=MUT, larg=0.9, rotulo=None, dupla=False, dx=0, dy=3, tracejada=False,
         tam_rot=6.8, ancora="middle", cor_rot=None):
    d.add(Line(x1, y1, x2, y2, strokeColor=cor, strokeWidth=larg,
               strokeDashArray=[3, 2] if tracejada else None))

    def ponta(xa, ya, xb, yb):
        ang = math.atan2(yb - ya, xb - xa)
        s = 5.5
        p1 = (xb - s * math.cos(ang - 0.42), yb - s * math.sin(ang - 0.42))
        p2 = (xb - s * math.cos(ang + 0.42), yb - s * math.sin(ang + 0.42))
        d.add(Polygon([xb, yb, p1[0], p1[1], p2[0], p2[1]], fillColor=cor, strokeColor=cor, strokeWidth=0.3))
    ponta(x1, y1, x2, y2)
    if dupla:
        ponta(x2, y2, x1, y1)
    if rotulo:
        d.add(String((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, rotulo, fontName=F, fontSize=tam_rot,
                     fillColor=cor_rot or cor, textAnchor=ancora))


def texto(d, x, y, t, tam=7, cor=MUT, fonte=None, ancora="middle"):
    d.add(String(x, y, t, fontName=fonte or F, fontSize=tam, fillColor=cor, textAnchor=ancora))


def diag_arquitetura() -> Drawing:
    d = Drawing(W, 236)
    # campo
    caixa(d, 0, 140, 118, 74, "Sensores", ["Vazão · YF-S201", "Água no piso · FC-37", "Nível · boia"],
          borda=MUT)
    caixa(d, 0, 20, 118, 74, "Atuadores", ["Válvula solenoide NF", "Bomba", "LEDs e buzzer"], borda=MUT)
    # controle
    caixa(d, 152, 20, 140, 194, "ESP32", ["Chave geral (armar)", "5 proteções locais", "Filtros de ruído",
                                          "Sinalização", "Parâmetros na flash (NVS)", "Wi-Fi: estação ou AP",
                                          "Servidor HTTP · porta 80"],
          borda=PRI, fundo=PRI_CLARO, tam=11, tam_l=7.6)
    seta(d, 118, 177, 152, 177, cor=INK, rotulo="leitura", dy=4)
    seta(d, 152, 57, 118, 57, cor=INK, rotulo="comando", dy=4)
    # supervisão
    clientes = [("Página embarcada", ["navegador · GET /", "atualiza a cada 1 s"], 160),
                ("Painel Python", ["Streamlit · histórico SQLite", "atualiza a cada 2 s"], 90),
                ("App mobile", ["Expo · React Native", "atualiza a cada 2 s"], 20)]
    for titulo, ls, y in clientes:
        caixa(d, 362, y, W - 362, 54, titulo, ls, borda=MUT)
        seta(d, 292, y + 27, 362, y + 27, cor=PRI, dupla=True)
    texto(d, 327, 228, "Wi-Fi · rede local", tam=7.4, cor=PRI, fonte=FB)
    texto(d, 327, 219, "HTTP/JSON", tam=7, cor=PRI)
    texto(d, 327, 6, "GET /api/telemetria · POST /api/<comando>", tam=6.8, cor=MUT)
    texto(d, 59, 114, "campo", tam=7, cor=MUT, fonte=FB)
    texto(d, 222, 6, "controle", tam=7, cor=MUT, fonte=FB)
    texto(d, 362 + (W - 362) / 2, 224, "supervisão", tam=7, cor=MUT, fonte=FB)
    return d


def diag_ligacoes() -> Drawing:
    d = Drawing(W, 236)
    caixa(d, 190, 6, 102, 214, "ESP32", ["DevKit", "ESP32 Dev Module"], borda=PRI, fundo=PRI_CLARO, tam=11,
          alinhar="topo")
    entradas = [("YF-S201 · vazão", "5 V → divisor 10k/20k", "GPIO 34", 150),
                ("FC-37 · piso", "saída D0 · LOW = molhado", "GPIO 27", 96),
                ("Boia · nível", "contato ao GND · pull-up", "GPIO 25", 42)]
    for titulo, sub, pino, y in entradas:
        caixa(d, 0, y - 20, 140, 40, titulo, [sub], borda=MUT, tam=8, tam_l=6.9)
        seta(d, 140, y, 190, y, cor=INK)
        texto(d, 196, y - 3, pino, tam=7.2, cor=PRI, fonte=FB, ancora="start")
    saidas = [("Relé 1 → válvula NF", "energizada = aberta", "GPIO 26", 166),
              ("Relé 2 → bomba", "", "GPIO 33", 128),
              ("Buzzer ativo", "", "GPIO 32", 90),
              ("LED verde", "", "GPIO 14", 54),
              ("LED vermelho", "", "GPIO 12", 18)]
    for titulo, sub, pino, y in saidas:
        caixa(d, 342, y - 14, W - 342, 28, titulo, [sub] if sub else [], borda=MUT, tam=8, tam_l=6.9)
        seta(d, 292, y, 342, y, cor=INK)
        texto(d, 286, y - 3, pino, tam=7.2, cor=PRI, fonte=FB, ancora="end")
    texto(d, 70, 226, "ENTRADAS", tam=7, cor=MUT, fonte=FB)
    texto(d, 342 + (W - 342) / 2, 226, "SAÍDAS", tam=7, cor=MUT, fonte=FB)
    return d


def diag_loop() -> Drawing:
    d = Drawing(W, 150)
    passos = [("server.handleClient()", "atende o HTTP"), ("amostraAgua()", "a cada 50 ms"),
              ("cicloControle()", "a cada 1 s"), ("atualizaSinais()", "LEDs e buzzer"),
              ("lerSerial()", "teclas do Monitor")]
    larg, gap = 82, (W - 5 * 82) / 4
    for i, (t, s) in enumerate(passos):
        x = i * (larg + gap)
        destaque = t == "cicloControle()"
        caixa(d, x, 78, larg, 44, t, [s], borda=PRI if destaque else MUT,
              fundo=PRI_CLARO if destaque else colors.white, tam=7.4, tam_l=6.8)
        if i < 4:
            seta(d, x + larg, 100, x + larg + gap, 100, cor=INK)
    # retorno do laço
    d.add(Line(W - larg / 2, 78, W - larg / 2, 62, strokeColor=INK, strokeWidth=0.9))
    d.add(Line(W - larg / 2, 62, larg / 2, 62, strokeColor=INK, strokeWidth=0.9))
    seta(d, larg / 2, 62, larg / 2, 78, cor=INK)
    texto(d, W / 2, 128, "cada tarefa confere millis() e só roda quando chega a sua vez; nenhuma espera bloqueia o laço",
          tam=7, cor=MUT)
    caixa(d, W / 2 - 150, 0, 300, 34, "isrVazao() · interrupção",
          ["roda a cada pulso do sensor de vazão e só incrementa o contador"], borda=WARN, fundo=WARN_F,
          tam=7.6, tam_l=6.8)
    seta(d, (larg + gap) * 2 + larg / 2, 34, (larg + gap) * 2 + larg / 2, 62, cor=WARN, tracejada=True)
    texto(d, (larg + gap) * 2 + larg / 2 + 6, 44, "contador de pulsos", tam=6.6, cor=WARN, ancora="start")
    texto(d, W / 2, 140, "laço principal (loop)", tam=7.2, cor=MUT, fonte=FB)
    return d


def diag_estados() -> Drawing:
    H, YT, YM, YB = 34, 142, 76, 8          # altura das caixas e linhas (topo, meio, base)
    d = Drawing(W, YT + H + 4)
    larg = 118
    pos = {"des": (0, YM), "nor": (172, YM), "vaz": (W - larg, YT), "fal": (W - larg, YM),
           "niv": (W - larg, YB), "ag": (172, YB)}
    estilo = {
        "des": ("DESARMADO", ["válvula fechada · só mede"], MUT, colors.white),
        "nor": ("OPERAÇÃO NORMAL", ["proteções ativas"], OK, OK_F),
        "vaz": ("ALERTA · VAZAMENTO", ["válvula e bomba desligadas"], BAD, BAD_F),
        "fal": ("FALHA · SOBREVAZÃO", ["tudo desligado · bloqueado"], BAD, BAD_F),
        "niv": ("NÍVEL BAIXO", ["bomba desligada"], WARN, WARN_F),
        "ag": ("AGUARDANDO REARME", ["nada volta sozinho"], WARN, WARN_F),
    }
    for k, (x, y) in pos.items():
        t, ls, cor, fundo = estilo[k]
        caixa(d, x, y, larg, H, t, ls, borda=cor, fundo=fundo, cor_titulo=cor, tam=7.6, tam_l=6.6)
    xn, xd = 172 + larg, W - larg
    alto, baixo = YM + H * 0.68, YM + H * 0.3
    # início, armar e desarmar
    d.add(Circle(14, YM + H + 24, 4.5, fillColor=INK, strokeColor=INK))
    seta(d, 14, YM + H + 19, 14, YM + H, cor=INK, rotulo="ao ligar", dx=22, dy=0)
    seta(d, larg, alto, 172, alto, cor=OK, rotulo="Armar", dy=4, cor_rot=OK)
    seta(d, 172, baixo, larg, baixo, cor=MUT, rotulo="Desarmar", dy=-9)
    texto(d, 145, YM - 12, "(de qualquer estado)", tam=6.2)
    # vazamento
    seta(d, xn - 18, YM + H, xd, YT + H * 0.35, cor=BAD, rotulo="piso 3 s · fluxo contínuo", dx=-36, dy=7,
         cor_rot=BAD)
    seta(d, xd + 10, YT, xn - 2, YM + H, cor=OK, rotulo="Rearmar", dx=14, dy=-6, cor_rot=OK)
    # falha
    seta(d, xn, alto, xd, alto, cor=BAD, rotulo="vazão > máx. por 2 s", dy=4, cor_rot=BAD)
    seta(d, xd, baixo, xn, baixo, cor=OK, rotulo="Rearmar", dy=-9, cor_rot=OK)
    # nível
    seta(d, xn - 18, YM, xd + 14, YB + H, cor=WARN, rotulo="boia: nível baixo", dx=28, dy=6, cor_rot=WARN)
    seta(d, xd, YB + H / 2, xn, YB + H / 2, cor=WARN, rotulo="reservatório enche", dy=4, cor_rot=WARN)
    seta(d, 231, YB + H, 231, YM, cor=OK, rotulo="Rearmar", dx=-20, dy=0, cor_rot=OK)
    return d


def diag_sequencia() -> Drawing:
    d = Drawing(W, 300)
    atores = [("Usuário", 32), ("Painel ou app", 165), ("ESP32", 318), ("Relé · válvula", W - 40)]
    for nome, x in atores:
        caixa(d, x - 42, 272, 84, 24, nome, [], borda=PRI if nome == "ESP32" else MUT,
              fundo=PRI_CLARO if nome == "ESP32" else colors.white, tam=7.8)
        d.add(Line(x, 272, x, 8, strokeColor=LINHA, strokeWidth=1, strokeDashArray=[3, 2]))
    xu, xp, xe, xv = (x for _, x in atores)

    def msg(xa, xb, y, t, cor=INK, tracejada=False):
        seta(d, xa, y, xb, y, cor=cor, tracejada=tracejada, rotulo=t, dy=4, tam_rot=6.9)
    msg(xp, xe, 250, "GET /api/telemetria")
    msg(xe, xp, 232, "JSON · valve_reported_state: \"aberta\"", cor=MUT, tracejada=True)
    msg(xu, xp, 206, "clica em Fechar válvula")
    msg(xp, xe, 184, "POST /api/valvula?acao=fechar", cor=PRI)
    msg(xe, xv, 164, "relé 1 desliga")
    texto(d, xe + 6, 146, "abre janela de ruído de 1,5 s", tam=6.6, ancora="start")
    texto(d, xe + 6, 137, "registra o evento", tam=6.6, ancora="start")
    msg(xe, xp, 118, "{\"ok\": true, \"msg\": \"Valvula fechada\"}", cor=MUT, tracejada=True)
    msg(xp, xe, 96, "GET /api/telemetria (logo em seguida)")
    msg(xe, xp, 78, "JSON · valve_reported_state: \"fechada\"", cor=MUT, tracejada=True)
    caixa(d, xp - 70, 34, 140, 28, "Comando confirmado", ["pela leitura, não pela resposta"], borda=OK,
          fundo=OK_F, cor_titulo=OK, tam=7.4, tam_l=6.5)
    texto(d, xe, 16, "o ciclo de leitura continua a cada 1–2 s", tam=6.6)
    return d


def diag_python() -> Drawing:
    d = Drawing(W, 226)
    caixa(d, 60, 172, 300, 46, "Interface (Streamlit)", ["main.py · ui/screens.py · ui/charts.py · CSS claro/escuro"],
          borda=PRI, fundo=PRI_CLARO, tam=9)
    caixa(d, 60, 100, 300, 44, "Contratos (core/contracts.py)", ["TelemetrySource · BenchControl"],
          borda=INK, tam=8.6)
    caixa(d, 0, 18, 168, 54, "Demonstração", ["MockTelemetrySource", "DemoController (relógio, cenário)"],
          borda=MUT, tam=8.2)
    caixa(d, 196, 18, 164, 54, "ESP32 real", ["EspHttpSource", "thread de leitura · validações"],
          borda=MUT, tam=8.2)
    caixa(d, W - 92, 100, 92, 44, "SQLite", ["core/storage.py", "leituras · eventos"], borda=WARN, fundo=WARN_F,
          tam=8.2)
    caixa(d, W - 92, 18, 92, 54, "ESP32", ["GET /api/telemetria", "POST /api/<comando>"], borda=PRI,
          fundo=PRI_CLARO, tam=8.4)
    seta(d, 210, 172, 210, 144, cor=INK, rotulo="usa", dx=12, dy=-2)
    seta(d, 84, 72, 120, 100, cor=MUT, tracejada=True, rotulo="implementa", dx=-30, dy=-2)
    seta(d, 278, 72, 300, 100, cor=MUT, tracejada=True, rotulo="implementa", dx=30, dy=-2)
    seta(d, 360, 45, W - 92, 45, cor=PRI, dupla=True, rotulo="HTTP", dy=4)
    seta(d, 330, 72, W - 92, 116, cor=WARN)
    texto(d, 352, 98, "grava", tam=6.8, cor=WARN)
    seta(d, 360, 190, W - 46, 144, cor=WARN, rotulo="consumo diário", dx=24, dy=6)
    return d


# ================================================================ páginas


def capa(canv, doc):
    canv.saveState()
    # faixa superior
    canv.setFillColor(INK)
    canv.rect(0, PAGINA_A - 13.5 * cm, PAGINA_L, 13.5 * cm, stroke=0, fill=1)
    canv.setFillColor(PRI)
    canv.rect(0, PAGINA_A - 13.5 * cm, PAGINA_L, 0.18 * cm, stroke=0, fill=1)
    # gota estilizada
    x0, y0 = MARGEM_X + 0.4 * cm, PAGINA_A - 4.6 * cm
    pth = canv.beginPath()
    pth.moveTo(x0, y0 + 1.25 * cm)
    pth.curveTo(x0 + 0.15 * cm, y0 + 0.85 * cm, x0 + 0.62 * cm, y0 + 0.45 * cm, x0 + 0.62 * cm, y0)
    pth.curveTo(x0 + 0.62 * cm, y0 - 0.36 * cm, x0 + 0.33 * cm, y0 - 0.62 * cm, x0, y0 - 0.62 * cm)
    pth.curveTo(x0 - 0.33 * cm, y0 - 0.62 * cm, x0 - 0.62 * cm, y0 - 0.36 * cm, x0 - 0.62 * cm, y0)
    pth.curveTo(x0 - 0.62 * cm, y0 + 0.45 * cm, x0 - 0.15 * cm, y0 + 0.85 * cm, x0, y0 + 1.25 * cm)
    canv.setFillColor(colors.HexColor("#22D3EE"))
    canv.drawPath(pth, stroke=0, fill=1)
    canv.setFillColor(colors.HexColor("#94A3B8"))
    canv.setFont(FB, 9)
    canv.drawString(MARGEM_X, PAGINA_A - 6.6 * cm, "DOCUMENTAÇÃO TÉCNICA")
    canv.setFillColor(colors.white)
    canv.setFont(FB, 30)
    canv.drawString(MARGEM_X, PAGINA_A - 7.9 * cm, "Guardião Hídrico")
    canv.drawString(MARGEM_X, PAGINA_A - 9.1 * cm, "Inteligente")
    canv.setFillColor(colors.HexColor("#CBD5E1"))
    canv.setFont(F, 11.5)
    canv.drawString(MARGEM_X, PAGINA_A - 10.3 * cm,
                    "Monitoramento e proteção de uma instalação hidráulica com ESP32:")
    canv.drawString(MARGEM_X, PAGINA_A - 10.95 * cm,
                    "firmware, comunicação, painel Python, app mobile e ferramentas.")
    # bloco de informações
    y = PAGINA_A - 15.6 * cm
    info = [("Projeto", "A3 · Sistemas Automatizados"), ("Instituição", "Universidade São Judas Tadeu"),
            ("Firmware", f"versão {VERSAO_FW} · API v1"), ("Data", "Novembro de 2026")]
    for rot, val in info:
        canv.setFillColor(MUT)
        canv.setFont(FB, 8)
        canv.drawString(MARGEM_X, y, rot.upper())
        canv.setFillColor(INK)
        canv.setFont(F, 11)
        canv.drawString(MARGEM_X + 3.2 * cm, y - 0.5, val)
        y -= 0.85 * cm
    # números
    y = 6.2 * cm
    caixas = [("3", "interfaces de supervisão"), ("1", "API HTTP/JSON comum"), ("5", "proteções locais no ESP32"),
              (str(N_TESTES), "testes automatizados")]
    larg = W / 4
    for i, (n, t) in enumerate(caixas):
        x = MARGEM_X + i * larg
        canv.setStrokeColor(LINHA)
        canv.setLineWidth(0.8)
        canv.line(x, y + 1.25 * cm, x, y - 0.6 * cm)
        canv.setFillColor(PRI)
        canv.setFont(FB, 22)
        canv.drawString(x + 0.35 * cm, y + 0.25 * cm, n)
        canv.setFillColor(MUT)
        canv.setFont(F, 8.5)
        canv.drawString(x + 0.35 * cm, y - 0.35 * cm, t)
    canv.setFillColor(MUT)
    canv.setFont(F, 7.5)
    canv.drawString(MARGEM_X, 2.0 * cm, "Repositório: github.com/Ceistutis/Guardi-o-H-drico · licença MIT")
    canv.restoreState()


def moldura(canv, doc):
    canv.saveState()
    canv.setStrokeColor(LINHA)
    canv.setLineWidth(0.6)
    canv.line(MARGEM_X, PAGINA_A - 1.45 * cm, PAGINA_L - MARGEM_X, PAGINA_A - 1.45 * cm)
    canv.setFont(FB, 7.5)
    canv.setFillColor(INK)
    canv.drawString(MARGEM_X, PAGINA_A - 1.2 * cm, "Guardião Hídrico Inteligente")
    canv.setFont(F, 7.5)
    canv.setFillColor(MUT)
    canv.drawString(MARGEM_X + 3.65 * cm, PAGINA_A - 1.2 * cm, "· Documentação técnica")
    canv.drawRightString(PAGINA_L - MARGEM_X, PAGINA_A - 1.2 * cm, f"firmware {VERSAO_FW} · API v1")
    canv.line(MARGEM_X, 1.35 * cm, PAGINA_L - MARGEM_X, 1.35 * cm)
    canv.drawString(MARGEM_X, 0.95 * cm, "Projeto A3 · Sistemas Automatizados · Universidade São Judas Tadeu")
    canv.setFillColor(INK)
    canv.setFont(FB, 8)
    canv.drawRightString(PAGINA_L - MARGEM_X, 0.95 * cm, str(doc.page))
    canv.restoreState()


class Documento(BaseDocTemplate):
    def __init__(self, arquivo):
        super().__init__(str(arquivo), pagesize=A4, title="Guardião Hídrico Inteligente — Documentação técnica",
                         author="Equipe Guardião Hídrico", subject="Projeto A3 de Sistemas Automatizados",
                         leftMargin=MARGEM_X, rightMargin=MARGEM_X, topMargin=MARGEM_TOPO,
                         bottomMargin=MARGEM_BASE)
        quadro = Frame(MARGEM_X, MARGEM_BASE, W, PAGINA_A - MARGEM_TOPO - MARGEM_BASE, id="corpo",
                       leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(id="capa", frames=[quadro], onPage=capa),
                               PageTemplate(id="corpo", frames=[quadro], onPage=moldura)])
        self._marca = 0

    def beforeDocument(self):
        self._marca = 0          # o sumário exige as mesmas chaves em todas as passadas

    def afterFlowable(self, flowable):
        info = getattr(flowable, "_toc", None)
        if info:
            nivel, titulo = info
            self._marca += 1
            chave = f"s{self._marca}"
            self.canv.bookmarkPage(chave)
            self.canv.addOutlineEntry(re.sub(r"<[^>]+>|&nbsp;", " ", titulo).strip(), chave, level=nivel)
            self.notify("TOCEntry", (nivel, titulo, self.page, chave))


# ================================================================ conteúdo
story.append(NextPageTemplate("corpo"))
story.append(PageBreak())
story.append(Paragraph("Sumário", ST["h1"]))
story.append(Table([[""]], colWidths=[W], rowHeights=[2], style=[("LINEABOVE", (0, 0), (-1, 0), 1.6, PRI)]))
story.append(Spacer(1, 10))
toc = TableOfContents(levelStyles=[ST["toc1"], ST["toc2"]], dotsMinLevel=0)
story.append(toc)

# ---------------------------------------------------------------- 1
h1("Visão geral", intro=(
    "O Guardião Hídrico Inteligente monitora e protege uma instalação hidráulica de bancada. Um ESP32 mede a "
    "vazão de água, identifica situações de risco e age sozinho; três interfaces permitem acompanhar e "
    "comandar o sistema pela rede Wi-Fi."))
p("Vazamentos e falhas em instalações hidráulicas costumam ser percebidos tarde, quando o desperdício e o "
  "dano já aconteceram. O projeto propõe um equipamento que <b>mede continuamente</b> a água que passa, "
  "<b>reconhece quatro situações de risco</b> — água no piso, fluxo que não para, vazão acima do que o "
  "circuito suporta e reservatório vazio — e <b>reage imediatamente</b>: fecha a válvula solenoide, "
  "desliga a bomba e sinaliza com LEDs e buzzer.")
p("A supervisão é feita por três interfaces que falam com o mesmo ESP32: uma <b>página web</b> servida pelo "
  "próprio microcontrolador, um <b>painel em Python</b> (Streamlit) que também guarda o histórico de "
  "consumo, e um <b>aplicativo mobile</b> (Expo/React Native).")
h2("Objetivos")
itens([
    "Medir vazão (L/min) e volume consumido (L) em tempo real.",
    "Detectar vazamento, fluxo contínuo anormal, sobrevazão e nível baixo, e agir automaticamente.",
    "Permitir supervisão e comando remoto pelo navegador, pelo computador e pelo celular.",
    "Registrar eventos e o consumo diário.",
    "Demonstrar o conceito em uma bancada com sensores e atuadores reais.",
])
h2("Princípios de projeto")
tabela([
    ["PRINCÍPIO", "COMO APARECE NO SISTEMA"],
    ["Segurança local", "Toda decisão de proteção é tomada no ESP32 e funciona sem nenhum painel aberto e sem rede."],
    ["Nada liga sozinho", "O sistema inicia <b>desarmado</b> e qualquer parada exige <b>rearme</b> manual."],
    ["Um contrato só", f"As três interfaces usam a mesma API: {c('GET /api/telemetria')} para ler e "
                       f"{c('POST /api/<comando>')} para agir."],
    ["Leituras confiáveis", "Filtros contra ruído elétrico e leituras falsas antes de qualquer ação."],
    ["Técnico e humano", "Números com unidade e precisão; mensagens em primeira pessoa, com horário "
                         "(“Fechei a válvula às 14:32 porque…”)."],
], [0.24, 0.76])
h2("O projeto em números")
tabela([
    ["PARTE", "TECNOLOGIA", "TAMANHO"],
    ["Firmware do ESP32", "C++ (Arduino) · pacote esp32 3.3.12", f"{L_INO} linhas"],
    ["Página embarcada", "HTML, CSS e JavaScript na flash", f"{L_DASH} linhas · {HTML_BYTES / 1024:.0f} KB"],
    ["Painel de supervisão", f"Python {V['python']} · Streamlit {V['streamlit']}",
     f"{L_PY} linhas + {L_TESTES} de testes ({N_TESTES} testes)"],
    ["App mobile", f"TypeScript · Expo SDK {V['expo'].split('.')[0]} · React Native {V['rn']}", f"{L_APP} linhas"],
    ["API HTTP", "JSON sobre Wi-Fi", f"{N_ROTAS} rotas"],
], [0.25, 0.45, 0.30])

# ---------------------------------------------------------------- 2
h1("Arquitetura do sistema", intro=(
    "Três camadas: campo (sensores e atuadores), controle (ESP32) e supervisão (interfaces). "
    "O controle não depende da supervisão."))
diagrama(diag_arquitetura(), "Figura 1 — Arquitetura: o ESP32 decide e expõe uma API; as interfaces observam e comandam.")
tabela([
    ["COMPONENTE", "RESPONSABILIDADE", "TECNOLOGIA"],
    ["Sensores e atuadores", "Medir vazão, água no piso e nível; acionar válvula, bomba, LEDs e buzzer",
     "YF-S201, FC-37, boia, relés, solenoide NF"],
    ["ESP32", "Chave geral, proteções, filtros, sinalização, parâmetros na flash, Wi-Fi e servidor HTTP",
     "C++ sobre o núcleo Arduino (Espressif)"],
    ["Página embarcada", "Supervisão sem instalar nada: abre no navegador, inclusive sem internet",
     "HTML/CSS/JS dentro do firmware"],
    ["Painel Python", "Supervisão no computador e histórico de consumo diário", "Streamlit, Plotly, SQLite"],
    ["App mobile", "Supervisão no celular", "Expo, React Native, TypeScript"],
], [0.2, 0.5, 0.3])
h2("Por que a proteção fica no ESP32")
p("Se a segurança dependesse do painel, uma aba fechada ou uma queda de Wi-Fi deixaria a instalação "
  "desprotegida. No ESP32, a reação acontece em poucos segundos (3 a 4 s para água no piso, por causa do "
  "filtro de 3 s), com ou sem rede. As interfaces só observam e pedem ações — e o ESP32 valida cada pedido: "
  "por exemplo, recusa abrir a válvula com alarme ativo.")
h2("Fluxo de dados")
itens([
    "Os sensores geram pulsos (vazão) e níveis lógicos (piso e boia).",
    "O ESP32 calcula a vazão a cada 1 s e aplica as regras de proteção.",
    f"O estado completo fica disponível em {c('GET /api/telemetria')}, em JSON.",
    "Cada interface consulta esse endereço periodicamente (a cada 1 ou 2 s).",
    f"Um comando do usuário vai por {c('POST')} (por exemplo, {c('/api/valvula?acao=fechar')}).",
    "O ESP32 valida, aciona o relé e responde; a leitura seguinte confirma a nova posição.",
], numerada=True)

# ---------------------------------------------------------------- 3
h1("Hardware", intro="Componentes da bancada, ligações ao ESP32 e cuidados elétricos.")
diagrama(diag_ligacoes(), "Figura 2 — Ligações ao ESP32 (pinagem definida no topo do firmware).")
tabela([
    ["COMPONENTE", "FUNÇÃO", "LIGAÇÃO"],
    ["ESP32 DevKit (ESP32 Dev Module)", "Controlador com Wi-Fi integrado", "USB ou fonte de 5 V"],
    ["Sensor de vazão YF-S201", "Gera ~450 pulsos por litro", "Sinal → divisor 10 kΩ/20 kΩ → GPIO 34"],
    ["Sensor de água FC-37", "Detecta água no piso", "D0 → GPIO 27 (LOW = molhado)"],
    ["Chave de nível (boia)", "Detecta reservatório baixo", "Contato entre GPIO 25 e GND (pull-up interno)"],
    ["Módulo relé de 2 canais", "Aciona as cargas de potência", "IN1 → GPIO 26 · IN2 → GPIO 33"],
    ["Válvula solenoide NF", "Abre e fecha a passagem de água", "Relé 1 (energizada = aberta)"],
    ["Bomba", "Movimenta a água do reservatório", "Relé 2"],
    ["Buzzer ativo", "Alarme sonoro (tom fixo)", "GPIO 32"],
    ["LEDs verde e vermelho", "Estado visual", "GPIO 14 e GPIO 12, com resistor"],
], [0.29, 0.33, 0.38], zebra=True)
h2("Decisões de circuito")
itens([
    "<b>Divisor de tensão no sensor de vazão.</b> O YF-S201 trabalha em 5 V e as entradas do ESP32 aceitam "
    "3,3 V. Com 10 kΩ e 20 kΩ, o pulso chega com 5 V × 20/30 ≈ 3,3 V.",
    "<b>Válvula normalmente fechada (NF).</b> Sem energia — queda de luz, ESP32 desligado ou travado — a "
    "válvula fecha sozinha. A falha leva ao estado seguro.",
    "<b>Pull-up interno na boia.</b> O contato da boia liga o pino ao GND; sem contato, o resistor interno "
    "mantém o nível alto. Dispensa resistor externo.",
])
nota("<b>Ruído elétrico.</b> Ao desligar, a bobina da solenoide gera um pico de tensão que chega ao fio do "
     "sensor de vazão como pulsos falsos — antes da correção, fechar a válvula disparava a falha de "
     "sobrevazão. O firmware filtra esse ruído (seção 4.5). Na bancada, recomenda-se ainda um diodo 1N4007 em "
     "antiparalelo com a bobina, um capacitor de 100 nF entre o sinal do sensor e o GND, e o fio do sensor "
     "afastado dos fios de potência.", cor=WARN, fundo=WARN_F)

# ---------------------------------------------------------------- 4
h1("Firmware do ESP32", intro=(
    f"Um único sketch Arduino ({c('GuardiaoHidrico.ino')}) mais a página embarcada ({c('dashboard.h')}). "
    "Usa só as bibliotecas que acompanham o pacote ESP32: WiFi, WebServer, ESPmDNS e Preferences."))
h2("Organização do código")
tabela([
    ["BLOCO", "PRINCIPAIS ELEMENTOS", "PAPEL"],
    ["Configuração", "pinos, polaridades, PULSOS_POR_LITRO, valores padrão, MODO_SIMULACAO",
     "Tudo que muda entre montagens fica no topo do arquivo"],
    ["Estado", "armado, alarme, erroVazao, aguardaRearme, vazão, volume, eventos",
     "Variáveis globais lidas pelas regras e pela API"],
    ["Atuadores", "setValvula, setBomba, disparaVazamento, disparaErroVazao",
     "Acionam relés e abrem a janela de ruído"],
    ["Sensores", "isrVazao, lerMolhado, lerNivelBaixo, pegarPulsos", "Leitura (real ou simulada)"],
    ["Lógica", "amostraAgua (50 ms), cicloControle (1 s)", "Filtros e proteções"],
    ["Sinalização", "atualizaSinais, bipeErro", "Padrões de LED e buzzer por estado"],
    ["Persistência", "carregarConfig, salvarConfig", "Parâmetros na flash (NVS)"],
    ["Servidor", "handleTelemetria, armar, rearmar, desarmar, handlers de comando, executarSim", "API HTTP"],
    ["Conectividade", "iniciarWiFi, lerSerial", "Wi-Fi/mDNS e comandos pelo Monitor Serial"],
], [0.17, 0.48, 0.35])
h2("Ciclo de execução")
p("O firmware não usa sistema operacional próprio nem esperas bloqueantes. O laço principal passa por "
  "todas as tarefas centenas de vezes por segundo; cada uma confere o relógio interno ("
  f"{c('millis()')}) e só trabalha quando chega a sua vez. Assim o servidor web continua respondendo "
  "enquanto as proteções rodam.")
diagrama(diag_loop(), "Figura 3 — Laço principal cooperativo e a interrupção do sensor de vazão.")
h3("O que o cicloControle faz a cada segundo")
tabela([
    ["#", "ETAPA", "DETALHE"],
    ["1", "Vazão e volume", "Lê e zera o contador de pulsos; descarta a leitura se um relé acabou de chavear"],
    ["2", "Desarmado?", "Se sim, só atualiza as leituras e encerra o ciclo (nenhuma proteção atua)"],
    ["3", "Sobrevazão", "Vazão acima de vazaoMax em 2 ciclos seguidos → falha, desliga tudo"],
    ["4", "Água no piso", "Sensor molhado por 3 s (filtrado em amostraAgua) → vazamento"],
    ["5", "Fluxo contínuo", "Fluxo acima do limiar por mais de tempoMax segundos → vazamento"],
    ["6", "Consumo", "Volume da sessão acima de limiteConsumo → alerta (não fecha)"],
    ["7", "Nível", "Boia baixa → desliga a bomba e passa a exigir rearme"],
    ["8", "Registro", "Escreve uma linha de diagnóstico no Monitor Serial"],
], [0.05, 0.2, 0.75])
h2("Medição de vazão")
p("O YF-S201 tem uma turbina que gera um pulso a cada fração de volume. Cada pulso dispara uma "
  "<b>interrupção</b> no GPIO 34; a rotina de interrupção só incrementa um contador — trabalho mínimo, "
  "como recomendado. Pulsos com menos de 2 ms de intervalo são descartados como ruído: mesmo a 30 L/min, "
  "o máximo do sensor, o intervalo real é de cerca de 4,4 ms.")
codigo('''void IRAM_ATTR isrVazao() {
  unsigned long agora = micros();
  if (agora - ultimoPulsoUs < 2000) return;   // < 2 ms: ruído elétrico, não é água
  ultimoPulsoUs = agora;
  pulsos = pulsos + 1;
}''', "Rotina de interrupção (executada a partir da RAM interna, IRAM_ATTR).")
p("Uma vez por segundo, o ciclo de controle lê o contador com as interrupções suspensas, zera-o e converte:")
tabela([
    ["GRANDEZA", "CÁLCULO"],
    ["Litros no ciclo", "pulsos ÷ 450 (PULSOS_POR_LITRO, a calibrar na bancada)"],
    ["Vazão (L/min)", "litros ÷ duração do ciclo em segundos × 60"],
    ["Volume da sessão (L)", "soma dos litros desde o boot ou desde o último “zerar”"],
], [0.3, 0.7])
h2("Estados do sistema")
diagrama(diag_estados(), "Figura 4 — Máquina de estados. Toda volta à operação normal passa por Armar ou Rearmar.")
p("O comportamento segue uma máquina de estados com uma regra central: <b>o sistema nunca volta a operar "
  "sozinho</b> depois de uma parada. Armar e rearmar fazem as mesmas verificações — sensor de piso seco e "
  "reservatório com nível — e, se algo não estiver em ordem, o pedido é recusado com o motivo.")
h2("Proteções e filtros")
tabela([
    ["PROTEÇÃO", "CONDIÇÃO", "AÇÃO", "FILTRO CONTRA FALSO ALARME"],
    ["Água no piso", "FC-37 molhado", "Fecha válvula, desliga bomba, alarme", "60 amostras seguidas a cada 50 ms (3 s)"],
    ["Fluxo contínuo", "Fluxo > limiar por mais de tempoMax", "Fecha tudo, alarme", "Limiar mínimo de vazão (0,3 L/min)"],
    ["Sobrevazão", "Vazão > vazaoMax", "Fecha tudo, bloqueia comandos", "2 leituras seguidas; pulsos < 2 ms descartados"],
    ["Nível baixo", "Boia indica reservatório baixo", "Desliga a bomba; exige rearme", "—"],
    ["Consumo alto", "Volume > limiteConsumo", "Só alerta", "—"],
    ["Chaveamento de relé", "Válvula ou bomba mudou de estado", "Ignora a vazão por 1,5 s", "Evita pulsos do pico da bobina"],
], [0.17, 0.26, 0.27, 0.30], zebra=True)
h2("Sinalização local")
tabela([
    ["SITUAÇÃO", "LED VERDE", "LED VERMELHO", "BUZZER"],
    ["Desarmado", "Piscando (0,5 s)", "Apagado", "Mudo"],
    ["Armado, operação normal", "Aceso", "Apagado", "Mudo"],
    ["Nível baixo, consumo alto ou aguardando rearme", "Apagado", "Piscando", "Mudo"],
    ["Vazamento", "Apagado", "Aceso", "Bipe a cada 0,5 s"],
    ["Falha de sobrevazão", "Alternando com o vermelho (0,3 s)", "Alternando", "Três bipes rápidos e pausa"],
], [0.36, 0.22, 0.2, 0.22])
p("O buzzer é ativo (só liga e desliga): cada situação tem um <b>ritmo</b> próprio, e “Silenciar” o cala até o "
  "próximo alarme.")
h2("Parâmetros, Wi-Fi e simulação")
tabela([
    ["PARÂMETRO (CHAVE NA FLASH)", "PADRÃO", "FAIXA", "USO"],
    ["vazaoMax (vazMax)", "30 L/min", "0,5–100", "Limite da falha de sobrevazão"],
    ["limiteVazao (limVaz)", "0,3 L/min", "0,1–30", "Abaixo disso, considera “sem fluxo”"],
    ["tempoMax (tempo)", "30 s", "5–3600", "Fluxo contínuo máximo"],
    ["limiteConsumo (limCon)", "50 L", "1–100000", "Alerta de consumo"],
    ["autoFechar (auto)", "ligado", "—", "Fechar por fluxo contínuo"],
], [0.32, 0.15, 0.15, 0.38])
itens([
    "<b>Persistência.</b> Parâmetros na memória não volátil (NVS, biblioteca Preferences): sobrevivem a desligar a placa.",
    "<b>Wi-Fi.</b> Tenta a rede de " + c("secrets.h") + " (fora do repositório) por 15 s; se falhar, cria a rede "
    + c("GuardiaoHidrico") + " em " + c("http://192.168.4.1") + ". Sempre anuncia " + c("guardiao.local") + " (mDNS).",
    "<b>Simulação.</b> Com " + c("MODO_SIMULACAO 1") + ", sensores virtuais (torneira, vazamento, nível, "
    "sobrevazão) permitem demonstrar tudo só com a placa no USB.",
    "<b>Monitor Serial (115200).</b> Teclas " + c("a") + " (armar/desarmar), " + c("r") + " (rearmar) e, na "
    "simulação, " + c("t v s n x") + ". A cada segundo é impressa uma linha de diagnóstico.",
])

# ---------------------------------------------------------------- 5
h1("Comunicação entre o ESP32 e as interfaces", intro=(
    "HTTP com JSON sobre a rede Wi-Fi local. As interfaces consultam o estado periodicamente (polling) e "
    "enviam comandos pontuais. O contrato completo está em docs/api_esp32.md."))
h2("Escolha do protocolo")
tabela([
    ["OPÇÃO", "A FAVOR", "CONTRA", "DECISÃO"],
    ["HTTP + JSON (polling)", "Nativo em navegadores, Python e apps; sem servidor intermediário; fácil de "
     "testar (até pelo navegador); funciona no modo AP sem internet",
     "Atualização a cada 1–2 s, não instantânea; uma requisição por intervalo e por cliente", "<b>Escolhido</b>"],
    ["MQTT", "Publicação/assinatura eficiente, ideal para muitos dispositivos",
     "Exige um broker (servidor) sempre ligado; navegador precisa de ponte WebSocket", "Próximo passo para escala"],
    ["WebSocket", "Atualização instantânea do servidor para o cliente",
     "Mais código no ESP32 e nos clientes; conexões abertas consomem memória", "Desnecessário para 1–2 s"],
    ["Serial (USB)", "Simples e confiável", "Exige cabo e um computador; um cliente por vez", "Usado só para diagnóstico"],
], [0.16, 0.34, 0.32, 0.18])
h2("Rotas da API")
tabela([
    ["MÉTODO", "ROTA", "PARÂMETROS", "EFEITO"],
    ["GET", "/", "—", "Página de supervisão embarcada"],
    ["GET", "/api/telemetria", "—", "Leitura completa em JSON"],
    ["POST", "/api/armar", "acao=armar | desarmar", "Chave geral"],
    ["POST", "/api/valvula", "acao=abrir | fechar", "Válvula solenoide"],
    ["POST", "/api/bomba", "acao=ligar | desligar", "Bomba"],
    ["POST", "/api/reset", "—", "Rearme depois de qualquer parada"],
    ["POST", "/api/silenciar", "—", "Cala o buzzer até o próximo alarme"],
    ["POST", "/api/zerar", "—", "Zera o volume da sessão"],
    ["POST", "/api/config", "vazaoMax, limiteVazao, tempoMax, limiteConsumo, autoFechar", "Parâmetros (gravados na flash)"],
    ["POST", "/api/sim", "acao=torneira | vazamento | secar | nivel | sobrevazao", "Só no modo simulação"],
], [0.1, 0.2, 0.42, 0.28], zebra=True)
p("Toda rota de comando responde " + c('{"ok": true|false, "msg": "..."}') + ". Com " + c("ok: false") +
  ", o comando foi recusado e " + c("msg") + " explica o motivo — por exemplo, " +
  c("Arme o sistema primeiro") + " ou " + c("Rearme o sistema primeiro") + ". Comandos enviados por "
  + c("GET") + " recebem 404: abrir um link por engano não aciona nada.")
h2("A leitura: GET /api/telemetria")
codigo('''{
  "schema_version": "1.0",  "firmware_version": "1.0.0",  "device_id": "bancada-principal",
  "session_id": "3f9a1c0b7d2e4a51",  "sequence": 1287,  "uptime_ms": 1287043,
  "flow_l_min": 4.120,  "session_volume_l": 12.348,  "continuous_flow_s": 12,
  "armed": true,  "valve_reported_state": "aberta",  "pump_on": true,
  "alarm": false,  "alarm_cause": "",  "flow_error": false,  "needs_rearm": false,
  "water_detected": false,  "low_level": false,  "consumption_alert": false,  "buzzer": false,
  "quality": "good",  "simulated": false,
  "cfg": { "limiteVazao": 0.3, "tempoMax": 30, "limiteConsumo": 50, "autoFechar": true, "vazaoMax": 30.0 },
  "sim": { "torneira": false, "vazamento": false },
  "events": [ { "id": 7, "t": 1203, "msg": "Valvula fechada pelo painel" } ]
}''', "Exemplo de resposta (campos agrupados por assunto para leitura).")
tabela([
    ["GRUPO", "CAMPOS", "PARA QUE SERVEM"],
    ["Identidade", "schema_version, firmware_version, device_id, session_id, sequence, uptime_ms",
     "Versões; session_id muda a cada boot e sequence cresce a cada ciclo — juntos identificam cada leitura"],
    ["Medição", "flow_l_min, session_volume_l, continuous_flow_s", "Vazão, volume e há quanto tempo o fluxo não para"],
    ["Estado", "armed, valve_reported_state, pump_on, alarm, alarm_cause, flow_error, needs_rearm",
     "Chave geral, atuadores e paradas"],
    ["Sensores e sinais", "water_detected, low_level, consumption_alert, buzzer", "Leituras já filtradas e alertas"],
    ["Configuração", "cfg, sim, simulated, quality", "Parâmetros em uso e estado da simulação"],
    ["Eventos", "events (últimos 10: id, t em segundos desde o boot, msg)", "Registro para os painéis"],
], [0.16, 0.42, 0.42])
h2("Sequência de um comando")
diagrama(diag_sequencia(), "Figura 5 — Fechar a válvula: o comando é aceito na resposta e confirmado pela leitura seguinte.")
h2("Regras de robustez")
itens([
    "<b>Leituras únicas.</b> Os clientes descartam leituras repetidas ou fora de ordem comparando "
    + c("session_id") + " e " + c("sequence") + "; uma sessão nova indica que o ESP32 reiniciou.",
    "<b>Eventos sem duplicar.</b> O ESP32 guarda só os 10 últimos; os clientes acumulam pelo " + c("id") + ".",
    "<b>Leitura antiga.</b> Sem resposta por 10 s, os valores são tratados como desatualizados e a válvula "
    "como desconhecida; o estado vira <i>SEM COMUNICAÇÃO</i>.",
    "<b>Confirmação pela leitura.</b> " + c("ok: true") + " só significa “aceito”. A posição real da válvula "
    "é confirmada pela leitura seguinte; no painel Python, sem confirmação em 8 s, o comando expira.",
    "<b>Horário.</b> O ESP32 não tem relógio de tempo real; quem recebe a leitura marca o horário. "
    "Os eventos trazem o tempo desde o boot, convertido em hora local pelos clientes.",
])
tabela([
    ["TEMPO", "VALOR"],
    ["Ciclo de controle no ESP32", "1 s"],
    ["Consulta da página embarcada", "1 s"],
    ["Consulta do painel Python e do app", "2 s (tempo limite de 3 s)"],
    ["Leitura considerada antiga", "10 s"],
    ["Confirmação de comando (painel Python)", "até 8 s"],
], [0.6, 0.4])

# ---------------------------------------------------------------- 6
h1("Página embarcada", intro=(
    f"Uma página completa ({HTML_BYTES / 1024:.0f} KB de HTML, CSS e JavaScript) gravada dentro do firmware e "
    "servida pelo próprio ESP32 em GET /. Não usa bibliotecas externas: funciona sem internet, inclusive "
    "na rede própria do ESP32."))
itens([
    "<b>Armazenamento.</b> O HTML fica numa constante " + c("PROGMEM") + " definida com string literal bruta ("
    + c('R"rawliteral(...)rawliteral"') + "), lida direto da flash a cada acesso.",
    "<b>Atualização.</b> A cada 1 s, o JavaScript chama " + c("GET /api/telemetria") + " e converte a resposta "
    "(função " + c("daTelemetria") + ") para o formato interno da tela.",
    "<b>Comandos.</b> Cada botão envia um " + c("POST") + "; a resposta aparece como aviso e a tela é "
    "atualizada logo em seguida.",
    "<b>Gráfico.</b> Desenhado num " + c("canvas") + " próprio, com os últimos 120 s, eixos, limiar de fluxo "
    "e linha de vazão máxima quando a vazão se aproxima dela.",
    "<b>Uso fora do ESP32.</b> Aberta a partir de um arquivo, a página pede o IP do ESP32 ou oferece um "
    "<b>modo demonstração</b> com um simulador em JavaScript que segue as mesmas regras do firmware.",
    "<b>Tema escuro.</b> Segue a preferência do aparelho e pode ser trocado no cabeçalho; a escolha fica "
    "salva no navegador.",
])
figura("esp_normal.png", W, "Figura 6 — Página embarcada no computador, sistema armado e em operação normal.",
       corte=(0, 0, 1280, 1000))
figuras_lado(["esp_falha_celular.png", "esp_escuro_celular.png"],
             "Figura 7 — A mesma página no celular: falha de sobrevazão (comandos bloqueados) e tema escuro.",
             corte_altura=1000, rotulos=["Falha de sobrevazão", "Tema escuro"], largura_total=W * 0.66)

# ---------------------------------------------------------------- 7
h1("Painel de supervisão em Python", intro=(
    f"Aplicação Streamlit (Python {V['python']}) para acompanhar e comandar o sistema no computador e "
    "guardar o histórico. Funciona em modo demonstração (simulado) ou conectado ao ESP32."))
h2("Arquitetura em camadas")
diagrama(diag_python(), "Figura 8 — A interface só conhece os contratos; cada fonte de dados os implementa.")
p("A interface depende apenas de dois contratos (" + c("core/contracts.py") + "). " + c("TelemetrySource") +
  " é o mínimo que toda fonte oferece: leituras, eventos e o comando da válvula. " + c("BenchControl") +
  " acrescenta os recursos da bancada real — chave geral, rearme, bomba e parâmetros. A simulação implementa "
  "só o primeiro; o ESP32 real, os dois. Trocar de fonte não exige mudar a interface.")
tabela([
    ["MÓDULO", "RESPONSABILIDADE"],
    ["main.py", "Monta a página, escolhe a fonte (variável GUARDIAO_FONTE) e aplica o tema"],
    ["adapters/esp_http_source.py", "Cliente HTTP do ESP32: thread de leitura, validações, alertas, comandos"],
    ["adapters/mock_source.py · core/demo_controller.py", "Bancada simulada com cenários e relógio controlado"],
    ["core/storage.py", "SQLite: leituras, eventos e cálculo do consumo diário"],
    ["core/models.py · core/contracts.py", "Modelos imutáveis e interfaces"],
    ["core/presentation.py", "Leitura desatualizada e estado confirmado da válvula"],
    ["ui/screens.py · ui/charts.py", "Estado, instrumentos, comandos, eventos, parâmetros e gráficos"],
    ["ui/styles.css · ui/dark.css", "Visual claro e escuro"],
], [0.4, 0.6])
h2("Como os dados chegam à tela")
itens([
    f"Uma thread de fundo chama {c('GET /api/telemetria')} a cada 2 s, mesmo sem nenhuma página aberta. "
    "Ela é única e compartilhada por todas as abas do navegador (" + c("st.cache_resource") + ").",
    "Cada leitura é validada antes de ser aceita (trecho abaixo).",
    "A leitura vai para a memória (gráfico) e para o SQLite (histórico). Condições ativas viram alertas; "
    "os eventos do ESP32 entram no registro sem duplicar.",
    "A parte ao vivo da página é redesenhada a cada 2 s (" + c("st.fragment") + "), sem recarregar o resto.",
], numerada=True)
codigo('''if d.get("device_id") != DEVICE_ID or flow < 0 or volume < 0:
    return                                   # leitura inválida: descartada
if session != self._last_session:            # ESP32 reiniciou: nova sessão
    self._last_session, self._last_sequence, self._last_esp_event = session, -1, 0
if seq <= self._last_sequence:               # repetida ou fora de ordem
    return''', "Validação de cada leitura em EspHttpSource._ingest.")
h2("Histórico em SQLite")
tabela([
    ["TABELA", "COLUNAS", "OBSERVAÇÃO"],
    ["readings", "device_id, session_id, sequence, measured_at_utc, flow_l_min, session_volume_l, "
                 "water_detected, valve, simulated", "Chave primária (device_id, session_id, sequence) impede duplicatas"],
    ["events", "event_id, timestamp_utc, severity, category, message, state", "Atualizado quando um alerta é resolvido"],
], [0.14, 0.52, 0.34])
p("<b>Consumo diário.</b> O volume do ESP32 é acumulado por sessão e zera quando a placa reinicia ou "
  "quando alguém usa “zerar”. Por isso o consumo diário não pode ser lido direto: o painel soma, por dia no "
  "fuso de São Paulo, os <b>aumentos</b> do volume de cada sessão. Se o volume diminui, o novo valor conta a "
  "partir de zero. A primeira leitura de cada sessão só serve de referência.")
tabela([
    ["LEITURA", "SESSÃO", "VOLUME INFORMADO", "CONTA NO DIA"],
    ["1", "A", "0,0 L", "0 (referência)"],
    ["2", "A", "1,5 L", "+1,5 L"],
    ["3", "A", "2,5 L", "+1,0 L"],
    ["4", "B (reinício)", "0,5 L", "0 (referência da nova sessão)"],
    ["5", "B", "2,5 L", "+2,0 L"],
    ["", "", "Total do dia", "<b>4,5 L</b>"],
], [0.15, 0.25, 0.3, 0.3])
h2("Modo demonstração")
p("Sem a variável " + c("GUARDIAO_FONTE=esp") + ", o painel usa uma bancada simulada: vazão com ruído "
  "reproduzível, cenários (operação normal, consumo elevado, vazamento, comunicação indisponível), comandos "
  "com atraso e tempo limite, e um relógio que pode ser pausado. Serve para apresentar e testar a interface "
  "sem hardware.")
h2("Interface")
figura("painel_normal.png", W * 0.92, "Figura 9 — Painel Python conectado ao ESP32, em operação normal.",
       corte=(110, 60, 1170, 1080))
figura("painel_falha.png", W * 0.92, "Figura 10 — Falha de sobrevazão: faixa vermelha com horário e motivo; só "
       "rearmar e silenciar ficam liberados.", corte=(110, 110, 1170, 785))
figura("painel_desarmado.png", W * 0.92, "Figura 11 — Sistema desarmado: a chave geral fica em destaque com o botão "
       "principal Armar sistema.", corte=(110, 110, 1170, 396))
figura("painel_escuro.png", W * 0.92, "Figura 12 — Tema escuro, ativado no canto superior direito (?tema=escuro na URL).",
       corte=(110, 60, 1170, 640))

# ---------------------------------------------------------------- 8
h1("App mobile", intro=(
    f"Aplicativo em React Native {V['rn']} com Expo SDK {V['expo'].split('.')[0]}, TypeScript e Expo Router. "
    "Conecta direto ao ESP32, sem servidor intermediário, usando a mesma API."))
h2("Estrutura")
tabela([
    ["ARQUIVO", "CONTEÚDO"],
    ["src/app/index.tsx (Painel)", "Estado, chave geral, instrumentos, comandos e gráfico de vazão"],
    ["src/app/alerts.tsx (Eventos)", "Registro com hora e tipo de cada evento"],
    ["src/app/history.tsx (Consumo)", "Volume da sessão, média, pico e amostras dos últimos 10 minutos"],
    ["src/app/device.tsx (Parâmetros)", "Limites de proteção, manutenção, simulação e dados do dispositivo"],
    ["src/hooks/use-telemetry.ts", "Store único: consulta, validação de sessão, eventos e comandos"],
    ["src/components/gh.tsx", "Componentes visuais e regras de apresentação (estados, frases, cores)"],
    ["src/hooks/use-tema.ts", "Tema claro/escuro: segue o celular, com troca manual"],
], [0.38, 0.62])
figuras_lado(["app_painel.png", "app_eventos.png", "app_parametros.png"],
             "Figura 13 — App: Painel, Eventos e Parâmetros (capturas da versão web, na largura de um celular).",
             rotulos=["Painel", "Eventos", "Parâmetros"], corte_altura=820)
h2("Um store para todas as abas")
p("Em vez de cada tela consultar o ESP32, um único módulo faz a consulta a cada 2 s e guarda o estado. "
  "As telas se inscrevem nele com o hook " + c("useSyncExternalStore") + " do React: trocar de aba não "
  "reinicia nada, e a consulta para quando nenhuma tela está aberta.")
codigo('''function subscribe(listener: () => void) {
  listeners.add(listener);
  if (!timer) { refresh(); timer = setInterval(refresh, POLL_MS); }   // começa com a 1ª tela
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0 && timer) { clearInterval(timer); timer = null; }   // para com a última
  };
}
export function useTelemetry(): Device {
  return useSyncExternalStore(subscribe, () => state, () => state);
}''', "Trecho de src/hooks/use-telemetry.ts.")
h2("Execução e geração do APK")
itens([
    "Desenvolvimento: " + c("npx expo start") + " com " + c("EXPO_PUBLIC_ESP_URL") + " apontando para o IP do "
    "ESP32; abre no Expo Go pelo QR code. O Android não resolve " + c("guardiao.local") + ", por isso o IP.",
    "APK: EAS Build (perfil " + c("preview") + " em " + c("eas.json") + ").",
    "O Android 9+ bloqueia HTTP sem criptografia em builds de release. O plugin " + c("expo-build-properties")
    + " com " + c("usesCleartextTraffic") + " libera esse acesso — sem ele, o APK não conseguiria falar com o "
    "ESP32 (achado da auditoria, corrigido).",
])

# ---------------------------------------------------------------- 9
h1("Linguagem visual comum", intro=(
    "As três interfaces seguem o mesmo desenho de painel de instrumentação e as mesmas regras de estado, "
    "para que quem aprende uma saiba usar as outras."))
tabela([
    ["CÓDIGO DO ESTADO", "COR", "QUANDO", "EXEMPLO DE FRASE"],
    ["DESARMADO", "Cinza", "Chave geral desligada", "Estou desarmado: válvula fechada e bomba desligada."],
    ["OPERAÇÃO NORMAL", "Verde", "Armado, sem alertas", "Há fluxo de 4,10 L/min. Todos os sensores dentro do esperado."],
    ["VÁLVULA FECHADA", "Azul", "Armado, válvula fechada pelo usuário", "A válvula está fechada e não há fluxo."],
    ["ATENÇÃO · CONSUMO", "Âmbar", "Volume acima do limite", "A sessão já soma 52,3 L, acima do limite."],
    ["ATENÇÃO · NÍVEL BAIXO", "Âmbar", "Boia baixa", "Mantenho a bomba desligada até o reservatório normalizar."],
    ["AGUARDANDO REARME", "Âmbar", "Reservatório normalizou", "A bomba continua desligada até você rearmar."],
    ["ALERTA · VAZAMENTO", "Vermelho", "Piso molhado ou fluxo contínuo", "Às 14:32: detectei água no sensor de piso…"],
    ["FALHA · SOBREVAZÃO", "Vermelho", "Vazão acima do máximo", "Desliguei válvula e bomba e bloqueei os comandos."],
    ["SEM COMUNICAÇÃO", "Cinza", "Sem leitura há 10 s", "Não recebo leituras desde 14:30."],
], [0.22, 0.1, 0.27, 0.41], zebra=True)
itens([
    "<b>Números técnicos:</b> fonte monoespaçada com unidade (L/min, L, s) e barras que mostram a proximidade "
    "de cada limite (verde, âmbar a partir de 70%, vermelho a partir de 90%).",
    "<b>Mensagens humanas:</b> o sistema fala em primeira pessoa e diz o horário e o motivo do que fez. As "
    "mensagens curtas do firmware (sem acento, para economizar memória) são traduzidas pelos clientes.",
    "<b>Sem emojis:</b> estados indicados por pontos e faixas coloridas, legíveis também no tema escuro.",
    "<b>Comandos com motivo:</b> botões indisponíveis ficam desativados e uma linha explica por quê.",
])

# ---------------------------------------------------------------- 10
h1("Ferramentas e tecnologias", intro="Tudo o que foi usado para construir, testar e documentar o projeto.")
tabela([
    ["CAMADA", "FERRAMENTA", "VERSÃO", "USO NO PROJETO"],
    ["Firmware", "Arduino IDE", "2.3.11", "Edição, compilação, gravação e Monitor Serial"],
    ["Firmware", "arduino-cli", "1.6.0", "Compilação por linha de comando na validação"],
    ["Firmware", "Pacote esp32 (Espressif)", "3.3.12", "Núcleo Arduino do ESP32 e bibliotecas WiFi, WebServer, ESPmDNS, Preferences"],
    ["Firmware", "C++ (dialeto Arduino)", "—", "Linguagem do firmware"],
    ["Página embarcada", "HTML, CSS, JavaScript", "—", "Interface servida pelo ESP32, sem bibliotecas externas"],
    ["Painel", "Python", V["python"], "Linguagem do painel"],
    ["Painel", "Streamlit", V["streamlit"], "Interface web e atualização ao vivo"],
    ["Painel", "Plotly", V["plotly"], "Gráficos de vazão e consumo"],
    ["Painel", "SQLite (módulo sqlite3)", V["sqlite"], "Histórico de leituras e eventos"],
    ["Painel", "tzdata", "2025.2", "Fuso horário America/Sao_Paulo"],
    ["Painel", "unittest + Streamlit AppTest", "—", f"{N_TESTES} testes automatizados"],
    ["App", "Node.js / npm", "26.13 / 11.20", "Ambiente de desenvolvimento JavaScript"],
    ["App", "Expo SDK", V["expo"], "Plataforma do app (Android, iOS e web)"],
    ["App", "React Native / React", f"{V['rn']} / {V['react']}", "Interface nativa"],
    ["App", "TypeScript", V["ts"], "Tipagem estática"],
    ["App", "Expo Router", V["router"], "Navegação por abas"],
    ["App", "expo-build-properties", V["bp"], "Libera HTTP no APK Android"],
    ["App", "EAS Build", "—", "Geração do APK na nuvem"],
    ["Desenvolvimento", "Git e GitHub", "2.56", "Versionamento (repositório Ceistutis/Guardi-o-H-drico)"],
    ["Desenvolvimento", "Visual Studio Code", "1.147", "Editor"],
    ["Desenvolvimento", "Claude Code (Anthropic)", "—", "Assistente de IA usado na integração, revisão, auditoria e nesta documentação"],
    ["Validação", "Microsoft Edge + Playwright", "—", "Testes visuais automatizados e capturas de tela"],
    ["Documentação", "ReportLab", V["reportlab"], "Geração deste PDF"],
    ["Gestão", "Notion e ClickUp", "—", "Wiki do projeto e backlog de tarefas"],
], [0.16, 0.27, 0.14, 0.43], zebra=True)

# ---------------------------------------------------------------- 11
h1("Testes e validação", intro=(
    "O que foi verificado nesta versão, como, e o que ainda depende da bancada física. Testes simulados não "
    "substituem ensaios com sensores e atuadores reais."))
tabela([
    ["ITEM", "COMO", "RESULTADO"],
    ["Compilação do firmware", "arduino-cli, pacote esp32 3.3.12, avisos ativados", "Sem erros e sem avisos, nos modos real e simulação"],
    ["Memória do ESP32", "Relatório do compilador", "Flash: 77% (1,02 MB de 1,31 MB) · RAM: 15% (50 KB de 320 KB)"],
    ["Painel Python", "python -m unittest", f"{N_TESTES} testes aprovados"],
    ["App mobile", "npx tsc --noEmit", "Sem erros de tipo"],
    ["Ponta a ponta", "ESP32 simulado em Python servindo a página real e a API; painel e app conectados; Edge automatizado",
     "10 de 10 verificações aprovadas"],
], [0.2, 0.45, 0.35])
h2("Testes automatizados do painel")
tabela([
    ["ARQUIVO", "O QUE COBRE"],
    ["test_esp_source.py", "Adaptador do ESP32 com um ESP falso: duplicatas, queda e volta da comunicação, alarme "
                           "bloqueando abertura, confirmação de comando pela leitura, falha de vazão e consumo "
                           "diário após reinício"],
    ["test_screens.py", "Prioridade entre estados (desarmado, falha, vazamento, nível, rearme, consumo), "
                        "comunicação perdida, frases e capacidades de cada fonte"],
    ["test_simulation.py", "Simulação: integração de volume, cenários, comandos, tempo limite, pausa e exportação CSV"],
    ["test_app.py", "Fluxo completo da página no modo demonstração (Streamlit AppTest)"],
], [0.24, 0.76])
h2("Verificações de ponta a ponta")
itens([
    "A página embarcada lê /api/telemetria e mostra OPERAÇÃO NORMAL, com a versão do firmware.",
    "O botão Fechar válvula envia POST e a leitura seguinte confirma VÁLVULA FECHADA.",
    "Em falha de sobrevazão, as três telas mostram FALHA · SOBREVAZÃO e bloqueiam os comandos.",
    "O painel Python mostra os estados normal, falha e desarmado.",
    "O app mostra a operação normal; nenhum erro de JavaScript na página nem no app.",
    "Comandos por GET recebem 404; armar, nível baixo e rearme funcionam com um clique.",
], numerada=True)
h2("Pendências na bancada física")
itens([
    "Calibrar PULSOS_POR_LITRO com um volume conhecido (ex.: 1 L em recipiente graduado).",
    "Confirmar a polaridade dos relés, do sensor de piso e da boia.",
    "Confirmar que abrir e fechar a válvula não gera falha de sobrevazão e que o rearme funciona com um clique.",
    "Testar cada proteção com água: piso molhado, fluxo contínuo, sobrevazão e nível baixo.",
    "Testar o APK de release no Android e a queda e volta do Wi-Fi com o sistema armado.",
])

# ---------------------------------------------------------------- 12
h1("Auditoria", intro=(
    "Revisão do repositório inteiro: código, configuração, dependências, segurança e documentação. "
    "Cada achado foi corrigido ou registrado como pendência."))
achados = [
    ["1", "Firmware", "Fechar a válvula disparava a falha de sobrevazão: o pico da bobina gerava pulsos falsos no sensor", "Alta",
     "Corrigido: filtro de 2 ms, janela de 1,5 s após chavear relé e 2 leituras seguidas"],
    ["2", "Firmware", "O rearme exigia dois cliques (a reabertura gerava ruído e nova falha)", "Alta", "Corrigido"],
    ["3", "Firmware", "Senha do Wi-Fi escrita no código-fonte", "Alta",
     "Corrigido: secrets.h fora do git; senha da rede própria configurável"],
    ["4", "App", "APK de release bloquearia HTTP (Android 9+): o app não falaria com o ESP32", "Alta",
     "Corrigido: expo-build-properties com usesCleartextTraffic"],
    ["5", "Firmware", "Comandos aceitos por GET (um link aberto acionava a válvula)", "Média", "Corrigido: ações só por POST"],
    ["6", "Firmware", "Ação desconhecida em /api/valvula fechava a válvula; em /api/armar, armava", "Média",
     "Corrigido: recusa com “Acao invalida”"],
    ["7", "Firmware", "Reservatório normalizado religava a bomba sem rearme", "Média", "Corrigido: estado AGUARDANDO REARME"],
    ["8", "Documentação", "Documentos e capturas descreviam o MVP simulado antigo", "Média",
     "Corrigido: READMEs, contrato da API, roteiro, validação e capturas novas"],
    ["9", "Firmware", "Dois endpoints de leitura com os mesmos dados (/api/status e /api/telemetria)", "Baixa",
     "Corrigido: só /api/telemetria, usado também pela página"],
    ["10", "Firmware", "Janela de ruído dependia de ler de volta o pino de saída", "Baixa", "Corrigido: usa o estado interno"],
    ["11", "Firmware", "Simulação pelo Serial com regras diferentes da API", "Baixa", "Corrigido: função única executarSim"],
    ["12", "Firmware", "Comentários incorretos (boia, relé), variável sem uso e aviso de compilação", "Baixa",
     "Corrigido: compila sem avisos"],
    ["13", "Painel", "Função sem uso, configuração desorganizada e detecção de recursos por hasattr", "Baixa",
     "Corrigido: contrato explícito BenchControl"],
    ["14", "Painel", "POST sem Content-Length e testes não encontrados por python -m unittest", "Baixa",
     "Corrigido: 22 testes descobertos e aprovados"],
    ["15", "App", "Restos do template do Expo e 3 erros de tipo", "Baixa", "Corrigido: tsc sem erros"],
    ["16", "Segurança", "API sem autenticação nem criptografia na rede local", "Média", "Pendente (recomendação na seção 13)"],
    ["17", "Segurança", "Senha padrão da rede própria (agua1234)", "Baixa", "Mitigado: configurável em secrets.h"],
    ["18", "Dependências", "11 alertas do npm audit (8 moderados, 3 altos), todos indiretos nas ferramentas de build do Expo", "Baixa",
     "Pendente: não entram no app; atualizar com npx expo install --fix"],
    ["19", "Hardware", "Calibração do sensor e polaridades não validadas fisicamente", "Alta", "Pendente na bancada"],
    ["20", "Projeto", "Cópias do firmware fora do repositório (pasta original e cópia de gravação)", "Baixa",
     "Recomendação: gravar só a partir de firmware/ e apagar a cópia com senha"],
    ["21", "App", "Ícone e tela de abertura ainda são os padrões do Expo", "Baixa", "Pendente"],
]
corrigidos = sum(1 for a in achados if a[4].startswith(("Corrigido", "Mitigado")))
p(f"<b>Resumo:</b> {len(achados)} achados — {corrigidos} corrigidos ou mitigados e "
  f"{len(achados) - corrigidos} pendentes ou recomendações. Os pendentes dependem da bancada física ou são "
  "melhorias para uso fora do ambiente acadêmico.")
t = tabela([["#", "ÁREA", "ACHADO", "NÍVEL", "SITUAÇÃO"]] + achados, [0.04, 0.15, 0.40, 0.08, 0.33])
cores_sev = {"Alta": BAD, "Média": WARN, "Baixa": MUT}
for i, linha in enumerate(achados, 1):
    t.setStyle(TableStyle([("TEXTCOLOR", (3, i), (3, i), cores_sev[linha[3]])]))
    t._cellvalues[i][3] = Paragraph(f'<font color="{cores_sev[linha[3]].hexval().replace("0x", "#")}"><b>{linha[3]}</b></font>', ST["cel"])
h2("Segurança")
itens([
    "Credenciais fora do repositório (" + c("secrets.h") + " no " + c(".gitignore") + "), com modelo "
    + c("secrets.example.h") + ".",
    "Ações só por POST e com validação de parâmetros; recusas explicam o motivo.",
    "Proteções independentes da rede: um comando malicioso não consegue reabrir a válvula com alarme ativo.",
    "Limite atual: HTTP sem autenticação na rede local. Adequado para bancada; para uso real, ver seção 13.",
])

# ---------------------------------------------------------------- 13
h1("Limitações e próximos passos")
tabela([
    ["TEMA", "SITUAÇÃO ATUAL", "PRÓXIMO PASSO"],
    ["Calibração", "450 pulsos/L (valor nominal do sensor)", "Calibrar com volume conhecido e registrar o fator"],
    ["Segurança da API", "HTTP aberto na rede local", "Token por requisição e HTTPS, ou rede isolada para o equipamento"],
    ["Relógio", "Tempo relativo ao boot", "Sincronizar por NTP quando houver internet"],
    ["Escala", "Um dispositivo, consulta por polling", "MQTT com broker para vários pontos de medição"],
    ["Histórico", "Consumo diário recalculado a partir de todas as leituras", "Agregar por dia para meses de dados; histórico também no app"],
    ["Atualização do firmware", "Gravação pelo cabo USB", "Atualização pela rede (OTA)"],
    ["Testes do firmware", "Validação por compilação e simulação", "Testes unitários da lógica (PlatformIO) e ensaios registrados"],
    ["Identidade visual do app", "Ícone e abertura padrão do Expo", "Ícone e tela de abertura próprios"],
], [0.2, 0.37, 0.43], zebra=True)

# ---------------------------------------------------------------- apêndices
h1("Estrutura de pastas", rotulo="A")
codigo('''Guardi-o-H-drico/
  firmware/
    GuardiaoHidrico/
      GuardiaoHidrico.ino      firmware: sensores, proteções, chave geral, Wi-Fi e API
      dashboard.h              página de supervisão embarcada (HTML/CSS/JS)
      secrets.example.h        modelo de credenciais (copiar para secrets.h)
    README.md
  app/                         painel Python (Streamlit)
    main.py
    core/                      config, models, contracts, presentation, storage, demo_controller
    adapters/                  esp_http_source (ESP32 real), mock_source (simulação)
    ui/                        screens, charts, styles.css, dark.css
    tests/                     22 testes (unittest + Streamlit AppTest)
    requirements.txt
  mobile/                      app Expo / React Native
    src/app/                   telas: index (Painel), alerts, history, device
    src/hooks/                 use-telemetry (store e API), use-tema
    src/components/            gh (componentes visuais), abas
    app.json, eas.json, package.json
  docs/
    Guardiao_Hidrico_Documentacao_Tecnica.pdf
    api_esp32.md               contrato da API
    roteiro_apresentacao.md    roteiro da demonstração
    validacao.md               evidências de teste
    img/                       capturas de tela
    pdf/                       gerador deste documento
  README.md, CONTRIBUTING.md, LICENSE''')

h1("Como executar", rotulo="B")
h2("ESP32")
itens([
    "Instale a Arduino IDE 2 e o pacote <b>esp32</b> da Espressif; escolha a placa <b>ESP32 Dev Module</b>.",
    "Copie " + c("secrets.example.h") + " para " + c("secrets.h") + " e preencha a rede Wi-Fi.",
    "Escolha " + c("MODO_SIMULACAO 0") + " (sensores reais) ou " + c("1") + " (só a placa) e grave.",
    "Abra o Monitor Serial em 115200 e anote o IP. Acesse " + c("http://IP_DO_ESP") + " no navegador.",
], numerada=True)
h2("Painel Python")
codigo('''python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r app/requirements.txt
$env:GUARDIAO_FONTE = "esp"
$env:GUARDIAO_ESP_URL = "http://IP_DO_ESP"
.\\.venv\\Scripts\\python.exe -m streamlit run app/main.py      # abre em http://localhost:8501''')
h2("App mobile")
codigo('''cd mobile
npm install
$env:EXPO_PUBLIC_ESP_URL = "http://IP_DO_ESP"
npx expo start                                                # ler o QR code com o Expo Go''')
h2("Verificação")
codigo('''.\\.venv\\Scripts\\python.exe -m unittest                       # painel: 22 testes
cd mobile; npx tsc --noEmit                                   # app: checagem de tipos
arduino-cli compile --fqbn esp32:esp32:esp32 firmware/GuardiaoHidrico''')

h1("Glossário", rotulo="C")
tabela([
    ["TERMO", "SIGNIFICADO"],
    ["ESP32", "Microcontrolador da Espressif com Wi-Fi e Bluetooth integrados"],
    ["GPIO", "Pino de entrada e saída de uso geral do microcontrolador"],
    ["Interrupção (ISR)", "Rotina chamada pelo hardware no instante de um evento, como um pulso do sensor"],
    ["Polling", "Consultar periodicamente o estado, em vez de ser avisado a cada mudança"],
    ["API", "Conjunto de endereços e formatos que um programa oferece para outros usarem"],
    ["HTTP / JSON", "Protocolo da web / formato de texto para dados estruturados"],
    ["GET / POST", "Métodos HTTP: GET lê sem alterar nada; POST pede uma ação"],
    ["CORS", "Regra do navegador que controla quais páginas podem chamar uma API"],
    ["mDNS", "Resolução de nomes na rede local sem servidor DNS (guardiao.local)"],
    ["Modo AP / estação", "ESP32 criando a própria rede / entrando numa rede existente"],
    ["NVS", "Memória não volátil do ESP32 onde ficam os parâmetros"],
    ["Válvula NF", "Normalmente fechada: só abre quando energizada"],
    ["Relé", "Chave eletromecânica que permite ao ESP32 acionar cargas de potência"],
    ["Sobrevazão", "Vazão acima do máximo suportado pelo circuito"],
    ["Rearme", "Ação manual que devolve o sistema à operação depois de uma parada"],
    ["Debounce / filtro", "Exigir que uma leitura se repita antes de agir, para ignorar ruído"],
    ["SQLite", "Banco de dados em arquivo único, embutido no Python"],
    ["Streamlit", "Biblioteca Python para criar aplicações web de dados"],
    ["Expo / EAS", "Plataforma para apps React Native / serviço de build na nuvem"],
], [0.25, 0.75], zebra=True)

# ================================================================ geração
doc = Documento(SAIDA)
doc.multiBuild(story)
print(f"PDF gerado: {SAIDA} ({SAIDA.stat().st_size / 1024:.0f} KB)")
