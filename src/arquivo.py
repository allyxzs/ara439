"""ARA 439 Arquivo — saúde de backups locais, sem sair da máquina.

Mede quatro coisas numa pasta de backups:

1. **Idade** do backup mais recente (data no nome ``AAAA-MM-DD`` quando
   existe — contada ao meio-dia — senão o ``mtime``), contra um prazo
   configurável (padrão: 7 dias).
2. **Checksums SHA-256 conferidos**: cada backup pode trazer um
   ``checksums.sha256`` (formato ``<hash>  <caminho>``, caminhos relativos
   ao backup) ou um ``arquivo.json`` com ``"checksums"``; arquivos
   ``.zip``/``.tar*`` também aceitam um sidecar ``<arquivo>.sha256`` ao
   lado, na pasta de backups. Divergente, ausente e sem registro são
   contados separadamente — nunca somem no total.
3. **Cobertura das pastas marcadas**: a pasta de backups pode trazer um
   ``arquivo.json`` com ``"pastas_marcadas"`` (e opcionalmente
   ``"idade_maxima_dias"``); cada backup é conferido contra essa lista.
   Sem manifesto, a cobertura é ``None`` (não avaliada), nunca inventada.
4. **Ensaio de restauração** do backup mais recente: uma amostra
   determinística de até 5 arquivos (de até 16 MiB cada) é copiada ou
   extraída para uma pasta temporária, o SHA-256 do restaurado é
   comparado com o do gravado e a pasta temporária é **apagada ao
   terminar**. É a única escrita do programa (além do ``grafico`` pedido
   explicitamente) e está documentada no README.

Unidades de backup reconhecidas na pasta indicada: subpastas (snapshots)
e arquivos ``.zip``, ``.tar``, ``.tar.gz``, ``.tgz``, ``.tar.bz2`` e
``.tar.xz``. Links simbólicos não são seguidos e membros de arquivo com
caminho absoluto ou ``..`` são recusados no ensaio (proteção contra
*zip slip*). Nada é enviado para a rede; o servidor web escuta só em
127.0.0.1.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import tarfile
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

NOME = "ARA 439 Arquivo"
SLOGAN = "Backup que nunca restaurou é esperança"
HOST = "127.0.0.1"
PORTA = 4390

IDADE_MAXIMA_PADRAO = 7
AMOSTRA_MAX = 5
AMOSTRA_TETO_BYTES = 16 * 1024 * 1024
EXTENSOES_TAR = (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tar")
_DATA_NO_NOME = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_LINHA_CHECKSUM = re.compile(r"^([0-9a-fA-F]{64})[ \t]+\*?(.+?)\s*$")


# ---------------------------------------------------------------- utilidades

def sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as fh:
        for bloco in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def formatar_bytes(n: int) -> str:
    """Bytes em pt-BR: 512 B, 1,5 KiB, 3,2 MiB..."""
    valor = float(n)
    for unidade in ("B", "KiB", "MiB", "GiB", "TiB"):
        if valor < 1024 or unidade == "TiB":
            if unidade == "B":
                return f"{int(valor)} B"
            return f"{valor:.1f}".replace(".", ",") + f" {unidade}"
        valor /= 1024
    return f"{n} B"  # inalcançável


def data_do_nome(nome: str) -> datetime | None:
    """Data AAAA-MM-DD embutida no nome, contada ao meio-dia."""
    m = _DATA_NO_NOME.search(nome)
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                        12, 0, 0)
    except ValueError:
        return None


def analisar_checksums(texto: str) -> dict[str, str]:
    """Lê linhas ``<sha256>  <caminho>`` (formato do sha256sum)."""
    registrados: dict[str, str] = {}
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        m = _LINHA_CHECKSUM.match(linha)
        if m:
            registrados[m.group(2).replace("\\", "/")] = m.group(1).lower()
    return registrados


# ------------------------------------------------------------------- unidades

class Unidade:
    """Um backup: snapshot em pasta ou arquivo zip/tar.

    Expõe a lista de membros (caminho relativo POSIX, tamanho) e sabe ler
    o conteúdo de um membro sem extrair o backup inteiro.
    """

    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.nome = caminho.name
        nome_min = self.nome.lower()
        if caminho.is_dir():
            self.tipo = "pasta"
        elif nome_min.endswith(".zip"):
            self.tipo = "zip"
        elif nome_min.endswith(EXTENSOES_TAR):
            self.tipo = "tar"
        else:
            raise ValueError(f"não é um backup reconhecido: {self.nome}")
        self.membros: list[tuple[str, int]] = []   # (relativo, bytes)
        self.ignorados = 0                          # links, membros inseguros
        self._listar()

    # -- listagem ------------------------------------------------------
    def _listar(self) -> None:
        if self.tipo == "pasta":
            for raiz, pastas, arquivos in os.walk(self.caminho):
                pastas[:] = sorted(p for p in pastas
                                   if not (Path(raiz) / p).is_symlink())
                for nome in sorted(arquivos):
                    p = Path(raiz) / nome
                    if p.is_symlink():
                        self.ignorados += 1
                        continue
                    rel = p.relative_to(self.caminho).as_posix()
                    self.membros.append((rel, p.stat().st_size))
        elif self.tipo == "zip":
            with zipfile.ZipFile(self.caminho) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    rel = info.filename.replace("\\", "/")
                    if not _caminho_seguro(rel):
                        self.ignorados += 1
                        continue
                    self.membros.append((rel, info.file_size))
        else:  # tar
            with tarfile.open(self.caminho) as tf:
                for membro in tf.getmembers():
                    if not membro.isfile():
                        if membro.issym() or membro.islnk():
                            self.ignorados += 1
                        continue
                    rel = membro.name.replace("\\", "/").lstrip("./")
                    if not _caminho_seguro(rel):
                        self.ignorados += 1
                        continue
                    self.membros.append((rel, membro.size))
        self.membros.sort()

    # -- leitura -------------------------------------------------------
    def ler(self, rel: str) -> bytes:
        if self.tipo == "pasta":
            return (self.caminho / rel).read_bytes()
        if self.tipo == "zip":
            with zipfile.ZipFile(self.caminho) as zf:
                return zf.read(rel)
        with tarfile.open(self.caminho) as tf:
            membro = tf.getmember(rel)
            fh = tf.extractfile(membro)
            if fh is None:
                raise OSError(f"membro ilegível no tar: {rel}")
            return fh.read()

    def sha256_membro(self, rel: str) -> str:
        if self.tipo == "pasta":
            return sha256_arquivo(self.caminho / rel)
        return sha256_bytes(self.ler(rel))

    # -- metadados -----------------------------------------------------
    def data(self) -> tuple[datetime, str]:
        do_nome = data_do_nome(self.nome)
        if do_nome is not None:
            return do_nome, "data no nome"
        return datetime.fromtimestamp(self.caminho.stat().st_mtime), "mtime"

    def pastas_topo(self) -> list[str]:
        return sorted({rel.split("/")[0] for rel, _ in self.membros
                       if "/" in rel})

    def checksums_registrados(self) -> dict[str, str]:
        """checksums.sha256 / arquivo.json de dentro do backup + sidecar."""
        registrados: dict[str, str] = {}
        nomes = {rel for rel, _ in self.membros}
        if "checksums.sha256" in nomes:
            registrados.update(analisar_checksums(
                self.ler("checksums.sha256").decode("utf-8", "replace")))
        if "arquivo.json" in nomes:
            try:
                dados = json.loads(self.ler("arquivo.json")
                                   .decode("utf-8", "replace"))
            except ValueError:
                dados = {}
            if isinstance(dados, dict) and isinstance(
                    dados.get("checksums"), dict):
                for caminho, h in dados["checksums"].items():
                    if isinstance(h, str) and re.fullmatch(
                            r"[0-9a-fA-F]{64}", h):
                        registrados[str(caminho).replace("\\", "/")] = \
                            h.lower()
        if self.tipo != "pasta":
            sidecar = self.caminho.with_name(self.nome + ".sha256")
            if sidecar.is_file() and not sidecar.is_symlink():
                achados = analisar_checksums(
                    sidecar.read_text(encoding="utf-8", errors="replace"))
                for h in achados.values():
                    registrados[self.nome] = h
        return registrados


def _caminho_seguro(rel: str) -> bool:
    """Recusa absoluto, ``..`` e vazio — o ensaio nunca escreve fora do temp."""
    if not rel or rel.startswith("/") or ":" in rel.split("/")[0]:
        return False
    return all(parte not in ("", "..") for parte in rel.split("/"))


def descobrir_unidades(pasta: Path) -> list[Unidade]:
    unidades = []
    for filho in sorted(pasta.iterdir(), key=lambda p: p.name):
        if filho.name.startswith(".") or filho.is_symlink():
            continue
        nome_min = filho.name.lower()
        if filho.is_dir():
            unidades.append(Unidade(filho))
        elif nome_min.endswith(".zip") or nome_min.endswith(EXTENSOES_TAR):
            unidades.append(Unidade(filho))
    return unidades


# --------------------------------------------------------------------- ensaio

def amostra_deterministica(membros: list[tuple[str, int]]) -> list[str]:
    """Até 5 arquivos elegíveis, espaçados por igual na lista ordenada."""
    elegiveis = [rel for rel, tamanho in membros
                 if tamanho <= AMOSTRA_TETO_BYTES
                 and rel not in ("checksums.sha256", "arquivo.json")]
    if len(elegiveis) <= AMOSTRA_MAX:
        return elegiveis
    indices = sorted({round(i * (len(elegiveis) - 1) / (AMOSTRA_MAX - 1))
                      for i in range(AMOSTRA_MAX)})
    return [elegiveis[i] for i in indices]


def ensaiar(unidade: Unidade) -> dict:
    """Restaura uma amostra para pasta temporária, confere e apaga.

    Única escrita do programa: a pasta temporária do sistema, removida ao
    terminar mesmo em caso de erro. O relatório diz se ela sumiu de fato.
    """
    amostra = amostra_deterministica(unidade.membros)
    if not amostra:
        return {"feito": False, "ok": None, "arquivos": 0, "bytes": 0,
                "amostra": [], "apagado": True,
                "motivo": "nenhum arquivo elegível para a amostra "
                          f"(teto de {formatar_bytes(AMOSTRA_TETO_BYTES)} "
                          "por arquivo)"}
    detalhes = []
    pasta_temp = Path(tempfile.mkdtemp(prefix="ara439-ensaio-"))
    try:
        for rel in amostra:
            dados = unidade.ler(rel)
            destino = pasta_temp / rel
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(dados)
            hash_gravado = sha256_bytes(dados)
            hash_restaurado = sha256_arquivo(destino)
            detalhes.append({
                "caminho": rel,
                "bytes": len(dados),
                "sha256": hash_restaurado[:12],
                "ok": hash_restaurado == hash_gravado
                      and destino.stat().st_size == len(dados),
            })
    finally:
        shutil.rmtree(pasta_temp, ignore_errors=True)
    return {
        "feito": True,
        "ok": all(d["ok"] for d in detalhes),
        "arquivos": len(detalhes),
        "bytes": sum(d["bytes"] for d in detalhes),
        "amostra": detalhes,
        "apagado": not pasta_temp.exists(),
        "motivo": None,
    }


# -------------------------------------------------------------------- análise

def _config(pasta: Path) -> dict:
    manifesto = pasta / "arquivo.json"
    config = {"pastas_marcadas": [], "idade_maxima_dias": IDADE_MAXIMA_PADRAO}
    if manifesto.is_file():
        try:
            dados = json.loads(manifesto.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(f"arquivo.json ilegível: {exc}") from exc
        if not isinstance(dados, dict):
            raise ValueError("arquivo.json deve ser um objeto JSON")
        marcadas = dados.get("pastas_marcadas") or []
        if not isinstance(marcadas, list) or not all(
                isinstance(m, str) for m in marcadas):
            raise ValueError('"pastas_marcadas" deve ser uma lista de textos')
        config["pastas_marcadas"] = marcadas
        limite = dados.get("idade_maxima_dias")
        if limite is not None:
            if not isinstance(limite, (int, float)) or limite <= 0:
                raise ValueError('"idade_maxima_dias" deve ser positivo')
            config["idade_maxima_dias"] = limite
    return config


def _conferir_checksums(unidade: Unidade) -> dict:
    registrados = unidade.checksums_registrados()
    tamanhos = dict(unidade.membros)
    ok, divergentes, ausentes = 0, [], []
    for rel, esperado in sorted(registrados.items()):
        if rel == unidade.nome and unidade.tipo != "pasta":
            atual = sha256_arquivo(unidade.caminho)   # sidecar do arquivo
        elif rel in tamanhos:
            atual = unidade.sha256_membro(rel)
        else:
            ausentes.append(rel)
            continue
        if atual == esperado:
            ok += 1
        else:
            divergentes.append(rel)
    conteudo = {rel for rel in tamanhos
                if rel not in ("checksums.sha256", "arquivo.json")}
    return {
        "registrados": len(registrados),
        "conferidos": ok + len(divergentes),
        "ok": ok,
        "divergentes": divergentes,
        "ausentes": ausentes,
        "sem_registro": len(conteudo - set(registrados)),
    }


def _nota(idade: float, limite: float, checksums: dict,
          cobertura_pct: float | None, ensaio: dict) -> float:
    """Nota 0–100 do backup mais recente; componentes sem dado renormalizam."""
    partes: list[tuple[float, float]] = []  # (peso, fração 0–1)
    if idade <= limite:
        fracao_idade = 1.0
    else:
        fracao_idade = max(0.0, 1 - (idade - limite) / (2 * limite))
    partes.append((30, fracao_idade))
    if checksums["registrados"]:
        partes.append((30, checksums["ok"] / checksums["registrados"]))
    if cobertura_pct is not None:
        partes.append((20, cobertura_pct / 100))
    if ensaio["feito"]:
        partes.append((20, 1.0 if ensaio["ok"] else 0.0))
    peso_total = sum(p for p, _ in partes)
    return round(100 * sum(p * f for p, f in partes) / peso_total, 1)


def analisar(pasta: str | Path, agora: datetime | None = None,
             fazer_ensaio: bool = True, origem: str | None = None) -> dict:
    """Relatório completo da pasta de backups (somente leitura + ensaio)."""
    pasta = Path(pasta).expanduser()
    if not pasta.exists():
        raise FileNotFoundError(f"pasta de backups não encontrada: {pasta}")
    if not pasta.is_dir():
        raise NotADirectoryError(f"não é uma pasta: {pasta}")
    agora = agora or datetime.now()
    config = _config(pasta)
    marcadas: list[str] = config["pastas_marcadas"]
    limite = config["idade_maxima_dias"]

    backups = []
    unidades = descobrir_unidades(pasta)
    unidades.sort(key=lambda u: u.data()[0], reverse=True)
    for i, unidade in enumerate(unidades):
        data, fonte = unidade.data()
        idade = round((agora - data).total_seconds() / 86400, 1)
        topo = unidade.pastas_topo()
        if marcadas:
            presentes = [m for m in marcadas if m in topo]
            faltando = [m for m in marcadas if m not in topo]
            cobertura = {
                "marcadas": len(marcadas),
                "presentes": presentes,
                "faltando": faltando,
                "pct": round(100 * len(presentes) / len(marcadas), 1),
            }
        else:
            cobertura = None
        if i == 0 and fazer_ensaio:
            ensaio = ensaiar(unidade)
        elif i == 0:
            ensaio = {"feito": False, "ok": None, "arquivos": 0, "bytes": 0,
                      "amostra": [], "apagado": True,
                      "motivo": "ensaio desligado (--sem-ensaio)"}
        else:
            ensaio = {"feito": False, "ok": None, "arquivos": 0, "bytes": 0,
                      "amostra": [], "apagado": True,
                      "motivo": "ensaio feito no backup mais recente"}
        if idade <= limite:
            estado = "dentro do prazo"
        elif idade <= 2 * limite:
            estado = "atrasado"
        else:
            estado = "muito velho"
        backups.append({
            "nome": unidade.nome,
            "tipo": unidade.tipo,
            "data": data.strftime("%Y-%m-%d"),
            "fonte_data": fonte,
            "idade_dias": idade,
            "estado": estado,
            "arquivos": len(unidade.membros),
            "bytes": sum(t for _, t in unidade.membros),
            "pastas": topo,
            "ignorados": unidade.ignorados,
            "cobertura": cobertura,
            "checksums": _conferir_checksums(unidade),
            "ensaio": ensaio,
        })

    alertas: list[str] = []
    if not backups:
        resumo = {"backups": 0, "mais_recente": None, "idade_ultimo_dias": None,
                  "arquivos_total": 0, "bytes_total": 0,
                  "checksums_conferidos": 0, "checksums_ok": 0,
                  "checksums_divergentes": 0, "cobertura_ultimo_pct": None,
                  "ensaio_ok": None, "nota": 0.0, "veredito": "sem backup"}
        alertas.append("nenhum backup encontrado na pasta indicada")
    else:
        ultimo = backups[0]
        if ultimo["idade_dias"] > limite:
            alertas.append(
                f"último backup há {ultimo['idade_dias']:.1f}".replace(".", ",")
                + f" dias (prazo de {limite:g} dias)")
        for b in backups:
            for rel in b["checksums"]["divergentes"]:
                alertas.append(f"checksum divergente em {b['nome']}: {rel}")
            for rel in b["checksums"]["ausentes"]:
                alertas.append(f"arquivo do manifesto ausente em "
                               f"{b['nome']}: {rel}")
            if b["cobertura"] and b["cobertura"]["faltando"]:
                alertas.append(
                    f"{b['nome']} sem as pastas marcadas: "
                    + ", ".join(b["cobertura"]["faltando"]))
        if ultimo["checksums"]["sem_registro"]:
            alertas.append(
                f"{ultimo['checksums']['sem_registro']} arquivo(s) do backup "
                "mais recente sem checksum registrado")
        if not marcadas:
            alertas.append("sem arquivo.json: cobertura das pastas marcadas "
                           "não avaliada")
        if ultimo["ensaio"]["feito"] and not ultimo["ensaio"]["ok"]:
            alertas.append("ensaio de restauração falhou na amostra")
        nota = _nota(ultimo["idade_dias"], limite, ultimo["checksums"],
                     ultimo["cobertura"]["pct"] if ultimo["cobertura"]
                     else None, ultimo["ensaio"])
        if nota >= 90:
            veredito = "íntegro e recente"
        elif nota >= 70:
            veredito = "saudável, com ressalvas"
        elif nota >= 40:
            veredito = "atenção"
        else:
            veredito = "crítico"
        resumo = {
            "backups": len(backups),
            "mais_recente": ultimo["nome"],
            "idade_ultimo_dias": ultimo["idade_dias"],
            "arquivos_total": sum(b["arquivos"] for b in backups),
            "bytes_total": sum(b["bytes"] for b in backups),
            "checksums_conferidos": sum(b["checksums"]["conferidos"]
                                        for b in backups),
            "checksums_ok": sum(b["checksums"]["ok"] for b in backups),
            "checksums_divergentes": sum(
                len(b["checksums"]["divergentes"]) for b in backups),
            "cobertura_ultimo_pct": (ultimo["cobertura"]["pct"]
                                     if ultimo["cobertura"] else None),
            "ensaio_ok": ultimo["ensaio"]["ok"],
            "nota": nota,
            "veredito": veredito,
        }
    return {
        "nome": NOME,
        "slogan": SLOGAN,
        "origem": origem or str(pasta),
        "agora": agora.strftime("%Y-%m-%dT%H:%M:%S"),
        "idade_maxima_dias": limite,
        "pastas_marcadas": marcadas,
        "resumo": resumo,
        "alertas": alertas,
        "backups": backups,
    }


def escanear(caminho: str, agora: datetime | None = None,
             fazer_ensaio: bool = True) -> dict:
    return analisar(caminho, agora=agora, fazer_ensaio=fazer_ensaio)


# --------------------------------------------------------- exemplo embutido

AGORA_DEMO = datetime(2026, 12, 14, 12, 0, 0)


def _conteudo(rotulo: str, linhas: int = 12) -> bytes:
    return "".join(f"{rotulo} — linha {i + 1:02d} do arquivo de exemplo\n"
                   for i in range(linhas)).encode("utf-8")


def _snapshot(raiz: Path, nome: str, arquivos: dict[str, bytes],
              corromper: str | None = None) -> None:
    destino = raiz / nome
    linhas = []
    for rel, dados in sorted(arquivos.items()):
        p = destino / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        gravado = dados + b"ADULTERADO\n" if rel == corromper else dados
        p.write_bytes(gravado)
        linhas.append(f"{sha256_bytes(dados)}  {rel}")
    (destino / "checksums.sha256").write_text(
        "\n".join(linhas) + "\n", encoding="utf-8")


def _zip(raiz: Path, nome: str, arquivos: dict[str, bytes],
         data: datetime) -> None:
    linhas = [f"{sha256_bytes(d)}  {rel}"
              for rel, d in sorted(arquivos.items())]
    completo = dict(arquivos)
    completo["checksums.sha256"] = ("\n".join(linhas) + "\n").encode()
    caminho = raiz / nome
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, dados in sorted(completo.items()):
            info = zipfile.ZipInfo(rel, date_time=data.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, dados)
    (raiz / (nome + ".sha256")).write_text(
        f"{sha256_arquivo(caminho)}  {nome}\n", encoding="utf-8")


def _tar_gz(raiz: Path, nome: str, arquivos: dict[str, bytes],
            data: datetime) -> None:
    linhas = [f"{sha256_bytes(d)}  {rel}"
              for rel, d in sorted(arquivos.items())]
    completo = dict(arquivos)
    completo["checksums.sha256"] = ("\n".join(linhas) + "\n").encode()
    with tarfile.open(raiz / nome, "w:gz") as tf:
        for rel, dados in sorted(completo.items()):
            info = tarfile.TarInfo(rel)
            info.size = len(dados)
            info.mtime = int(data.timestamp())
            info.mode = 0o644
            tf.addfile(info, io.BytesIO(dados))


def gerar_exemplo(raiz: Path) -> None:
    """Monta a estante de exemplo (determinística) dentro de ``raiz``."""
    (raiz / "arquivo.json").write_text(json.dumps({
        "pastas_marcadas": ["documentos", "fotos", "projetos"],
        "idade_maxima_dias": 7,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    recentes = {
        "documentos/contrato.txt": _conteudo("contrato de locação", 18),
        "documentos/imposto-2026.txt": _conteudo("declaração 2026", 14),
        "fotos/aniversario.txt": _conteudo("foto do aniversário", 9),
        "fotos/praia.txt": _conteudo("foto da praia", 9),
        "projetos/ara439/notas.txt": _conteudo("notas do ARA 439", 16),
        "projetos/ara439/roteiro.txt": _conteudo("roteiro do ensaio", 11),
    }
    _snapshot(raiz, "backup-2026-12-13", recentes)
    # um arquivo a mais, sem checksum registrado (alerta honesto)
    extra = raiz / "backup-2026-12-13" / "documentos" / "rascunho.txt"
    extra.write_bytes(_conteudo("rascunho sem checksum", 4))

    _zip(raiz, "backup-2026-12-06.zip", {
        "documentos/contrato.txt": _conteudo("contrato de locação", 17),
        "fotos/praia.txt": _conteudo("foto da praia", 9),
    }, datetime(2026, 12, 6, 12, 0, 0))

    _snapshot(raiz, "backup-2026-11-22", {
        "documentos/contrato.txt": _conteudo("contrato de locação", 15),
        "fotos/praia.txt": _conteudo("foto da praia", 9),
        "projetos/ara439/notas.txt": _conteudo("notas do ARA 439", 10),
    }, corromper="fotos/praia.txt")

    _tar_gz(raiz, "backup-2026-11-08.tar.gz", {
        "documentos/contrato.txt": _conteudo("contrato de locação", 13),
    }, datetime(2026, 11, 8, 12, 0, 0))


def relatorio_demo(agora: datetime = AGORA_DEMO) -> dict:
    """Exemplo embutido: gerado em pasta temporária, analisado e apagado.

    ``agora`` é um parâmetro fixo por padrão, então datas relativas,
    idades, hashes e a nota são determinísticos entre execuções.
    """
    with tempfile.TemporaryDirectory(prefix="ara439-exemplo-") as tmp:
        gerar_exemplo(Path(tmp))
        return analisar(
            tmp, agora=agora,
            origem="exemplo embutido (gerado em pasta temporária e apagado)")


# ------------------------------------------------------------------- texto

def _dias(valor: float | None) -> str:
    if valor is None:
        return "—"
    texto = f"{valor:.1f}".replace(".", ",")
    return f"{texto} dia" if valor == 1 else f"{texto} dias"


def texto_relatorio(rel: dict) -> str:
    r = rel["resumo"]
    linhas = [
        f"{rel['nome']} — {rel['slogan']}",
        f"origem: {rel['origem']}",
        f"referência: {rel['agora']} · prazo do último backup: "
        f"{rel['idade_maxima_dias']:g} dias",
        "",
    ]
    if not rel["backups"]:
        linhas += ["Nenhum backup encontrado.", ""]
    else:
        cobertura = ("não avaliada" if r["cobertura_ultimo_pct"] is None
                     else f"{r['cobertura_ultimo_pct']:.1f}%".replace(".", ","))
        ensaio = {True: "restaurado em ensaio ✓", False: "ensaio FALHOU",
                  None: "ensaio não feito"}[r["ensaio_ok"]]
        linhas += [
            f"veredito: {r['veredito']} · nota {r['nota']:.1f}".replace(".", ",")
            + "/100 (do backup mais recente)",
            f"mais recente: {r['mais_recente']} · idade "
            f"{_dias(r['idade_ultimo_dias'])} · cobertura {cobertura} · "
            f"{ensaio}",
            f"estante: {r['backups']} backup(s) · {r['arquivos_total']} "
            f"arquivos · {formatar_bytes(r['bytes_total'])} · checksums "
            f"{r['checksums_ok']}/{r['checksums_conferidos']} conferidos"
            + (f" · {r['checksums_divergentes']} divergente(s)"
               if r["checksums_divergentes"] else ""),
            "",
        ]
        for b in rel["backups"]:
            c = b["checksums"]
            cob = ("cobertura não avaliada" if b["cobertura"] is None else
                   "cobertura " + f"{b['cobertura']['pct']:.1f}%"
                   .replace(".", ",")
                   + (f" (falta {', '.join(b['cobertura']['faltando'])})"
                      if b["cobertura"]["faltando"] else ""))
            linhas.append(
                f"  {b['data']}  {b['nome']}  [{b['tipo']}]  "
                f"{_dias(b['idade_dias'])} · {b['estado']}")
            linhas.append(
                f"      {b['arquivos']} arquivos · "
                f"{formatar_bytes(b['bytes'])} · {cob} · checksums "
                f"{c['ok']}/{c['registrados']} ok"
                + (f", {len(c['divergentes'])} divergente(s)"
                   if c["divergentes"] else "")
                + (f", {len(c['ausentes'])} ausente(s)" if c["ausentes"]
                   else "")
                + (f", {c['sem_registro']} sem registro"
                   if c["sem_registro"] else ""))
            e = b["ensaio"]
            if e["feito"]:
                linhas.append(
                    f"      ensaio: {e['arquivos']} arquivo(s) restaurado(s) "
                    f"({formatar_bytes(e['bytes'])}) · integridade "
                    f"{'ok' if e['ok'] else 'FALHOU'} · pasta temporária "
                    f"{'apagada' if e['apagado'] else 'NÃO apagada'}")
    if rel["alertas"]:
        linhas += ["", "alertas:"]
        linhas += [f"  · {a}" for a in rel["alertas"]]
    linhas.append("")
    return "\n".join(linhas)


__all__ = [
    "NOME", "SLOGAN", "HOST", "PORTA", "AGORA_DEMO", "Unidade",
    "analisar", "escanear", "relatorio_demo", "gerar_exemplo", "ensaiar",
    "amostra_deterministica", "analisar_checksums", "data_do_nome",
    "formatar_bytes", "sha256_bytes", "sha256_arquivo", "texto_relatorio",
    "descobrir_unidades",
]
