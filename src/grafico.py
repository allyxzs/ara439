"""Gráfico SVG do ARA 439 Arquivo: a estante de fitas, gerada pelo código.

Determinístico byte a byte a partir do exemplo embutido: prateleiras de
aço com cartuchos etiquetados à mão (data de cada backup), a fita mais
recente puxada para fora com o carimbo RESTAURADO EM ENSAIO, barras de
idade contra o prazo e o termômetro de idade à direita. Sem fontes
externas — só famílias do sistema.
"""

from __future__ import annotations

import html

from arquivo import NOME, SLOGAN, relatorio_demo

LARGURA, ALTURA = 980, 560
PAREDE = "#4c4f47"
ACO = "#39423c"
ACO_CLARO = "#55635a"
PAPEL = "#f2e8cf"
TINTA = "#33302a"
CARIMBO = "#9c3a2b"
FITAS = ["#8a6d3b", "#6e3b34", "#3f5a54", "#5a4a6e", "#74604a", "#44586e"]


def _fita(x: float, y: float, backup: dict, indice: int,
          recente: bool) -> list[str]:
    """Um cartucho em pé na prateleira: lombada, etiqueta e data à mão."""
    cor = FITAS[indice % len(FITAS)]
    largura, altura = 92, 168
    desloc = -16 if recente else 0
    partes = [
        f'<g transform="translate({x:.0f} {y + desloc:.0f})">',
        f'<rect x="3" y="6" width="{largura}" height="{altura}" rx="5" '
        f'fill="#000" opacity="0.35"/>',
        f'<rect width="{largura}" height="{altura}" rx="5" fill="{cor}"/>',
        f'<rect width="14" height="{altura}" rx="5" fill="#000" '
        f'opacity="0.28"/>',
        f'<rect x="{largura - 12}" width="12" height="{altura}" rx="5" '
        f'fill="#fff" opacity="0.10"/>',
        # etiqueta de papel colada, levemente torta
        f'<g transform="rotate({-2 if indice % 2 else 1.5} 46 62)">',
        f'<rect x="12" y="26" width="68" height="72" rx="2" fill="{PAPEL}"/>',
        f'<line x1="18" y1="50" x2="74" y2="50" stroke="#b9a67e" '
        f'stroke-width="1"/>',
        f'<line x1="18" y1="72" x2="74" y2="72" stroke="#b9a67e" '
        f'stroke-width="1"/>',
        f'<text x="46" y="45" text-anchor="middle" font-size="12.5" '
        f'fill="#2e4a7a" font-family="Segoe Script, Comic Sans MS, cursive">'
        f'{html.escape(backup["data"][8:10])}/'
        f'{html.escape(backup["data"][5:7])}/'
        f'{html.escape(backup["data"][:4])}</text>',
        f'<text x="46" y="67" text-anchor="middle" font-size="11" '
        f'fill="#2e4a7a" font-family="Segoe Script, Comic Sans MS, cursive">'
        f'{html.escape(backup["tipo"])}</text>',
        f'<text x="46" y="89" text-anchor="middle" font-size="10.5" '
        f'fill="#2e4a7a" font-family="Segoe Script, Comic Sans MS, cursive">'
        f'{backup["arquivos"]} arq.</text>',
        "</g>",
    ]
    if recente:
        partes += [
            f'<rect x="8" y="104" width="76" height="17" fill="{CARIMBO}"/>',
            f'<text x="46" y="116" text-anchor="middle" font-size="9.5" '
            f'letter-spacing="1.5" fill="{PAPEL}" '
            f'font-family="Courier New, monospace">MAIS RECENTE</text>',
        ]
    # idade escrita na lombada, embaixo
    idade = f'{backup["idade_dias"]:.0f} d'
    partes += [
        f'<text x="46" y="{altura - 12}" text-anchor="middle" '
        f'font-size="12" fill="{PAPEL}" '
        f'font-family="Courier New, monospace">{idade}</text>',
        "</g>",
    ]
    return partes


def gerar_svg(rel: dict | None = None) -> str:
    rel = rel or relatorio_demo()
    backups = rel["backups"]
    limite = rel["idade_maxima_dias"]
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGURA}" '
        f'height="{ALTURA}" viewBox="0 0 {LARGURA} {ALTURA}">',
        f'<rect width="{LARGURA}" height="{ALTURA}" fill="{PAREDE}"/>',
        # textura da parede da sala de arquivo
        *[f'<line x1="{x}" y1="0" x2="{x}" y2="{ALTURA}" stroke="#fff" '
          f'stroke-width="1" opacity="0.03"/>' for x in range(0, LARGURA, 26)],
        f'<text x="42" y="52" font-size="27" letter-spacing="3" '
        f'fill="{PAPEL}" font-family="Georgia, serif">'
        f'{html.escape(NOME.upper())}</text>',
        f'<text x="44" y="78" font-size="15" font-style="italic" '
        f'fill="#cfc39f" font-family="Georgia, serif">'
        f'{html.escape(SLOGAN)}</text>',
    ]
    # ---- estante de aço: montantes e duas prateleiras
    ex, ey, elarg = 42, 104, 660
    partes.append(
        f'<rect x="{ex}" y="{ey}" width="{elarg}" height="356" '
        f'fill="{ACO}"/>')
    for px in (ex, ex + elarg - 14):
        partes.append(
            f'<rect x="{px}" y="{ey - 8}" width="14" height="372" '
            f'fill="{ACO_CLARO}"/>')
        for furo in range(9):
            partes.append(
                f'<circle cx="{px + 7}" cy="{ey + 22 + furo * 40}" r="2.6" '
                f'fill="#242b26"/>')
    prateleiras = [ey + 196, ey + 356]
    for py in prateleiras:
        partes.append(
            f'<rect x="{ex}" y="{py}" width="{elarg}" height="12" '
            f'fill="{ACO_CLARO}"/>')
        partes.append(
            f'<rect x="{ex}" y="{py + 12}" width="{elarg}" height="5" '
            f'fill="#242b26"/>')
    # fitas: 4 na prateleira de cima, o resto embaixo
    for i, backup in enumerate(backups[:8]):
        linha = 0 if i < 4 else 1
        coluna = i % 4
        x = ex + 42 + coluna * 152
        y = prateleiras[linha] - 168
        partes += _fita(x, y, backup, i, recente=(i == 0))
    # carimbo do ensaio, sobre a prateleira de cima
    if backups and backups[0]["ensaio"]["ok"]:
        partes += [
            '<g transform="translate(430 248) rotate(-7)">',
            f'<rect width="212" height="34" rx="4" fill="none" '
            f'stroke="{CARIMBO}" stroke-width="3" opacity="0.88"/>',
            f'<text x="106" y="23" text-anchor="middle" font-size="15" '
            f'font-weight="bold" letter-spacing="2" fill="{CARIMBO}" '
            f'opacity="0.88" font-family="Courier New, monospace">'
            f'RESTAURADO EM ENSAIO</text>',
            "</g>",
        ]
    # ---- termômetro de idade do último backup
    tx = 772
    idade = rel["resumo"]["idade_ultimo_dias"] or 0
    teto = max(limite * 2, idade * 1.15, 1)
    topo, base = 150, 428
    nivel = base - (base - topo) * min(idade / teto, 1)
    y_limite = base - (base - topo) * (limite / teto)
    cor_nivel = "#7a9a5b" if idade <= limite else CARIMBO
    partes += [
        f'<text x="{tx + 34}" y="128" text-anchor="middle" font-size="12" '
        f'letter-spacing="2" fill="{PAPEL}" '
        f'font-family="Courier New, monospace">IDADE DO</text>',
        f'<text x="{tx + 34}" y="144" text-anchor="middle" font-size="12" '
        f'letter-spacing="2" fill="{PAPEL}" '
        f'font-family="Courier New, monospace">ÚLTIMO BACKUP</text>',
        f'<rect x="{tx + 20}" y="{topo}" width="28" height="{base - topo}" '
        f'rx="14" fill="#e9e2cc" stroke="#2c332d" stroke-width="2"/>',
        f'<rect x="{tx + 26}" y="{nivel:.1f}" width="16" '
        f'height="{base - nivel:.1f}" fill="{cor_nivel}"/>',
        f'<circle cx="{tx + 34}" cy="{base + 14}" r="24" fill="#e9e2cc" '
        f'stroke="#2c332d" stroke-width="2"/>',
        f'<circle cx="{tx + 34}" cy="{base + 14}" r="16" '
        f'fill="{cor_nivel}"/>',
        f'<line x1="{tx + 8}" y1="{y_limite:.1f}" x2="{tx + 60}" '
        f'y2="{y_limite:.1f}" stroke="{CARIMBO}" stroke-width="2.5"/>',
        f'<text x="{tx + 66}" y="{y_limite + 4:.1f}" font-size="12" '
        f'fill="{PAPEL}" font-family="Courier New, monospace">'
        f'prazo {limite:g} d</text>',
    ]
    for dias in range(0, int(teto) + 1, 7):
        y = base - (base - topo) * (dias / teto)
        partes.append(
            f'<line x1="{tx + 12}" y1="{y:.1f}" x2="{tx + 20}" y2="{y:.1f}" '
            f'stroke="{PAPEL}" stroke-width="1.6"/>')
        partes.append(
            f'<text x="{tx + 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="{PAPEL}" '
            f'font-family="Courier New, monospace">{dias}</text>')
    idade_txt = f"{idade:.1f}".replace(".", ",")
    partes.append(
        f'<text x="{tx + 34}" y="{base + 62}" text-anchor="middle" '
        f'font-size="17" fill="{PAPEL}" '
        f'font-family="Courier New, monospace">{idade_txt} dia'
        f'{"s" if idade != 1 else ""}</text>')
    # ---- rodapé: a leitura da estante
    r = rel["resumo"]
    nota = f"{r['nota']:.1f}".replace(".", ",")
    partes.append(
        f'<text x="42" y="{ALTURA - 30}" font-size="14.5" fill="#cfc39f" '
        f'font-family="Courier New, monospace">'
        f'{r["backups"]} backups · checksums {r["checksums_ok"]}/'
        f'{r["checksums_conferidos"]} conferidos · '
        f'{r["checksums_divergentes"]} divergente · nota {nota}/100 · '
        f'{html.escape(r["veredito"])}</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
