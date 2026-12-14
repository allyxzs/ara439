"""Estante web local do ARA 439 Arquivo — só 127.0.0.1, sem rede externa.

Objeto único: a estante de fitas de backup da sala de arquivo — montantes
de aço furados, prateleiras com cartuchos de lombada colorida e etiqueta
de papel com a data escrita à mão, a fita mais recente puxada para fora
com faixa vermelha, o carimbo RESTAURADO EM ENSAIO e, montado no
montante, o termômetro de idade do último backup com a marca do prazo.
Ao lado, a ficha de arquivo pautada com a leitura da fita selecionada:
cobertura das pastas marcadas, checksums e a amostra do ensaio.
API JSON 200/400/404/405.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from arquivo import HOST, NOME, PORTA, SLOGAN, escanear, relatorio_demo

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 439 Arquivo — estante de fitas de backup</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh; padding: 26px 16px 34px; color: #ece3cb;
    font-family: Georgia, "Times New Roman", serif;
    /* parede da sala de arquivo: verde-acinzentado, rodapé escuro, vinheta */
    background:
      radial-gradient(ellipse 95% 70% at 50% 26%, transparent 50%, rgba(0,0,0,.62) 100%),
      repeating-linear-gradient(0deg, rgba(255,255,255,.018) 0 2px, transparent 2px 6px),
      linear-gradient(180deg, #565a4e 0%, #4c4f47 68%, #3a3d35 68.2%, #2e302a 100%);
  }
  .sala { max-width: 1180px; margin: 0 auto; display: grid;
    grid-template-columns: minmax(0, 1.66fr) minmax(300px, 1fr);
    gap: 26px; align-items: start; }
  @media (max-width: 920px) { .sala { grid-template-columns: 1fr; } }

  /* ============ a estante de aço ============ */
  .estante { position: relative; padding: 18px 54px 8px 30px;
    background: linear-gradient(180deg, #454f47, #39423c 60%, #313a34);
    box-shadow: 0 30px 60px rgba(0,0,0,.6), inset 0 2px 0 rgba(255,255,255,.14),
      inset 0 -14px 26px rgba(0,0,0,.45); }
  /* montantes furados */
  .montante { position: absolute; top: -8px; bottom: -8px; width: 16px;
    background:
      radial-gradient(circle at 50% 22px, #20261f 3px, transparent 3.6px),
      linear-gradient(90deg, #6a7a6e, #55635a 55%, #414e45);
    background-size: 100% 42px, 100% 100%;
    box-shadow: 2px 0 6px rgba(0,0,0,.45); }
  .montante.esq { left: 6px; } .montante.dir { right: 6px; }

  .letreiro { text-align: center; margin: 2px 0 4px; }
  .letreiro h1 { margin: 0; font-size: 22px; font-weight: normal;
    letter-spacing: 6px; color: #e9dfc2;
    text-shadow: 0 1px 0 rgba(0,0,0,.6); }
  .letreiro p { margin: 3px 0 0; font-style: italic; font-size: 14px;
    color: #c9bc93; }
  .leitura { text-align: center; font-family: "Courier New", monospace;
    font-size: 12.5px; color: #b7c2ae; margin: 8px 0 2px; min-height: 17px; }

  /* prateleiras e fitas */
  .prateleira { margin-top: 26px; }
  .fileira { display: flex; gap: 20px; align-items: flex-end;
    padding: 0 14px; min-height: 196px; }
  .tabua { height: 13px; margin-top: 0;
    background: linear-gradient(180deg, #68786b, #4c5a4f 55%, #39443c);
    box-shadow: 0 10px 16px rgba(0,0,0,.55), inset 0 1.5px 0 rgba(255,255,255,.25); }
  .fita { position: relative; flex: 0 0 104px; height: 188px; border: none;
    cursor: pointer; padding: 0; border-radius: 5px 5px 3px 3px;
    font-family: inherit; color: #f2e8cf;
    box-shadow: 5px 6px 14px rgba(0,0,0,.5), inset 13px 0 0 rgba(0,0,0,.30),
      inset -9px 0 0 rgba(255,255,255,.09), inset 0 3px 0 rgba(255,255,255,.16);
    transition: transform .35s cubic-bezier(.3,1.3,.4,1); }
  .fita:hover { transform: translateY(-7px); }
  .fita.ativa { outline: 2.5px solid #e9dfc2; outline-offset: 3px; }
  .fita.recente { transform: translateY(-17px);
    box-shadow: 8px 16px 24px rgba(0,0,0,.62), inset 13px 0 0 rgba(0,0,0,.30),
      inset -9px 0 0 rgba(255,255,255,.09), inset 0 3px 0 rgba(255,255,255,.16); }
  .fita.recente:hover { transform: translateY(-22px); }
  .etiqueta { position: absolute; left: 17px; right: 9px; top: 24px;
    padding: 7px 4px 8px; color: #2e4a7a; border-radius: 2px;
    background:
      repeating-linear-gradient(0deg, transparent 0 21px, rgba(150,130,85,.5) 21px 22px),
      linear-gradient(175deg, #f7efda, #efe3c2);
    box-shadow: 0 2px 5px rgba(0,0,0,.4); }
  .etiqueta .data { display: block; font-size: 16.5px; line-height: 22px;
    font-family: "Segoe Script", "Bradley Hand", "Comic Sans MS", cursive; }
  .etiqueta .tipo { display: block; font-size: 13.5px; line-height: 22px;
    font-family: "Segoe Script", "Bradley Hand", "Comic Sans MS", cursive; }
  .faixa { position: absolute; left: 13px; right: 0; top: 112px;
    background: #9c3a2b; color: #f2e8cf; font-size: 9.5px; letter-spacing: 1.6px;
    padding: 3.5px 0; font-family: "Courier New", monospace;
    box-shadow: 0 2px 5px rgba(0,0,0,.45); }
  .idade-lombada { position: absolute; left: 13px; right: 0; bottom: 11px;
    font-family: "Courier New", monospace; font-size: 13px; color: #f2e8cf; }
  .lugar-vazio { flex: 0 0 104px; height: 188px; border-radius: 5px;
    border: 2px dashed rgba(233,223,194,.20);
    background: rgba(0,0,0,.14); position: relative; }
  .lugar-vazio span { position: absolute; inset: auto 0 14px; text-align: center;
    font-family: "Courier New", monospace; font-size: 10.5px;
    color: rgba(233,223,194,.38); letter-spacing: 1px; }

  /* carimbo do ensaio sobre a prateleira */
  .carimbo-ensaio { position: absolute; right: 74px; top: 118px; z-index: 3;
    padding: 5px 14px; border: 3px solid #b04a38; border-radius: 5px;
    color: #c05a46; font-family: "Courier New", monospace; font-weight: bold;
    font-size: 15px; letter-spacing: 2px; transform: rotate(-7deg);
    opacity: .92; pointer-events: none; display: none;
    text-shadow: 0 0 1px rgba(176,74,56,.6); }

  /* termômetro de idade montado no montante direito */
  .termometro { position: absolute; right: -6px; top: 150px; width: 74px;
    text-align: center; transform: translateX(38%); z-index: 2; }
  @media (max-width: 920px) { .termometro { transform: none; right: 8px; } }
  .termometro .rotulo { font-family: "Courier New", monospace; font-size: 9.5px;
    letter-spacing: 1.6px; color: #c9bc93; line-height: 1.5; margin-bottom: 6px; }
  .tubo { position: relative; width: 26px; height: 250px; margin: 0 auto;
    border-radius: 13px; border: 2px solid #232a24; overflow: visible;
    background: linear-gradient(90deg, #cfc7ab, #e9e2cc 45%, #d8d0b4);
    box-shadow: inset 0 0 8px rgba(90,75,40,.35), 3px 5px 12px rgba(0,0,0,.5); }
  .coluna { position: absolute; left: 5px; right: 5px; bottom: 4px;
    border-radius: 8px; background: #7a9a5b; height: 10%;
    transition: height .9s cubic-bezier(.3,1.2,.4,1); }
  .coluna.vencida { background: #b04a38; }
  .marca-prazo { position: absolute; left: -9px; right: -9px; height: 2.5px;
    background: #b04a38; }
  .marca-prazo span { position: absolute; right: -4px; top: -17px;
    font-family: "Courier New", monospace; font-size: 10px; color: #e0a294;
    white-space: nowrap; }
  .bulbo { width: 46px; height: 46px; margin: -8px auto 0; border-radius: 50%;
    border: 2px solid #232a24; position: relative; z-index: 1;
    background: radial-gradient(circle at 38% 34%, #a9c184, #7a9a5b 62%, #5c7a42);
    box-shadow: 3px 6px 14px rgba(0,0,0,.5); }
  .bulbo.vencido { background: radial-gradient(circle at 38% 34%, #cf7a66, #b04a38 62%, #86301f); }
  .termometro .valor { font-family: "Courier New", monospace; font-size: 13px;
    color: #ece3cb; margin-top: 7px; }

  /* comandos: plaqueta esmaltada parafusada na base da estante */
  .comandos { margin: 20px 8px 14px; padding: 13px 16px; border-radius: 4px;
    background: linear-gradient(180deg, #e6ddc4, #d5c9a4);
    box-shadow: inset 0 1px 0 #fff8e2, 0 4px 12px rgba(0,0,0,.45);
    color: #33302a; position: relative; }
  .comandos label { font-size: 11.5px; letter-spacing: 2px;
    text-transform: uppercase; font-family: "Courier New", monospace; }
  .linha-cmd { display: flex; gap: 9px; margin-top: 7px; flex-wrap: wrap;
    align-items: center; }
  .linha-cmd input[type="text"] { flex: 1 1 230px; padding: 9px 11px;
    border-radius: 3px; border: 1.5px solid #8a7a52; background: #fbf5e2;
    color: #2b2118; font-family: "Courier New", monospace; font-size: 13.5px; }
  .linha-cmd button { padding: 9px 16px; border-radius: 3px; cursor: pointer;
    border: 1.5px solid #2c332d; color: #f2e8cf; letter-spacing: 1px;
    font-family: Georgia, serif; font-size: 14px;
    background: linear-gradient(180deg, #4c5a4f, #39443c);
    box-shadow: 0 3px 0 #20261f, 0 6px 12px rgba(0,0,0,.4); }
  .linha-cmd button:active { transform: translateY(2px); box-shadow: 0 1px 0 #20261f; }
  .linha-cmd button.claro { color: #33302a;
    background: linear-gradient(180deg, #f2e8cf, #d5c9a4); }
  .ensaio-opcao { font-family: "Courier New", monospace; font-size: 12px;
    display: flex; gap: 6px; align-items: center; cursor: pointer; }
  .comandos .nota { margin: 8px 0 0; font-size: 12.5px; font-style: italic; }
  .erro { display: none; margin-top: 10px; padding: 9px 12px; border-radius: 3px;
    background: #f3d9cf; border: 1.5px solid #9c3a2b; color: #6e2010;
    font-family: "Courier New", monospace; font-size: 13px; }

  /* ============ ficha de arquivo pautada ============ */
  .ficha { position: relative; padding: 26px 24px 22px 40px; color: #2b2118;
    border-radius: 2px; transform: rotate(.45deg);
    font-family: "Courier New", monospace;
    background:
      linear-gradient(90deg, transparent 29px, rgba(176,74,56,.55) 29px 30.5px, transparent 30.5px),
      repeating-linear-gradient(0deg, transparent 0 25px, rgba(110,130,150,.28) 25px 26px),
      linear-gradient(178deg, #f8f0da, #f0e3c2 75%, #e9d8b2);
    box-shadow: 0 22px 44px rgba(0,0,0,.6), inset 0 0 55px rgba(150,110,55,.25); }
  .ficha::before, .ficha::after { content: ""; position: absolute; left: 9px;
    width: 13px; height: 13px; border-radius: 50%;
    background: #4c4f47; box-shadow: inset 0 2px 4px rgba(0,0,0,.7); }
  .ficha::before { top: 64px; } .ficha::after { bottom: 64px; }
  .ficha h2 { margin: 0; font-size: 15.5px; letter-spacing: 2.5px;
    text-align: center; text-transform: uppercase;
    border-bottom: 3px double #8a6d3b; padding-bottom: 9px; }
  .ficha .cabecalho { font-size: 12.5px; line-height: 1.75; margin: 10px 0 2px;
    color: #4d3d24; word-break: break-all; }
  .carimbo { display: inline-block; margin: 9px 0 3px; padding: 3px 12px;
    border: 2.5px solid #3d6b4c; border-radius: 4px; color: #3d6b4c;
    font-size: 14px; font-weight: bold; letter-spacing: 2px;
    text-transform: uppercase; transform: rotate(-2.2deg); opacity: .92; }
  .carimbo.ruim { border-color: #9c3a2b; color: #9c3a2b; }
  .carimbo.meio { border-color: #a06a1e; color: #a06a1e; }
  .secao { margin-top: 15px; font-size: 12.5px; line-height: 1.8;
    color: #3d2f1a; }
  .secao b.titulo { text-transform: uppercase; letter-spacing: 1.5px;
    font-size: 11.5px; color: #6d5527; }
  .marcada-ok { color: #3d6b4c; font-weight: bold; }
  .marcada-falta { color: #9c3a2b; font-weight: bold; }
  .amostra { font-size: 11.5px; word-break: break-all; }
  .alertas { margin-top: 15px; padding-top: 11px; font-size: 12px;
    line-height: 1.7; border-top: 3px double #8a6d3b; color: #6e2010; }
  .rodape { max-width: 1180px; margin: 20px auto 0; text-align: center;
    font-family: "Courier New", monospace; font-size: 12px; color: #a9b39b; }
</style>
</head>
<body>
<div class="sala">
  <section class="estante" aria-label="Estante de fitas de backup">
    <span class="montante esq"></span><span class="montante dir"></span>
    <div class="letreiro">
      <h1>ARA 439 · ARQUIVO</h1>
      <p>__SLOGAN__</p>
    </div>
    <div class="leitura" id="leitura">abrindo a sala de arquivo…</div>
    <div class="carimbo-ensaio" id="carimbo-ensaio">RESTAURADO EM ENSAIO</div>
    <div id="prateleiras"></div>
    <div class="termometro" aria-label="Termômetro de idade do último backup">
      <div class="rotulo">IDADE DO<br>ÚLTIMO BACKUP</div>
      <div class="tubo">
        <div class="coluna" id="coluna"></div>
        <div class="marca-prazo" id="marca-prazo"><span id="texto-prazo"></span></div>
      </div>
      <div class="bulbo" id="bulbo"></div>
      <div class="valor" id="valor-idade">—</div>
    </div>
    <div class="comandos">
      <label for="caminho">Pasta de backups nesta máquina</label>
      <div class="linha-cmd">
        <input type="text" id="caminho" placeholder="/home/voce/backups"
               autocomplete="off" spellcheck="false">
        <button id="conferir">Conferir estante</button>
        <button id="exemplo" class="claro">Exemplo</button>
        <label class="ensaio-opcao">
          <input type="checkbox" id="ensaio" checked> ensaio de restauração
        </label>
      </div>
      <p class="nota">100% local: a leitura é somente leitura, exceto o ensaio —
      amostra restaurada numa pasta temporária, conferida e apagada.</p>
      <div class="erro" id="erro" role="alert"></div>
    </div>
  </section>

  <aside class="ficha" aria-label="Ficha de arquivo">
    <h2>Ficha de arquivo</h2>
    <div class="cabecalho" id="cabecalho">—</div>
    <div id="selo"></div>
    <div class="secao" id="detalhe">Selecione uma fita na estante.</div>
    <div class="alertas" id="alertas"></div>
  </aside>
</div>
<p class="rodape">ARA 439 Arquivo · estante em http://__HOST__:__PORTA__ ·
  só nesta máquina · nenhum backup sai daqui</p>

<script>
const $ = id => document.getElementById(id);
const CORES = ["#8a6d3b", "#6e3b34", "#3f5a54", "#5a4a6e", "#74604a", "#44586e"];
let relatorio = null;

function esc(s) {
  return String(s).replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function num(v, casas = 1) {
  return v === null || v === undefined ? "—" : v.toFixed(casas).replace(".", ",");
}
function bytes(n) {
  const u = ["B", "KiB", "MiB", "GiB", "TiB"];
  let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (i === 0 ? n : num(n)) + " " + u[i];
}
function dataBR(iso) {
  const [a, m, d] = iso.split("-");
  return d + "/" + m + "/" + a;
}

function mostrar(rel) {
  relatorio = rel;
  const r = rel.resumo;
  $("leitura").textContent =
    r.backups + " backup(s) na estante · checksums " + r.checksums_ok + "/" +
    r.checksums_conferidos + " conferidos · nota " + num(r.nota) + "/100 · " +
    r.veredito;
  $("cabecalho").innerHTML =
    "origem: " + esc(rel.origem) + "<br>referência: " + esc(rel.agora) +
    " · prazo: " + rel.idade_maxima_dias + " dias" +
    (rel.pastas_marcadas.length
      ? "<br>pastas marcadas: " + esc(rel.pastas_marcadas.join(", "))
      : "<br>sem pastas marcadas (arquivo.json ausente)");

  // termômetro
  const idade = r.idade_ultimo_dias || 0;
  const limite = rel.idade_maxima_dias;
  const teto = Math.max(limite * 2, idade * 1.15, 1);
  const vencida = idade > limite;
  $("coluna").style.height = Math.min(idade / teto, 1) * 96 + "%";
  $("coluna").classList.toggle("vencida", vencida);
  $("bulbo").classList.toggle("vencido", vencida);
  $("marca-prazo").style.bottom = (limite / teto) * 96 + 2 + "%";
  $("texto-prazo").textContent = "prazo " + limite + " d";
  $("valor-idade").textContent = num(idade) + (idade === 1 ? " dia" : " dias");
  $("carimbo-ensaio").style.display = r.ensaio_ok ? "block" : "none";

  // prateleiras de 4 fitas, lugares vazios até completar a fileira
  const alvo = $("prateleiras");
  alvo.innerHTML = "";
  for (let i = 0; i < rel.backups.length; i += 4) {
    const prat = document.createElement("div");
    prat.className = "prateleira";
    const fileira = document.createElement("div");
    fileira.className = "fileira";
    rel.backups.slice(i, i + 4).forEach((b, j) => {
      const indice = i + j;
      const fita = document.createElement("button");
      fita.className = "fita" + (indice === 0 ? " recente" : "");
      fita.style.background =
        "linear-gradient(180deg, " + CORES[indice % CORES.length] +
        ", " + CORES[indice % CORES.length] + " 70%, rgba(0,0,0,.35))";
      fita.title = b.nome;
      fita.innerHTML =
        '<span class="etiqueta"><span class="data">' + dataBR(b.data) +
        '</span><span class="tipo">' + esc(b.tipo) + " · " + b.arquivos +
        ' arq.</span></span>' +
        (indice === 0 ? '<span class="faixa">MAIS RECENTE</span>' : "") +
        '<span class="idade-lombada">' + num(b.idade_dias, 0) + " d</span>";
      fita.addEventListener("click", () => selecionar(indice));
      fileira.appendChild(fita);
    });
    for (let v = rel.backups.slice(i, i + 4).length; v < 4; v++) {
      const vazio = document.createElement("div");
      vazio.className = "lugar-vazio";
      vazio.innerHTML = "<span>lugar vazio</span>";
      fileira.appendChild(vazio);
    }
    prat.appendChild(fileira);
    const tabua = document.createElement("div");
    tabua.className = "tabua";
    prat.appendChild(tabua);
    alvo.appendChild(prat);
  }

  $("alertas").innerHTML = rel.alertas.length
    ? "<b>ALERTAS</b><br>" + rel.alertas.map(a => "· " + esc(a)).join("<br>")
    : "sem alertas — a estante está em ordem.";
  selecionar(0);
}

function selecionar(i) {
  if (!relatorio || !relatorio.backups.length) return;
  const b = relatorio.backups[i];
  document.querySelectorAll(".fita").forEach((f, j) =>
    f.classList.toggle("ativa", j === i));
  const selo = $("selo");
  if (b.ensaio.feito && b.ensaio.ok) {
    selo.innerHTML = '<span class="carimbo">Restaurado em ensaio</span>';
  } else if (b.ensaio.feito) {
    selo.innerHTML = '<span class="carimbo ruim">Ensaio falhou</span>';
  } else if (b.checksums.divergentes.length) {
    selo.innerHTML = '<span class="carimbo ruim">Checksum divergente</span>';
  } else if (b.estado !== "dentro do prazo") {
    selo.innerHTML = '<span class="carimbo meio">' + esc(b.estado) + "</span>";
  } else {
    selo.innerHTML = '<span class="carimbo">Dentro do prazo</span>';
  }

  let html = "<b class='titulo'>" + esc(b.nome) + "</b><br>" +
    "data: " + dataBR(b.data) + " (" + esc(b.fonte_data) + ") · idade " +
    num(b.idade_dias) + " dia(s) · " + esc(b.estado) + "<br>" +
    b.arquivos + " arquivos · " + bytes(b.bytes) +
    (b.ignorados ? " · " + b.ignorados + " ignorado(s)" : "") +
    "<br>pastas: " + (b.pastas.length ? esc(b.pastas.join(", ")) : "—");

  html += "<br><br><b class='titulo'>Cobertura das pastas marcadas</b><br>";
  if (b.cobertura) {
    html += relatorio.pastas_marcadas.map(m =>
      b.cobertura.presentes.includes(m)
        ? '<span class="marcada-ok">✓ ' + esc(m) + "</span>"
        : '<span class="marcada-falta">✗ ' + esc(m) + " (faltando)</span>"
    ).join("<br>") + "<br>cobertura: " + num(b.cobertura.pct) + "%";
  } else {
    html += "não avaliada — sem arquivo.json com pastas_marcadas.";
  }

  const c = b.checksums;
  html += "<br><br><b class='titulo'>Checksums SHA-256</b><br>" +
    c.ok + "/" + c.registrados + " ok · " + c.conferidos + " conferidos" +
    (c.divergentes.length
      ? '<br><span class="marcada-falta">divergentes: ' +
        esc(c.divergentes.join(", ")) + "</span>" : "") +
    (c.ausentes.length
      ? '<br><span class="marcada-falta">ausentes: ' +
        esc(c.ausentes.join(", ")) + "</span>" : "") +
    (c.sem_registro
      ? "<br>" + c.sem_registro + " arquivo(s) sem checksum registrado" : "");

  const e = b.ensaio;
  html += "<br><br><b class='titulo'>Ensaio de restauração</b><br>";
  if (e.feito) {
    html += e.arquivos + " arquivo(s) restaurado(s) (" + bytes(e.bytes) +
      ") · integridade " + (e.ok ? "ok" : "FALHOU") +
      " · pasta temporária " + (e.apagado ? "apagada" : "NÃO apagada") +
      '<div class="amostra">' + e.amostra.map(a =>
        (a.ok ? "✓ " : "✗ ") + esc(a.caminho) + " · " + a.sha256 + "…"
      ).join("<br>") + "</div>";
  } else {
    html += esc(e.motivo || "não feito");
  }
  $("detalhe").innerHTML = html;
}

function falhar(mensagem) {
  const caixa = $("erro");
  caixa.textContent = mensagem;
  caixa.style.display = "block";
}
async function pedir(url, opcoes) {
  $("erro").style.display = "none";
  try {
    const resp = await fetch(url, opcoes);
    const dados = await resp.json();
    if (!resp.ok) throw new Error(dados.erro || ("HTTP " + resp.status));
    mostrar(dados);
  } catch (e) { falhar("a estante não respondeu: " + e.message); }
}
$("exemplo").addEventListener("click", () => pedir("/api/exemplo"));
$("conferir").addEventListener("click", () => {
  const caminho = $("caminho").value.trim();
  if (!caminho) { falhar("informe a pasta de backups"); return; }
  pedir("/api/analisar", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caminho, ensaio: $("ensaio").checked }) });
});
$("caminho").addEventListener("keydown", e => {
  if (e.key === "Enter") $("conferir").click();
});
pedir("/api/exemplo");
</script>
</body>
</html>
""".replace("__SLOGAN__", SLOGAN).replace("__HOST__", HOST) \
   .replace("__PORTA__", str(PORTA))

_ROTAS_GET = {"/", "/api/saude", "/api/exemplo"}
_ROTAS_POST = {"/api/analisar"}
_LIMITE_CORPO = 64 * 1024


class Manipulador(BaseHTTPRequestHandler):
    server_version = "ARA439Arquivo/1.0"

    def log_message(self, formato, *args):  # sala de arquivo silenciosa
        pass

    def _json(self, codigo: int, dados: dict) -> None:
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _erro(self, codigo: int, mensagem: str) -> None:
        self._json(codigo, {"erro": mensagem})

    def do_GET(self):
        rota = urlparse(self.path).path
        if rota == "/":
            corpo = PAGINA.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        elif rota == "/api/saude":
            self._json(200, {"ok": True, "nome": NOME, "slogan": SLOGAN,
                             "host": HOST, "porta": PORTA})
        elif rota == "/api/exemplo":
            self._json(200, relatorio_demo())
        elif rota in _ROTAS_POST:
            self._erro(405, "método não permitido: use POST")
        else:
            self._erro(404, f"rota não encontrada: {rota}")

    def do_POST(self):
        rota = urlparse(self.path).path
        if rota in _ROTAS_GET:
            return self._erro(405, "método não permitido: use GET")
        if rota not in _ROTAS_POST:
            return self._erro(404, f"rota não encontrada: {rota}")
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._erro(400, "Content-Length inválido")
        if tamanho <= 0 or tamanho > _LIMITE_CORPO:
            return self._erro(400, "corpo vazio ou acima de 64 KiB")
        try:
            pedido = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._erro(400, "corpo não é JSON válido")
        if not isinstance(pedido, dict):
            return self._erro(400, "esperado objeto JSON")
        caminho = pedido.get("caminho")
        if not caminho or not isinstance(caminho, str):
            return self._erro(400, "informe 'caminho' (pasta de backups)")
        ensaio = pedido.get("ensaio", True)
        if not isinstance(ensaio, bool):
            return self._erro(400, "'ensaio' deve ser verdadeiro ou falso")
        try:
            rel = escanear(caminho, fazer_ensaio=ensaio)
        except FileNotFoundError as exc:
            return self._erro(404, str(exc))
        except (NotADirectoryError, ValueError) as exc:
            return self._erro(400, str(exc))
        if not rel["resumo"]["backups"]:
            return self._erro(400, "nenhum backup encontrado na pasta "
                                   "indicada")
        self._json(200, rel)

    def _metodo_nao_permitido(self):
        rota = urlparse(self.path).path
        if rota in _ROTAS_GET or rota in _ROTAS_POST:
            self._erro(405, f"método não permitido: {self.command}")
        else:
            self._erro(404, f"rota não encontrada: {rota}")

    do_PUT = do_DELETE = do_PATCH = do_HEAD = _metodo_nao_permitido


def criar_servidor(host: str = HOST, porta: int = PORTA) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, porta), Manipulador)


def servir() -> None:
    servidor = criar_servidor()
    print(f"{NOME} — {SLOGAN}")
    print(f"Estante em http://{HOST}:{PORTA} (só nesta máquina; Ctrl+C encerra)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nsala de arquivo fechada")
    finally:
        servidor.server_close()
