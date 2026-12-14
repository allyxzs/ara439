#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460) com PIL.

Desenha a sala de arquivo do ARA 439 Arquivo: estante de aço com fitas de
backup etiquetadas à mão a partir dos dados reais do exemplo embutido, a
fita mais recente puxada para fora, o termômetro de idade e a ficha de
arquivo pautada. O GIF puxa a fita mais recente, sobe a coluna do
termômetro e bate o carimbo RESTAURADO EM ENSAIO.
Uso: python3 tools/make_assets.py
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
from arquivo import relatorio_demo  # noqa: E402

W, H = 820, 460
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
FITAS = [(138, 109, 59), (110, 59, 52), (63, 90, 84), (90, 74, 110),
         (116, 96, 74), (68, 88, 110)]
PAPEL = (242, 232, 207)
TINTA_MAO = (46, 74, 122)
CARIMBO = (205, 92, 72)


def fonte(caminho, tamanho):
    return ImageFont.truetype(caminho, tamanho)


def fita(d, x, y, backup, indice, recente=False, puxada=0.0):
    """Cartucho em pé: lombada, etiqueta torta com data à mão, faixa."""
    largura, altura = 80, 172
    y = y - (17 * puxada if recente else 0)
    cor = FITAS[indice % len(FITAS)]
    d.rounded_rectangle([x + 5, y + 7, x + largura + 5, y + altura + 7], 6,
                        fill=(0, 0, 0, 110))
    d.rounded_rectangle([x, y, x + largura, y + altura], 6, fill=cor)
    d.rounded_rectangle([x, y, x + 14, y + altura], 6, fill=(0, 0, 0, 80))
    d.rounded_rectangle([x + largura - 10, y, x + largura, y + altura], 5,
                        fill=(255, 255, 255, 28))
    # etiqueta de papel
    ex0, ey0, ex1, ey1 = x + 15, y + 18, x + largura - 4, y + 100
    d.rectangle([ex0 + 2, ey0 + 3, ex1 + 2, ey1 + 3], fill=(0, 0, 0, 70))
    d.rectangle([ex0, ey0, ex1, ey1], fill=(247, 239, 218))
    for ly in (ey0 + 21, ey0 + 41, ey0 + 61):
        d.line([(ex0 + 5, ly), (ex1 - 5, ly)], fill=(185, 166, 126), width=1)
    data = backup["data"]
    d.text(((ex0 + ex1) / 2, ey0 + 4),
           f"{data[8:10]}/{data[5:7]}/{data[:4]}",
           font=fonte(SERIF, 11), fill=TINTA_MAO, anchor="ma")
    d.text(((ex0 + ex1) / 2, ey0 + 24),
           f"{backup['tipo']} · {backup['arquivos']} arq.",
           font=fonte(SERIF, 9), fill=TINTA_MAO, anchor="ma")
    d.text(((ex0 + ex1) / 2, ey0 + 44), "conferida",
           font=fonte(SERIF, 9.5), fill=TINTA_MAO, anchor="ma")
    d.text(((ex0 + ex1) / 2, ey0 + 64),
           f"{backup['idade_dias']:.0f} dia" + ("s" if backup["idade_dias"] != 1 else ""),
           font=fonte(SERIF, 11), fill=TINTA_MAO, anchor="ma")
    if recente:
        d.rectangle([x + 14, y + 106, x + largura, y + 124], fill=CARIMBO)
        d.text((x + 14 + (largura - 14) / 2, y + 109), "MAIS RECENTE",
               font=fonte(MONO_B, 9), fill=PAPEL, anchor="ma")
    # carretéis na base do cartucho
    for cx in (x + 34, x + 64):
        d.ellipse([cx - 11, y + altura - 34, cx + 11, y + altura - 12],
                  fill=(43, 33, 24))
        d.ellipse([cx - 4, y + altura - 27, cx + 4, y + altura - 19],
                  fill=(201, 188, 147))


def cena(rel, fracao=1.0):
    img = Image.new("RGB", (W, H), (76, 79, 71))
    d = ImageDraw.Draw(img, "RGBA")
    # parede e rodapé
    for y in range(H):
        tom = 86 - y // 12
        d.line([(0, y), (W, y)], fill=(tom, tom + 3, tom - 5))
    d.rectangle([0, 398, W, H], fill=(46, 48, 42))
    # estante de aço
    ex, ey, elarg, ealt = 26, 30, 512, 392
    d.rectangle([ex + 8, ey + 12, ex + elarg + 8, ey + ealt + 12],
                fill=(0, 0, 0, 90))
    d.rectangle([ex, ey, ex + elarg, ey + ealt], fill=(57, 66, 60))
    d.rectangle([ex, ey, ex + elarg, ey + 10], fill=(85, 99, 90))
    for px in (ex + 4, ex + elarg - 18):
        d.rectangle([px, ey - 6, px + 14, ey + ealt + 6], fill=(85, 99, 90))
        for furo in range(9):
            cy = ey + 24 + furo * 42
            d.ellipse([px + 4, cy - 3, px + 10, cy + 3], fill=(32, 38, 31))
    d.text((ex + elarg / 2, ey + 16), "ARA 439 · ARQUIVO",
           font=fonte(SERIF, 20), fill=(233, 223, 194), anchor="ma")
    d.text((ex + elarg / 2, ey + 42),
           "Backup que nunca restaurou é esperança",
           font=fonte(SERIF, 12), fill=(201, 188, 147), anchor="ma")
    # prateleira com as quatro fitas do exemplo
    tabua_y = ey + 268
    for i, backup in enumerate(rel["backups"][:4]):
        fita(d, ex + 30 + i * 102, tabua_y - 172, backup, i,
             recente=(i == 0), puxada=fracao)
    d.rectangle([ex + 14, tabua_y, ex + elarg - 14, tabua_y + 13],
                fill=(85, 99, 90))
    d.rectangle([ex + 14, tabua_y + 13, ex + elarg - 14, tabua_y + 18],
                fill=(36, 43, 38))
    # leitura sob a prateleira
    r = rel["resumo"]
    d.text((ex + 30, tabua_y + 34),
           f"{r['backups']} backups · checksums {r['checksums_ok']}/"
           f"{r['checksums_conferidos']} conferidos",
           font=fonte(MONO, 12.5), fill=(183, 194, 174))
    d.text((ex + 30, tabua_y + 56),
           f"nota {r['nota']:.1f}".replace(".", ",")
           + f"/100 · {r['veredito']}",
           font=fonte(MONO, 12.5), fill=(183, 194, 174))
    d.text((ex + 30, tabua_y + 84),
           "ensaio: 5 arquivos restaurados e apagados",
           font=fonte(MONO, 12.5), fill=(183, 194, 174))
    # carimbo do ensaio (aparece no fim do GIF)
    if fracao > 0.55:
        alfa = int(235 * min(1.0, (fracao - 0.55) / 0.3))
        carimbo = Image.new("RGBA", (252, 40), (0, 0, 0, 0))
        dc = ImageDraw.Draw(carimbo)
        dc.rounded_rectangle([2, 2, 250, 38], 5, outline=CARIMBO + (alfa,),
                             width=3)
        dc.text((126, 9), "RESTAURADO EM ENSAIO", font=fonte(MONO_B, 15),
                fill=CARIMBO + (alfa,), anchor="ma")
        carimbo = carimbo.rotate(7, expand=True, resample=Image.BICUBIC)
        img.paste(carimbo, (ex + 128, ey + 198), carimbo)
        d = ImageDraw.Draw(img, "RGBA")
    # termômetro de idade no montante
    tx = ex + elarg - 52
    topo, base = ey + 96, ey + 300
    idade = r["idade_ultimo_dias"]
    limite = rel["idade_maxima_dias"]
    teto = max(limite * 2, idade * 1.15)
    d.text((tx + 13, topo - 34), "IDADE", font=fonte(MONO_B, 10),
           fill=(201, 188, 147), anchor="ma")
    d.text((tx + 13, topo - 20), "ÚLTIMO", font=fonte(MONO_B, 10),
           fill=(201, 188, 147), anchor="ma")
    d.rounded_rectangle([tx, topo, tx + 26, base], 13, fill=(233, 226, 204),
                        outline=(35, 42, 36), width=2)
    nivel = min(base - 14,
                base - (base - topo) * min(idade / teto, 1) * fracao)
    d.rounded_rectangle([tx + 6, nivel, tx + 20, base - 4], 7,
                        fill=(122, 154, 91))
    y_limite = base - (base - topo) * (limite / teto)
    d.line([(tx - 8, y_limite), (tx + 34, y_limite)], fill=CARIMBO, width=3)
    d.rounded_rectangle([tx - 14, y_limite - 19, tx + 40, y_limite - 4], 4,
                        fill=(36, 42, 38, 215))
    d.text((tx + 13, y_limite - 17), f"prazo {limite:g} d",
           font=fonte(MONO_B, 10), fill=(240, 195, 180), anchor="ma")
    d.ellipse([tx - 10, base - 6, tx + 36, base + 40], fill=(233, 226, 204),
              outline=(35, 42, 36), width=2)
    d.ellipse([tx - 2, base + 2, tx + 28, base + 32], fill=(122, 154, 91))
    d.text((tx + 13, base + 48),
           f"{idade:.1f}".replace(".", ",") + " dia",
           font=fonte(MONO, 12), fill=(236, 227, 203), anchor="ma")
    # ficha de arquivo pautada
    fx, fy, flarg, falt = 562, 44, 232, 372
    d.rectangle([fx + 7, fy + 10, fx + flarg + 7, fy + falt + 10],
                fill=(0, 0, 0, 100))
    d.rectangle([fx, fy, fx + flarg, fy + falt], fill=(248, 240, 218))
    for y in range(fy + 64, fy + falt - 8, 24):
        d.line([(fx + 8, y), (fx + flarg - 8, y)], fill=(170, 185, 200),
               width=1)
    d.line([(fx + 26, fy + 6), (fx + 26, fy + falt - 6)],
           fill=(176, 74, 56, 170), width=2)
    for cy in (fy + 90, fy + falt - 90):
        d.ellipse([fx + 7, cy - 6, fx + 19, cy + 6], fill=(76, 79, 71))
    d.text((fx + flarg / 2 + 8, fy + 14), "FICHA DE ARQUIVO",
           font=fonte(MONO_B, 13), fill=(43, 33, 24), anchor="ma")
    d.line([(fx + 34, fy + 40), (fx + flarg - 12, fy + 40)],
           fill=(138, 109, 59), width=2)
    ultimo = rel["backups"][0]
    linhas = [
        (ultimo["nome"], True),
        ("idade: 1,0 dia · no prazo", False),
        ("cobertura: 100,0%", False),
        ("✓ documentos · ✓ fotos", False),
        ("✓ projetos", False),
        ("checksums: 6/6 ok", False),
        ("1 sem registro", False),
        ("ensaio: 5 arquivos", False),
        ("integridade ok", False),
        ("temp. apagada", False),
        ("", False),
        ("alertas:", True),
        ("· divergente 22/11", False),
        ("· zip sem projetos", False),
    ]
    for i, (texto, negrito) in enumerate(linhas):
        cor = (110, 32, 16) if texto.startswith("·") else (61, 47, 26)
        d.text((fx + 34, fy + 50 + i * 22), texto,
               font=fonte(MONO_B if negrito else MONO, 11.5), fill=cor)
    # selo verde na ficha
    d.rounded_rectangle([fx + 128, fy + falt - 86, fx + flarg - 12,
                         fy + falt - 62], 4, outline=(61, 107, 76), width=2)
    d.text(((fx + 128 + fx + flarg - 12) / 2, fy + falt - 80),
           "RESTAURADO", font=fonte(MONO_B, 11), fill=(61, 107, 76),
           anchor="ma")
    return img


def main():
    rel = relatorio_demo()
    assets = RAIZ / "assets"
    cena(rel, 1.0).save(assets / "print.png")
    quadros = [cena(rel, f) for f in
               (0.0, 0.18, 0.36, 0.54, 0.72, 0.88, 1.0, 1.0, 1.0)]
    quadros[0].save(assets / "demo.gif", save_all=True,
                    append_images=quadros[1:], duration=420, loop=0)
    print("assets/print.png e assets/demo.gif gravados (820x460)")


if __name__ == "__main__":
    main()
