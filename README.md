<p align="center">
  <img src="assets/demo.gif" alt="ARA 439 Arquivo em ação: a fita de backup mais recente é puxada da estante, o termômetro de idade sobe e o carimbo RESTAURADO EM ENSAIO é batido" width="820">
</p>

<p align="center">
  <img src="assets/logo.svg" alt="Logo do ARA 439 Arquivo" width="140">
</p>

# ARA 439 Arquivo

**Backup que nunca restaurou é esperança**

Saúde dos seus backups locais, medida na sua máquina: a **idade do último
backup** contra um prazo, os **checksums SHA-256 conferidos** arquivo a
arquivo, a **cobertura das pastas marcadas** em cada backup e um **ensaio
de restauração** de verdade — uma amostra é copiada ou extraída para uma
pasta temporária, a integridade é conferida e a pasta temporária é
**apagada ao terminar**. Backup que só existe no papel não conta: aqui ele
precisa voltar.

Tudo roda **100% local**: Python 3 só com biblioteca padrão, servidor web
apenas em `127.0.0.1:4390`, nenhuma rede externa, nenhum backup sai da sua
máquina.

![A estante de fitas do ARA 439 Arquivo](assets/print.png)

## A estante

A interface é a **estante de fitas de backup da sala de arquivo**:
montantes de aço furados, prateleiras com cartuchos de lombada colorida e
**etiqueta de papel com a data escrita à mão**, a **fita mais recente
puxada para fora** com faixa vermelha, o carimbo **RESTAURADO EM ENSAIO**
quando o ensaio passa e, montado no montante, o **termômetro de idade**
do último backup com a marca do prazo — a coluna fica vermelha quando o
prazo vence. Ao lado, a **ficha de arquivo pautada** (margem vermelha,
furos de fichário) mostra a leitura da fita clicada: cobertura das pastas
marcadas com ✓/✗, checksums e a amostra restaurada no ensaio. Os comandos
ficam numa plaqueta esmaltada na base da estante. Fontes do sistema, sem
CDN.

## O que ele mede

Aponte o Arquivo para uma pasta de backups. Cada **subpasta** (snapshot) e
cada arquivo **`.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tar.xz`**
dentro dela conta como um backup. A data de cada um vem do nome
(`AAAA-MM-DD`, contada ao meio-dia) ou, sem data no nome, do `mtime`.

| Medida | Como é conferida |
| --- | --- |
| Idade | dias desde o backup mais recente, contra o prazo (`idade_maxima_dias`, padrão 7); cada fita é classificada *dentro do prazo*, *atrasado* ou *muito velho* |
| Checksums SHA-256 | `checksums.sha256` dentro de cada backup (linhas `<sha256>  <caminho relativo>`, formato do `sha256sum`), `"checksums"` num `arquivo.json` interno, ou sidecar `<arquivo>.sha256` ao lado de um `.zip`/`.tar*`. **Divergente, ausente e sem registro** são contados separadamente |
| Cobertura | pastas marcadas no `arquivo.json` da pasta de backups presentes em cada backup; sem manifesto, a cobertura é *não avaliada* — nunca inventada |
| Ensaio de restauração | amostra determinística de até 5 arquivos (até 16 MiB cada) do backup mais recente, restaurada numa pasta temporária, SHA-256 conferido contra o gravado e **pasta temporária apagada** ao terminar |

A **nota (0–100)** é do backup mais recente: idade 30, checksums 30,
cobertura 20, ensaio 20 — componentes sem dado (sem manifesto, sem
checksums, ensaio desligado) saem da conta e os pesos renormalizam, em vez
de fingirem um valor. Vereditos: **íntegro e recente** (≥ 90), **saudável,
com ressalvas** (≥ 70), **atenção** (≥ 40) e **crítico** (< 40). Os
problemas dos backups antigos (checksum divergente, pasta marcada
faltando) aparecem como **alertas**, mesmo quando a nota do mais recente é
100.

Note a distinção que o Arquivo faz questão de manter: o **ensaio** prova
que o que está gravado volta fielmente; o **checksum** prova que o gravado
é igual ao original. Um backup pode passar no ensaio e ainda assim ter um
arquivo adulterado — e você fica sabendo dos dois fatos.

## Manifesto e checksums

Na pasta de backups, um `arquivo.json` opcional marca o que importa
(exemplo em [`exemplos/arquivo.json`](exemplos/arquivo.json)):

```json
{"pastas_marcadas": ["documentos", "fotos", "projetos"], "idade_maxima_dias": 7}
```

Dentro de cada backup, o `checksums.sha256` usa o formato do `sha256sum`,
com caminhos relativos ao backup (exemplo em
[`exemplos/checksums.sha256`](exemplos/checksums.sha256)):

```
d14680b9a5fed1194df37a784c78bae9dae5706b9e7f0212a2d933ae31afff59  documentos/contrato.txt
```

Você pode gerar esse arquivo na hora do backup com
`find . -type f -exec sha256sum {} + > checksums.sha256` dentro do
snapshot (ajustando o `./` inicial dos caminhos), ou gravar um sidecar
`backup-2026-12-13.zip.sha256` ao lado do arquivo compactado.

## Uso

```sh
./bin/ara439 demo                    # exemplo embutido determinístico
./bin/ara439 demo --json             # o mesmo, em JSON
./bin/ara439 scan ~/backups          # analisa a sua pasta de backups
./bin/ara439 scan ~/backups --json
./bin/ara439 scan ~/backups --sem-ensaio
./bin/ara439 scan ~/backups --agora 2026-12-14T12:00:00   # fixa a referência
./bin/ara439 serve                   # estante em http://127.0.0.1:4390
./bin/ara439 grafico                 # regrava assets/grafico.svg
./bin/ara439 help
```

Ou via `make demo`, `make scan PASTA=~/backups`, `make serve`,
`make grafico`, `make testes`.

A API da estante web responde JSON com **200/400/404/405**:
`GET /` (a estante), `GET /api/saude`, `GET /api/exemplo` e
`POST /api/analisar` com `{"caminho": "/home/voce/backups", "ensaio": true}`.

## O exemplo embutido

`demo` monta uma estante de exemplo numa pasta temporária — 4 backups
(snapshot de 13/12/2026, zip de 06/12 sem a pasta `projetos`, snapshot de
22/11 com um checksum divergente em `fotos/praia.txt` e tar.gz de 08/11 só
com `documentos`) — analisa com a data de referência fixada em
`2026-12-14T12:00:00` (parâmetro, para determinismo) e apaga a pasta.
Valores-âncora: último backup com **1,0 dia**, cobertura **100,0%**,
checksums **12/13 conferidos** (1 divergente, no backup antigo), ensaio
com **5 arquivos** restaurados e apagados, nota **100,0/100**, veredito
**íntegro e recente** — com os alertas do histórico logo abaixo.

![Gráfico da estante gerado pelo código](assets/grafico.svg)

O `assets/grafico.svg` acima é gerado pelo próprio código
(`./bin/ara439 grafico`) a partir do exemplo embutido e conferido byte a
byte nos testes e no CI. `print.png` e `demo.gif` (820×460) saem de
`tools/make_assets.py` (PIL).

## Privacidade e limitações

- **100% local, sem rede**: o único servidor escuta em `127.0.0.1:4390`;
  nada é enviado para fora e nenhum backup é modificado.
- **Única escrita**: o ensaio de restauração, numa pasta temporária do
  sistema, apagada ao terminar mesmo em caso de erro — o relatório diz se
  ela sumiu de fato. Use `--sem-ensaio` (ou desmarque na estante) para
  leitura estritamente somente-leitura. O comando `grafico` grava o SVG no
  destino que você indicar.
- **Amostra, não o backup inteiro**: o ensaio restaura até 5 arquivos de
  até 16 MiB do backup mais recente. Ele prova o caminho de volta, não
  cada byte — para isso servem os checksums.
- **Segurança na extração**: membros de zip/tar com caminho absoluto ou
  `..` são recusados (proteção contra *zip slip*), links simbólicos não
  são seguidos e são contados como ignorados.
- **Formatos**: snapshots em pasta e `.zip`/`.tar*`. Backups criptografados,
  incrementais proprietários (restic, borg, duplicati) e destinos em nuvem
  estão fora do escopo — o Arquivo lê o que está em arquivos comuns na sua
  máquina.
- **Data pelo nome**: se o nome contém `AAAA-MM-DD`, essa data manda
  (ao meio-dia); renomear um backup antigo com data nova engana a idade —
  os checksums e o ensaio continuam honestos.
- Backups muito grandes: a conferência de checksums lê cada arquivo
  registrado uma vez; em discos lentos isso pode demorar. Não há cache.

## Estrutura

```
bin/ara439            lançador (demo/scan/serve/grafico/help)
src/arquivo.py        núcleo: unidades, idade, checksums, cobertura, ensaio
src/cli.py            linha de comando
src/web.py            estante de fitas (127.0.0.1:4390) + API JSON
src/grafico.py        grafico.svg determinístico da estante
tests/test_arquivo.py testes unittest (núcleo, scan, CLI, API, gráfico)
tools/make_assets.py  print.png e demo.gif 820×460 com PIL
exemplos/             arquivo.json e checksums.sha256 de exemplo
assets/               demo.gif, logo.svg, print.png, grafico.svg
```

## Testes

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Python 3.10+ só com biblioteca padrão (PIL apenas para regenerar os
assets). Licença MIT — veja [LICENSE](LICENSE).
