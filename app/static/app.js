"use strict";
const SUGESTOES = [
  "Quais convênios aceitam?",
  "Quero marcar dermatologista amanhã de manhã",
  "Qual o horário de funcionamento?",
  "Preciso cancelar uma consulta",
];
const el = (id) => document.getElementById(id);
const hora = () => new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

// Texto simples -> DOM seguro (sem innerHTML): listas com "- " e **negrito**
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
  addMsg(texto, "eu");
  el("campo").value = ""; el("enviar").disabled = true;
  const dig = addDigitando();
  try {
    const r = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensagem: texto }),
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
addMsg("Olá! Sou a assistente virtual da Clínica Aurora Saúde. Posso tirar dúvidas, mostrar horários livres e agendar, remarcar ou cancelar consultas. Como posso ajudar?", "bot");
montarDias(); carregarAgenda(isoDia(0));
setInterval(() => carregarAgenda(), 20000);
