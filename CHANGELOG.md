# Changelog — ARA 439 Arquivo

## 1.0.0 — 2026-12-14

Primeira versão da estante de fitas de backup.

- Saúde de backups locais numa pasta indicada: snapshots em subpastas e
  arquivos `.zip`/`.tar`/`.tar.gz`/`.tgz`/`.tar.bz2`/`.tar.xz`, com data
  pelo nome (`AAAA-MM-DD` ao meio-dia) ou pelo `mtime`.
- Idade do último backup contra prazo configurável
  (`idade_maxima_dias`, padrão 7), classificação por fita (dentro do
  prazo/atrasado/muito velho) e termômetro de idade na interface.
- Checksums SHA-256 conferidos a partir de `checksums.sha256` interno,
  `"checksums"` em `arquivo.json` interno ou sidecar `<arquivo>.sha256`;
  divergentes, ausentes e sem registro contados separadamente.
- Cobertura das pastas marcadas (`arquivo.json` na pasta de backups);
  sem manifesto, cobertura não avaliada em vez de inventada.
- Ensaio de restauração do backup mais recente: amostra determinística de
  até 5 arquivos (até 16 MiB cada) restaurada em pasta temporária,
  integridade conferida por SHA-256 e pasta apagada ao terminar — a
  única escrita do programa, desligável com `--sem-ensaio`. Membros com
  caminho absoluto ou `..` recusados; links simbólicos não seguidos.
- Nota 0–100 do backup mais recente (idade 30, checksums 30, cobertura
  20, ensaio 20, com renormalização dos componentes sem dado), veredito e
  alertas do histórico.
- Exemplo embutido determinístico gerado em pasta temporária com data de
  referência parametrizada: 4 backups, último com 1,0 dia, cobertura
  100,0%, checksums 12/13, ensaio com 5 arquivos, nota 100,0.
- CLI `bin/ara439` com `demo`, `scan <pasta>`, `serve`, `grafico` e
  `help` (relatório em texto ou `--json`, `--sem-ensaio`, `--agora`).
- Estante web em `127.0.0.1:4390`: prateleiras de aço com fitas
  etiquetadas à mão, fita mais recente puxada para fora, carimbo
  RESTAURADO EM ENSAIO, termômetro de idade e ficha de arquivo pautada.
  API JSON com 200/400/404/405.
- `assets/grafico.svg` gerado pelo código e conferido byte a byte nos
  testes e no CI; `print.png`/`demo.gif` 820×460 via
  `tools/make_assets.py`.
- Testes `unittest` cobrindo núcleo, scan, ensaio, CLI, API e gráfico.
