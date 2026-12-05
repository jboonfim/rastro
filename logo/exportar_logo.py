"""Gera o pacote da marca Rastro: SVG, PNG, PDF e ícones.
Rodar: python exportar_logo.py (dentro de logo/)."""
from pathlib import Path
import io
import pymupdf
from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

AQUI = Path(__file__).parent
NOME = "Rastro"
GRAFITE, VERMELHO, CLARO, BRANCO, FUNDO_CLARO = "#0F1B2A", "#D92D3A", "#F7F9FB", "#FFFFFF", "#F7F9FB"

# cores: (rastro, ponto, texto)
CORES = {
    "claro": (GRAFITE, VERMELHO, GRAFITE),
    "escuro": (CLARO, VERMELHO, CLARO),
    "monocromatica-preta": (GRAFITE, GRAFITE, GRAFITE),
    "monocromatica-branca": (BRANCO, BRANCO, BRANCO),
}
FUNDO = {"claro": FUNDO_CLARO, "escuro": GRAFITE, "monocromatica-preta": FUNDO_CLARO, "monocromatica-branca": GRAFITE}

# ---------- símbolo (caixa 0..100) ----------
# rastro: três marcas crescentes que terminam no ponto do sinal
def simbolo(c_rastro, c_ponto):
    # pontos em diagonal, crescendo: casos isolados viram um sinal
    return (f'<circle cx="13" cy="87" r="9" fill="{c_rastro}" opacity=".35"/>'
            f'<circle cx="36" cy="64" r="13" fill="{c_rastro}" opacity=".7"/>'
            f'<circle cx="69" cy="31" r="25" fill="{c_ponto}"/>')

# ---------- nome em curvas (Bahnschrift Bold) ----------
def nome_em_curvas(texto, altura_maiuscula):
    f = TTFont("C:/Windows/Fonts/bahnschrift.ttf")
    f = instantiateVariableFont(f, {"wght": 700, "wdth": 100})
    gs, cmap, hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
    cap = f["OS/2"].sCapHeight
    k = altura_maiuscula / cap
    rastreio = -0.01 * f["head"].unitsPerEm  # leve aperto de entreletra
    caminhos, x = [], 0
    for ch in texto:
        g = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x * k, 0)))
        caminhos.append(pen.getCommands())
        x += hmtx[g][0] + rastreio
    largura = (x - rastreio) * k
    return " ".join(caminhos), largura

D_NOME, L_NOME = nome_em_curvas(NOME, 100)  # baseline em y=0, maiúscula vai a -100

def svg(composicao, cor, fundo=False):
    cr, cp, ct = CORES[cor]
    sim = simbolo(cr, cp)
    if composicao == "simbolo":
        w, h, corpo = 120, 120, f'<g transform="translate(10 10)">{sim}</g>'
    elif composicao == "horizontal":
        # símbolo 150px, nome com maiúscula de 100px centrado na altura do símbolo
        w, h = 30 + 150 + 44 + L_NOME + 30, 210
        corpo = (f'<g transform="translate(30 30) scale(1.5)">{sim}</g>'
                 f'<path fill="{ct}" d="{D_NOME}" transform="translate(224 155)"/>')
    else:  # vertical
        w = max(L_NOME, 200) + 80
        h = 40 + 200 + 50 + 100 + 50
        corpo = (f'<g transform="translate({(w - 200) / 2} 40) scale(2)">{sim}</g>'
                 f'<path fill="{ct}" d="{D_NOME}" transform="translate({(w - L_NOME) / 2} 390)"/>')
    bg = f'<rect width="100%" height="100%" fill="{FUNDO[cor]}"/>' if fundo else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h}" viewBox="0 0 {w:.1f} {h}" role="img" aria-label="{NOME}">'
            f'<title>{NOME}</title>{bg}{corpo}</svg>')

def png(svg_txt, largura):
    doc = pymupdf.open(stream=svg_txt.encode(), filetype="svg")
    pg = doc[0]
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(largura / pg.rect.width, largura / pg.rect.width), alpha=True)
    return Image.open(io.BytesIO(pix.tobytes("png")))

def pdf(svg_txt, destino):
    doc = pymupdf.open(stream=svg_txt.encode(), filetype="svg")
    pymupdf.open("pdf", doc.convert_to_pdf()).save(destino)

def main():
    for pasta in ("svg", "png", "pdf", "icones"):
        (AQUI / pasta).mkdir(exist_ok=True)
    for comp in ("horizontal", "vertical", "simbolo"):
        for cor in CORES:
            base = f"rastro-{comp}-{cor}"
            s = svg(comp, cor)
            (AQUI / "svg" / f"{base}.svg").write_text(s, encoding="utf-8")
            larg = 2048 if comp == "simbolo" else 3200
            png(s, larg).save(AQUI / "png" / f"{base}.png")
            if not cor.startswith("monocromatica"):
                png(svg(comp, cor, fundo=True), larg).save(AQUI / "png" / f"{base}-com-fundo.png")
            pdf(s, AQUI / "pdf" / f"{base}.pdf")
    # ícones: símbolo sobre fundo, cantos arredondados, legível em 16px
    for cor in ("claro", "escuro"):
        cr, cp, _ = CORES[cor]
        fav = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" rx="26" fill="{FUNDO[cor]}"/>'
               f'<g transform="translate(14 14) scale(.92)">{simbolo(cr, cp)}</g></svg>')
        (AQUI / "icones" / f"favicon-{cor}.svg").write_text(fav, encoding="utf-8")
        imgs = {n: png(fav, n) for n in (16, 32, 48, 64, 180, 192, 512)}
        for n, im in imgs.items():
            im.save(AQUI / "icones" / f"icone-{cor}-{n}.png")
        imgs[64].save(AQUI / "icones" / f"favicon-{cor}.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("ok")

if __name__ == "__main__":
    main()
