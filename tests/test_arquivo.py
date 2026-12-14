"""Testes do ARA 439 Arquivo (unittest, só biblioteca padrão)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import arquivo  # noqa: E402
from arquivo import (Unidade, analisar, analisar_checksums,  # noqa: E402
                     amostra_deterministica, data_do_nome, ensaiar,
                     formatar_bytes, gerar_exemplo, relatorio_demo,
                     sha256_bytes, texto_relatorio)
from cli import main as cli_main  # noqa: E402

AGORA = datetime(2026, 12, 14, 12, 0, 0)


def _snapshot(raiz: Path, nome: str, arquivos: dict[str, bytes],
              checksums: bool = True) -> Path:
    destino = raiz / nome
    linhas = []
    for rel, dados in sorted(arquivos.items()):
        p = destino / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(dados)
        linhas.append(f"{hashlib.sha256(dados).hexdigest()}  {rel}")
    if checksums:
        (destino / "checksums.sha256").write_text(
            "\n".join(linhas) + "\n", encoding="utf-8")
    return destino


class TestDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rel = relatorio_demo()

    def test_valores_ancora(self):
        r = self.rel["resumo"]
        self.assertEqual(r["backups"], 4)
        self.assertEqual(r["mais_recente"], "backup-2026-12-13")
        self.assertEqual(r["idade_ultimo_dias"], 1.0)
        self.assertEqual(r["cobertura_ultimo_pct"], 100.0)
        self.assertEqual(r["checksums_conferidos"], 13)
        self.assertEqual(r["checksums_ok"], 12)
        self.assertEqual(r["checksums_divergentes"], 1)
        self.assertEqual(r["nota"], 100.0)
        self.assertEqual(r["veredito"], "íntegro e recente")
        self.assertTrue(r["ensaio_ok"])

    def test_idades_e_coberturas(self):
        self.assertEqual([b["idade_dias"] for b in self.rel["backups"]],
                         [1.0, 8.0, 22.0, 36.0])
        self.assertEqual([b["cobertura"]["pct"] for b in self.rel["backups"]],
                         [100.0, 66.7, 100.0, 33.3])
        self.assertEqual([b["tipo"] for b in self.rel["backups"]],
                         ["pasta", "zip", "pasta", "tar"])

    def test_ensaio_da_demo(self):
        ensaio = self.rel["backups"][0]["ensaio"]
        self.assertTrue(ensaio["feito"])
        self.assertTrue(ensaio["ok"])
        self.assertTrue(ensaio["apagado"])
        self.assertEqual(ensaio["arquivos"], 5)
        self.assertTrue(all(a["ok"] for a in ensaio["amostra"]))

    def test_alertas_da_demo(self):
        texto = "\n".join(self.rel["alertas"])
        self.assertIn("checksum divergente em backup-2026-11-22: "
                      "fotos/praia.txt", texto)
        self.assertIn("sem as pastas marcadas: projetos", texto)
        self.assertIn("1 arquivo(s) do backup mais recente sem checksum",
                      texto)

    def test_deterministico(self):
        self.assertEqual(relatorio_demo(), relatorio_demo())

    def test_agora_e_parametro(self):
        rel = relatorio_demo(agora=datetime(2026, 12, 21, 12, 0, 0))
        self.assertEqual(rel["resumo"]["idade_ultimo_dias"], 8.0)
        self.assertLess(rel["resumo"]["nota"], 100.0)

    def test_texto_do_relatorio(self):
        texto = texto_relatorio(self.rel)
        self.assertIn("Backup que nunca restaurou é esperança", texto)
        self.assertIn("restaurado em ensaio", texto)
        self.assertIn("pasta temporária apagada", texto)


class TestNucleo(unittest.TestCase):
    def test_data_do_nome(self):
        self.assertEqual(data_do_nome("backup-2026-12-13"),
                         datetime(2026, 12, 13, 12, 0, 0))
        self.assertIsNone(data_do_nome("backup-sem-data"))
        self.assertIsNone(data_do_nome("backup-2026-13-40"))

    def test_analisar_checksums(self):
        h = "a" * 64
        texto = f"# comentário\n{h}  documentos/a.txt\n{h} *fotos/b.txt\nlixo\n"
        self.assertEqual(analisar_checksums(texto),
                         {"documentos/a.txt": h, "fotos/b.txt": h})

    def test_formatar_bytes(self):
        self.assertEqual(formatar_bytes(512), "512 B")
        self.assertEqual(formatar_bytes(1536), "1,5 KiB")
        self.assertEqual(formatar_bytes(3 * 1024 * 1024), "3,0 MiB")

    def test_amostra_deterministica(self):
        membros = [(f"pasta/{i:02d}.txt", 10) for i in range(9)]
        amostra = amostra_deterministica(membros)
        self.assertEqual(len(amostra), 5)
        self.assertEqual(amostra[0], "pasta/00.txt")
        self.assertEqual(amostra[-1], "pasta/08.txt")
        self.assertEqual(amostra, amostra_deterministica(membros))

    def test_amostra_ignora_grandes_e_manifesto(self):
        membros = [("checksums.sha256", 10), ("grande.bin", 99 * 1024 * 1024),
                   ("pequeno.txt", 5)]
        self.assertEqual(amostra_deterministica(membros), ["pequeno.txt"])


class TestScan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_snapshot_com_manifesto(self):
        (self.raiz / "arquivo.json").write_text(json.dumps(
            {"pastas_marcadas": ["documentos", "fotos"],
             "idade_maxima_dias": 7}))
        _snapshot(self.raiz, "backup-2026-12-13",
                  {"documentos/a.txt": b"alfa", "fotos/b.txt": b"beta"})
        rel = analisar(self.raiz, agora=AGORA)
        b = rel["backups"][0]
        self.assertEqual(b["cobertura"]["pct"], 100.0)
        self.assertEqual(b["checksums"]["ok"], 2)
        self.assertTrue(b["ensaio"]["ok"])
        self.assertTrue(b["ensaio"]["apagado"])

    def test_sem_manifesto_cobertura_nao_avaliada(self):
        _snapshot(self.raiz, "backup-2026-12-13", {"a.txt": b"x"})
        rel = analisar(self.raiz, agora=AGORA)
        self.assertIsNone(rel["backups"][0]["cobertura"])
        self.assertIsNone(rel["resumo"]["cobertura_ultimo_pct"])
        self.assertTrue(any("não avaliada" in a for a in rel["alertas"]))

    def test_checksum_divergente_e_ausente(self):
        destino = _snapshot(self.raiz, "backup-2026-12-13",
                            {"a.txt": b"original", "b.txt": b"some"})
        (destino / "a.txt").write_bytes(b"adulterado")
        (destino / "b.txt").unlink()
        rel = analisar(self.raiz, agora=AGORA)
        c = rel["backups"][0]["checksums"]
        self.assertEqual(c["divergentes"], ["a.txt"])
        self.assertEqual(c["ausentes"], ["b.txt"])
        self.assertEqual(c["ok"], 0)

    def test_zip_com_sidecar_e_tar(self):
        caminho_zip = self.raiz / "backup-2026-12-13.zip"
        with zipfile.ZipFile(caminho_zip, "w") as zf:
            zf.writestr("documentos/a.txt", b"alfa")
            zf.writestr("checksums.sha256",
                        f"{sha256_bytes(b'alfa')}  documentos/a.txt\n")
        (self.raiz / "backup-2026-12-13.zip.sha256").write_text(
            f"{arquivo.sha256_arquivo(caminho_zip)}  "
            "backup-2026-12-13.zip\n")
        with tarfile.open(self.raiz / "backup-2026-12-01.tar.gz", "w:gz") as tf:
            dados = b"gama"
            info = tarfile.TarInfo("documentos/c.txt")
            info.size = len(dados)
            tf.addfile(info, io.BytesIO(dados))
        rel = analisar(self.raiz, agora=AGORA)
        self.assertEqual([b["tipo"] for b in rel["backups"]], ["zip", "tar"])
        self.assertEqual(rel["backups"][0]["checksums"]["ok"], 2)
        self.assertTrue(rel["backups"][0]["ensaio"]["ok"])

    def test_ensaio_zip_e_tar_direto(self):
        caminho_zip = self.raiz / "backup-2026-12-13.zip"
        with zipfile.ZipFile(caminho_zip, "w") as zf:
            zf.writestr("pasta/a.txt", b"conteudo")
        ensaio = ensaiar(Unidade(caminho_zip))
        self.assertTrue(ensaio["ok"])
        self.assertTrue(ensaio["apagado"])
        self.assertEqual(ensaio["amostra"][0]["sha256"],
                         sha256_bytes(b"conteudo")[:12])

    def test_membro_inseguro_recusado(self):
        caminho_zip = self.raiz / "backup-2026-12-13.zip"
        with zipfile.ZipFile(caminho_zip, "w") as zf:
            zf.writestr("../fuga.txt", b"fuga")
            zf.writestr("ok.txt", b"ok")
        unidade = Unidade(caminho_zip)
        self.assertEqual(unidade.ignorados, 1)
        self.assertEqual([m for m, _ in unidade.membros], ["ok.txt"])
        self.assertFalse((self.raiz / "fuga.txt").exists())

    def test_sem_ensaio(self):
        _snapshot(self.raiz, "backup-2026-12-13", {"a.txt": b"x"})
        rel = analisar(self.raiz, agora=AGORA, fazer_ensaio=False)
        ensaio = rel["backups"][0]["ensaio"]
        self.assertFalse(ensaio["feito"])
        self.assertIn("--sem-ensaio", ensaio["motivo"])

    def test_pasta_vazia(self):
        rel = analisar(self.raiz, agora=AGORA)
        self.assertEqual(rel["resumo"]["backups"], 0)
        self.assertEqual(rel["resumo"]["veredito"], "sem backup")
        self.assertEqual(rel["resumo"]["nota"], 0.0)

    def test_pasta_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            analisar(self.raiz / "nao-existe", agora=AGORA)

    def test_arquivo_json_ilegivel(self):
        (self.raiz / "arquivo.json").write_text("{quebrado")
        _snapshot(self.raiz, "backup-2026-12-13", {"a.txt": b"x"})
        with self.assertRaises(ValueError):
            analisar(self.raiz, agora=AGORA)

    def test_data_pelo_mtime(self):
        destino = _snapshot(self.raiz, "snapshot-antigo", {"a.txt": b"x"})
        quando = datetime(2026, 12, 10, 12, 0, 0).timestamp()
        os.utime(destino, (quando, quando))
        rel = analisar(self.raiz, agora=AGORA)
        self.assertEqual(rel["backups"][0]["fonte_data"], "mtime")
        self.assertEqual(rel["backups"][0]["idade_dias"], 4.0)

    def test_link_simbolico_nao_seguido(self):
        destino = _snapshot(self.raiz, "backup-2026-12-13", {"a.txt": b"x"})
        try:
            (destino / "atalho.txt").symlink_to(destino / "a.txt")
        except OSError:
            self.skipTest("sem permissão para symlink")
        rel = analisar(self.raiz, agora=AGORA)
        self.assertEqual(rel["backups"][0]["ignorados"], 1)

    def test_exemplo_gerado_confere_com_demo(self):
        gerar_exemplo(self.raiz)
        rel = analisar(self.raiz, agora=AGORA, origem="teste")
        demo = relatorio_demo()
        self.assertEqual(rel["resumo"], demo["resumo"])
        self.assertEqual(rel["backups"], demo["backups"])


class TestCliEGrafico(unittest.TestCase):
    def test_cli_demo_e_help(self):
        self.assertEqual(cli_main(["demo"]), 0)
        self.assertEqual(cli_main(["demo", "--json"]), 0)
        self.assertEqual(cli_main(["help"]), 0)

    def test_cli_scan_e_erros(self):
        with tempfile.TemporaryDirectory() as tmp:
            _snapshot(Path(tmp), "backup-2026-12-13", {"a.txt": b"x"})
            self.assertEqual(
                cli_main(["scan", tmp, "--agora", "2026-12-14T12:00:00"]), 0)
            self.assertEqual(cli_main(["scan", tmp, "--json"]), 0)
            self.assertEqual(cli_main(["scan"]), 2)
            self.assertEqual(cli_main(["scan", tmp, "--agora", "ontem"]), 2)
            self.assertEqual(
                cli_main(["scan", str(Path(tmp) / "nada")]), 1)
        self.assertEqual(cli_main(["comando-que-nao-existe"]), 2)

    def test_grafico_byte_a_byte(self):
        from grafico import gerar_svg
        esperado = (RAIZ / "assets" / "grafico.svg").read_text(
            encoding="utf-8")
        self.assertEqual(gerar_svg(), esperado)
        self.assertIn("RESTAURADO EM ENSAIO", esperado)
        self.assertIn("13/12/2026", esperado)


class TestApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from web import criar_servidor
        cls.servidor = criar_servidor(porta=0)
        cls.porta = cls.servidor.server_address[1]
        cls.fio = threading.Thread(target=cls.servidor.serve_forever,
                                   daemon=True)
        cls.fio.start()
        cls.tmp = tempfile.TemporaryDirectory()
        _snapshot(Path(cls.tmp.name), "backup-2026-12-13", {"a.txt": b"x"})

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()
        cls.tmp.cleanup()

    def _pedir(self, rota, metodo="GET", corpo=None):
        dados = None
        cabecalhos = {}
        if corpo is not None:
            dados = corpo if isinstance(corpo, bytes) else \
                json.dumps(corpo).encode()
            cabecalhos["Content-Type"] = "application/json"
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}{rota}", data=dados,
            headers=cabecalhos, method=metodo)
        try:
            with urllib.request.urlopen(pedido, timeout=10) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    def test_pagina_e_saude(self):
        codigo, corpo = self._pedir("/")
        self.assertEqual(codigo, 200)
        self.assertIn("ARA 439", corpo)
        self.assertIn("RESTAURADO EM ENSAIO", corpo)
        codigo, corpo = self._pedir("/api/saude")
        self.assertEqual(codigo, 200)
        self.assertEqual(json.loads(corpo)["porta"], 4390)

    def test_exemplo(self):
        codigo, corpo = self._pedir("/api/exemplo")
        self.assertEqual(codigo, 200)
        self.assertEqual(json.loads(corpo)["resumo"]["nota"], 100.0)

    def test_analisar_ok(self):
        codigo, corpo = self._pedir("/api/analisar", "POST",
                                    {"caminho": self.tmp.name})
        self.assertEqual(codigo, 200)
        self.assertEqual(json.loads(corpo)["resumo"]["backups"], 1)

    def test_400(self):
        self.assertEqual(self._pedir("/api/analisar", "POST", {})[0], 400)
        self.assertEqual(
            self._pedir("/api/analisar", "POST", b"{quebrado")[0], 400)
        with tempfile.TemporaryDirectory() as vazio:
            self.assertEqual(self._pedir(
                "/api/analisar", "POST", {"caminho": vazio})[0], 400)

    def test_404(self):
        self.assertEqual(self._pedir("/nada")[0], 404)
        self.assertEqual(self._pedir(
            "/api/analisar", "POST",
            {"caminho": "/pasta/que/nao/existe-439"})[0], 404)

    def test_405(self):
        self.assertEqual(self._pedir("/api/analisar")[0], 405)
        self.assertEqual(self._pedir("/api/exemplo", "POST", {})[0], 405)
        self.assertEqual(self._pedir("/", "PUT", {})[0], 405)


if __name__ == "__main__":
    unittest.main()
