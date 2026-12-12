"use strict";
const SUGESTOES = [
  "Quais convênios aceitam?",
  "Quero marcar dermatologista amanhã de manhã",
  "Qual o horário de funcionamento?",
  "Preciso cancelar uma consulta",
];
const el = (id) => document.getElementById(id);
const hora = () => new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });


// ---------- Personalização (temas, marca, cor, logo)
const TEMAS = {
  aurora:   { letra: "A", nome: "Aurora",   clinica: "Clínica Aurora Saúde",       cores: ["#0F4C5C", "#E4572E"] },
  classico: { letra: "V", nome: "Clássico", clinica: "Clínica Villa Nobre",        cores: ["#1B2A41", "#B08D57"] },
  sorriso:  { letra: "S", nome: "Sorriso",  clinica: "Clínica Sorriso Azul",       cores: ["#2B7DE9", "#3CC6A8"] },
  essencia: { letra: "E", nome: "Essência", clinica: "Essência Estética & Dermato", cores: ["#C9877B", "#2F2A2C"] },
  noturno:  { letra: "N", nome: "Noturno",  clinica: "Clínica Nimbus",             cores: ["#0E1116", "#4CC9F0"] },
};
const CHAVE = "agente-clinica:personalizacao";
const MAX_MARCA = 40;
const VARS_COR = ["--primaria", "--primaria-esc", "--sobre-esc", "--sobre-primaria", "--balao-eu", "--sobre-balao-eu", "--realce", "--sobre-realce"];
const raiz = document.documentElement;
let cfg = { tema: "aurora", marca: "", cor: "", logo: "" };
let saudacaoEl = null;
let conversaIniciada = false;

const limparMarca = (v) => String(v ?? "").normalize("NFC").replace(/[^\p{L}\p{N} .&'\-]/gu, "").slice(0, MAX_MARCA);
const corValida = (v) => (/^#[0-9a-fA-F]{6}$/.test(String(v ?? "")) ? String(v).toLowerCase() : "");
function logoValido(v) {
  v = String(v ?? "").trim();
  if (!v || v.length > 500) return "";
  try {
    const u = new URL(v);
    return u.protocol === "https:" && !u.username && !u.password ? u.href : "";
  } catch (e) { return ""; }
}
const sanear = (c) => ({
  tema: Object.hasOwn(TEMAS, c.tema) ? c.tema : "aurora",
  marca: limparMarca(c.marca).trim(), cor: corValida(c.cor), logo: logoValido(c.logo),
});
const nomeMarca = () => cfg.marca || TEMAS[cfg.tema].clinica;
const letraMarca = () => (cfg.marca ? cfg.marca[0].toUpperCase() : TEMAS[cfg.tema].letra);

function rgb(hex) {
  hex = hex.trim().replace("#", "");
  if (hex.length === 3) hex = [...hex].map((c) => c + c).join("");
  const n = parseInt(hex.slice(0, 6), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
const paraHex = (a) => "#" + a.map((x) => Math.round(Math.max(0, Math.min(255, x))).toString(16).padStart(2, "0")).join("");
function luz(hex) {
  const [r, g, b] = rgb(hex).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contraste = (a, b) => { const [x, y] = [luz(a), luz(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
const escurecer = (hex, f) => paraHex(rgb(hex).map((v) => v * (1 - f)));
const textoSobre = (hex) => (contraste(hex, "#ffffff") >= contraste(hex, "#101418") ? "#ffffff" : "#101418");

function aplicarCor() {
  VARS_COR.forEach((v) => raiz.style.removeProperty(v));
  if (!cfg.cor) return;
  const c = cfg.cor, sobre = textoSobre(c);
  const set = (k, v) => raiz.style.setProperty(k, v);
  set("--primaria", c); set("--primaria-esc", escurecer(c, 0.25)); set("--sobre-esc", textoSobre(escurecer(c, 0.25))); set("--sobre-primaria", sobre);
  set("--balao-eu", c); set("--sobre-balao-eu", sobre);
  const sup = getComputedStyle(raiz).getPropertyValue("--superficie");
  if (contraste(c, paraHex(rgb(sup))) >= 3) { set("--realce", c); set("--sobre-realce", sobre); }
}

function aplicarLogo() {
  const box = el("logo");
  box.textContent = letraMarca();
  if (!cfg.logo) return;
  const img = document.createElement("img");
  img.alt = ""; img.referrerPolicy = "no-referrer"; img.decoding = "async";
  img.onerror = () => img.remove();           // logo quebrado: volta para a letra
  img.src = cfg.logo;
  box.appendChild(img);
}

function aplicar() {
  raiz.dataset.tema = cfg.tema;
  aplicarCor();
  const nome = nomeMarca();
  el("nome-marca").textContent = nome;
  el("avatar").textContent = letraMarca();
  document.title = `${nome} - Atendimento virtual (demonstração)`;
  aplicarLogo();
  if (saudacaoEl && !conversaIniciada) { saudacaoEl.replaceChildren(); montarSaudacao(saudacaoEl); }
  // controles do painel
  document.querySelectorAll(".tema-op").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.op === cfg.tema)));
  el("in-marca").placeholder = "Ex.: " + TEMAS[cfg.tema].clinica;
  el("in-cor").value = cfg.cor || paraHex(rgb(getComputedStyle(raiz).getPropertyValue("--primaria")));
}
function salvar() { try { localStorage.setItem(CHAVE, JSON.stringify(cfg)); } catch (e) { /* modo privado */ } }
function mudou() { cfg = sanear(cfg); aplicar(); salvar(); }

function carregarConfig() {
  const q = new URLSearchParams(location.search);
  if (["tema", "marca", "cor", "logo"].some((k) => q.has(k))) {
    cfg = sanear({ tema: q.get("tema"), marca: q.get("marca"), cor: q.get("cor"), logo: q.get("logo") });
    return;
  }
  try { cfg = sanear(JSON.parse(localStorage.getItem(CHAVE) || "{}")); } catch (e) { /* mantém padrão */ }
}

function linkPersonalizado() {
  const partes = [`tema=${encodeURIComponent(cfg.tema)}`];
  if (cfg.marca) partes.push(`marca=${encodeURIComponent(cfg.marca)}`);
  if (cfg.cor) partes.push(`cor=${encodeURIComponent(cfg.cor)}`);
  if (cfg.logo) partes.push(`logo=${encodeURIComponent(cfg.logo)}`);
  return `${location.origin}${location.pathname}?${partes.join("&")}`;
}
async function copiarTexto(t) {
  try { await navigator.clipboard.writeText(t); return true; } catch (e) { /* tenta o método antigo */ }
  const ta = document.createElement("textarea");
  ta.value = t; ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta); ta.select();
  let ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
  ta.remove(); return ok;
}

function montarPainel() {
  const box = el("temas");
  Object.entries(TEMAS).forEach(([id, t]) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "tema-op"; b.dataset.op = id; b.setAttribute("role", "radio");
    const bol = document.createElement("i"); bol.className = "bolinha";
    bol.style.background = `linear-gradient(135deg, ${t.cores[0]} 50%, ${t.cores[1]} 50%)`;
    b.append(bol, document.createTextNode(t.nome));
    b.onclick = () => { cfg.tema = id; cfg.cor = ""; mudou(); };
    box.appendChild(b);
  });
  el("btn-personalizar").onclick = () => {
    const p = el("painel"); p.hidden = !p.hidden;
    el("btn-personalizar").setAttribute("aria-expanded", String(!p.hidden));
  };
  el("in-marca").value = cfg.marca;
  el("in-marca").addEventListener("input", (e) => {
    const limpo = limparMarca(e.target.value);
    if (limpo !== e.target.value) e.target.value = limpo;
    cfg.marca = limpo.trim(); mudou();
  });
  el("in-cor").addEventListener("input", (e) => { cfg.cor = corValida(e.target.value); mudou(); });
  el("in-logo").value = cfg.logo;
  el("in-logo").addEventListener("input", (e) => {
    const v = e.target.value.trim();
    cfg.logo = logoValido(v);
    el("erro-logo").textContent = v && !cfg.logo ? "Use um endereço que comece com https://" : "";
    mudou();
  });
  el("btn-restaurar").onclick = () => {
    cfg = { tema: cfg.tema, marca: "", cor: "", logo: "" };
    el("in-marca").value = ""; el("in-logo").value = ""; el("erro-logo").textContent = ""; mudou();
  };
  el("btn-copiar").onclick = async () => {
    const ok = await copiarTexto(linkPersonalizado());
    el("aviso-copia").textContent = ok ? "Link copiado!" : "Não consegui copiar. Copie o endereço pelo navegador.";
    setTimeout(() => { el("aviso-copia").textContent = ""; }, 3000);
  };
}

// Markdown simples -> DOM seguro. Em vez de escapar HTML e usar innerHTML, tudo entra por textContent
// (equivale a escapar primeiro): listas com "- " viram <ul><li> e **negrito** vira <strong>.
function renderTexto(container, texto) {
  let ul = null;
  texto.split("\n").forEach((linha) => {
    const item = linha.match(/^\s*[-*]\s+(.*)/);
    let alvo;
    if (item) {
      if (!ul) { ul = document.createElement("ul"); container.appendChild(ul); }
      alvo = document.createElement("li"); ul.appendChild(alvo); linha = item[1];
    } else {
      ul = null;
      if (!linha.trim()) return;
      alvo = document.createElement("p"); container.appendChild(alvo);
    }
    linha.split(/(\*\*[^*]+\*\*)/).forEach((parte) => {
      if (/^\*\*[^*]+\*\*$/.test(parte)) {
        const s = document.createElement("strong"); s.textContent = parte.slice(2, -2); alvo.appendChild(s);
      } else alvo.appendChild(document.createTextNode(parte));
    });
  });
}

function addMsg(texto, tipo) {
  const div = document.createElement("div");
  div.className = "msg " + tipo;
  renderTexto(div, texto);
  const h = document.createElement("span"); h.className = "hora"; h.textContent = hora();
  div.appendChild(h);
  el("mensagens").appendChild(div);
  el("mensagens").scrollTop = el("mensagens").scrollHeight;
  return div;
}

function addDigitando() {
  const d = document.createElement("div");
  d.className = "msg bot digitando"; d.innerHTML = "<i></i><i></i><i></i>";
  el("mensagens").appendChild(d); el("mensagens").scrollTop = el("mensagens").scrollHeight;
  return d;
}

// ---------- Agenda lateral
let diaAtual = null;       // AAAA-MM-DD
let ultimoCodigoNovo = null;

function isoDia(offset) {
  const d = new Date(); d.setDate(d.getDate() + offset);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function montarDias() {
  const box = el("dias"); box.innerHTML = "";
  for (let i = 0; i < 7; i++) {
    const iso = isoDia(i);
    const b = document.createElement("button");
    b.type = "button"; b.dataset.dia = iso;
    const d = new Date(iso + "T12:00:00");
    b.textContent = i === 0 ? "Hoje" : i === 1 ? "Amanhã" : d.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit" }).replace(".", "");
    b.onclick = () => carregarAgenda(iso);
    box.appendChild(b);
  }
}

async function carregarAgenda(dia, destacar) {
  diaAtual = dia || diaAtual || isoDia(0);
  try {
    const r = await fetch("/api/agenda?dia=" + diaAtual);
    if (!r.ok) return;
    const a = await r.json();
    document.querySelectorAll(".dias button").forEach((b) => b.classList.toggle("ativo", b.dataset.dia === diaAtual));
    el("resumo").textContent = `${a.rotulo} · ${a.consultas.length} consultas · ${a.vagas_livres} vagas livres`;
    const ul = el("lista"); ul.innerHTML = "";
    if (!a.consultas.length) {
      const li = document.createElement("li"); li.innerHTML = '<span class="vazio">Sem consultas neste dia.</span>';
      li.style.display = "block"; ul.appendChild(li);
    }
    let alvoScroll = null;
    a.consultas.forEach((c) => {
      const li = document.createElement("li");
      const destaque = c.codigo === (destacar || ultimoCodigoNovo);
      if (destaque) { li.classList.add("novo"); alvoScroll = li; }
      const h = document.createElement("span"); h.className = "h"; h.textContent = c.hora;
      const info = document.createElement("div");
      const p = document.createElement("div"); p.className = "p"; p.textContent = c.paciente;
      const m = document.createElement("div"); m.className = "m"; m.textContent = `${c.especialidade} · ${c.medico}`;
      info.append(p, m); li.append(h, info); ul.appendChild(li);
    });
    if (alvoScroll) alvoScroll.scrollIntoView({ block: "center", behavior: "smooth" });
  } catch (e) { /* sem rede: mantém o que está na tela */ }
}

// ---------- Chat
async function enviar(texto) {
  texto = texto.trim();
  if (!texto) return;
  el("sugestoes").style.display = "none";
  conversaIniciada = true;
  addMsg(texto, "eu");
  el("campo").value = ""; el("enviar").disabled = true;
  const dig = addDigitando();
  try {
    const r = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensagem: texto, marca: nomeMarca() }),
    });
    const j = await r.json().catch(() => ({}));
    dig.remove();
    if (!r.ok) { addMsg(j.erro || "Algo deu errado. Tente novamente.", "bot erro"); return; }
    addMsg(j.resposta, "bot");
    const ev = (j.eventos || []).slice(-1)[0];
    if (ev) { ultimoCodigoNovo = ev.tool === "cancelar" ? null : ev.codigo; await carregarAgenda(ev.data, ultimoCodigoNovo); }
  } catch (e) {
    dig.remove(); addMsg("Sem conexão com o servidor. Tente novamente.", "bot erro");
  } finally {
    el("enviar").disabled = false; el("campo").focus();
  }
}

el("form").addEventListener("submit", (e) => { e.preventDefault(); enviar(el("campo").value); });
SUGESTOES.forEach((s) => {
  const b = document.createElement("button"); b.type = "button"; b.textContent = s;
  b.onclick = () => enviar(s); el("sugestoes").appendChild(b);
});
function montarSaudacao(div) {
  renderTexto(div, `Olá! Sou a assistente virtual da ${nomeMarca()}. Posso tirar dúvidas, mostrar horários livres e agendar, remarcar ou cancelar consultas. Como posso ajudar?`);
  const h = document.createElement("span"); h.className = "hora"; h.textContent = hora(); div.appendChild(h);
}
carregarConfig();
saudacaoEl = addMsg("", "bot");
saudacaoEl.replaceChildren();
montarPainel();
aplicar();
salvar();
montarDias(); carregarAgenda(isoDia(0));
setInterval(() => carregarAgenda(), 20000);

// Link do rodapé: WhatsApp com mensagem pré-preenchida
(() => {
  const a = document.getElementById("cta-contato");
  if (a) a.href = "https://wa.me/5527999941688?text=" + encodeURIComponent("Olá, Gabriel! Vi a demo do agente de atendimento e quero um para o meu negócio.");
})();
