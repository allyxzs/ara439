"""CLI do ARA 439 Arquivo: demo / scan / serve / grafico / help."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from arquivo import HOST, NOME, PORTA, SLOGAN, escanear, relatorio_demo, \
    texto_relatorio

AJUDA = f"""{NOME} — {SLOGAN}

Saúde de backups locais: idade do último backup, checksums SHA-256
conferidos, cobertura das pastas marcadas e ensaio de restauração de uma
amostra (copiada/extraída para pasta temporária, conferida e apagada —
a única escrita do programa). Nada sai da sua máquina.

Uso:
  ./bin/ara439 demo                 relatório do exemplo embutido
  ./bin/ara439 demo --json          o mesmo, em JSON
  ./bin/ara439 scan <pasta>         analisa uma pasta de backups
  ./bin/ara439 scan <pasta> --json
  ./bin/ara439 scan <pasta> --sem-ensaio
                                    sem o ensaio de restauração
  ./bin/ara439 scan <pasta> --agora 2026-12-14T12:00:00
                                    fixa a data de referência (determinismo)
  ./bin/ara439 serve                estante web em http://{HOST}:{PORTA}
  ./bin/ara439 grafico [destino]    grava o gráfico SVG da estante
                                    (padrão: assets/grafico.svg)
  ./bin/ara439 help                 esta ajuda

O que conta como backup na pasta indicada:
  subpastas (snapshots) e arquivos .zip, .tar, .tar.gz, .tgz, .tar.bz2,
  .tar.xz. A data vem do nome (AAAA-MM-DD, ao meio-dia) ou do mtime.

Manifesto opcional na pasta de backups (arquivo.json):
  {{"pastas_marcadas": ["documentos", "fotos"], "idade_maxima_dias": 7}}

Checksums: checksums.sha256 dentro de cada backup (linhas
"<sha256>  <caminho relativo>"), "checksums" num arquivo.json interno,
ou sidecar <arquivo>.sha256 ao lado de um .zip/.tar*.
"""


def _opcao(args: list[str], nome: str) -> str | None:
    if nome in args:
        i = args.index(nome)
        if i + 1 < len(args):
            return args[i + 1]
    return None


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    comando = args[0] if args else "help"
    resto = args[1:]

    if comando in ("help", "--help", "-h", "ajuda"):
        print(AJUDA)
        return 0

    if comando == "demo":
        rel = relatorio_demo()
        print(json.dumps(rel, ensure_ascii=False, indent=2)
              if "--json" in resto else texto_relatorio(rel), end="")
        return 0

    if comando == "scan":
        caminhos = [a for i, a in enumerate(resto)
                    if not a.startswith("--")
                    and (i == 0 or resto[i - 1] != "--agora")]
        if len(caminhos) != 1:
            print("uso: ./bin/ara439 scan <pasta-de-backups> [--json] "
                  "[--sem-ensaio] [--agora ISO]", file=sys.stderr)
            return 2
        agora = None
        texto_agora = _opcao(resto, "--agora")
        if texto_agora:
            try:
                agora = datetime.fromisoformat(texto_agora)
            except ValueError:
                print(f"erro: --agora inválido: {texto_agora}",
                      file=sys.stderr)
                return 2
        try:
            rel = escanear(caminhos[0], agora=agora,
                           fazer_ensaio="--sem-ensaio" not in resto)
        except (FileNotFoundError, NotADirectoryError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(rel, ensure_ascii=False, indent=2)
              if "--json" in resto else texto_relatorio(rel), end="")
        return 0

    if comando == "grafico":
        from grafico import gerar_svg
        destino = Path(resto[0]) if resto else \
            Path(__file__).resolve().parent.parent / "assets" / "grafico.svg"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(gerar_svg(), encoding="utf-8")
        print(f"gráfico da estante gravado em {destino}")
        return 0

    if comando == "serve":
        from web import servir
        servir()
        return 0

    print(f"comando desconhecido: {comando}\n", file=sys.stderr)
    print(AJUDA, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
