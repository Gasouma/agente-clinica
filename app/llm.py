"""Camada de LLM plugável: gemini | ollama | fake (escolha por LLM_PROVIDER).

Formato interno de mensagens (independente de provedor):
  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [{"id","name","args"}], "raw": <opcional>}
  {"role": "tool", "tool_call_id": str, "name": str, "content": str(json)}
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

import httpx

from app import agenda as ag


class LLMError(Exception):
    """Falha ao falar com o modelo (rede, cota, chave inválida...)."""


@dataclass
class RespostaLLM:
    texto: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    raw: object = None


class LLM:
    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> RespostaLLM:  # pragma: no cover
        raise NotImplementedError


# ---------------------------------------------------------------- Gemini
class GeminiLLM(LLM):
    def __init__(self):
        from google import genai  # import tardio: só exige o pacote quando usado

        chave = os.getenv("GEMINI_API_KEY")
        if not chave:
            raise LLMError("Defina a variável de ambiente GEMINI_API_KEY.")
        self.client = genai.Client(api_key=chave)
        # Modelo Flash com camada gratuita (conferido na documentação em dez/2026); troque por env.
        self.modelo = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"

    def _conteudos(self, messages: list[dict]):
        from google.genai import types

        out: list = []
        ultimo_foi_tool = False
        for m in messages:
            eh_tool = m["role"] == "tool"
            if m["role"] == "user":
                out.append(types.Content(role="user", parts=[types.Part(text=m["content"])]))
            elif m["role"] == "assistant":
                if m.get("raw") is not None:  # preserva assinaturas de raciocínio do Gemini
                    out.append(m["raw"])
                else:
                    partes = [types.Part(text=m["content"])] if m.get("content") else []
                    partes += [types.Part.from_function_call(name=t["name"], args=t["args"]) for t in m.get("tool_calls", [])]
                    out.append(types.Content(role="model", parts=partes))
            else:  # tool: agrupa respostas consecutivas num único Content
                parte = types.Part.from_function_response(name=m["name"], response={"resultado": json.loads(m["content"])})
                if ultimo_foi_tool:
                    out[-1].parts.append(parte)
                else:
                    out.append(types.Content(role="user", parts=[parte]))
            ultimo_foi_tool = eh_tool
        return out

    def chat(self, system, messages, tools):
        from google.genai import errors, types

        decl = [types.FunctionDeclaration(name=t["name"], description=t["description"],
                                          parameters_json_schema=t["parameters"]) for t in tools]
        cfg = types.GenerateContentConfig(
            system_instruction=system, tools=[types.Tool(function_declarations=decl)], temperature=0.3,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        # Raciocínio mínimo: atendimento precisa de resposta rápida (o padrão "pensa" demais e leva 30-80 s).
        nivel = os.getenv("GEMINI_THINKING", "low")
        if nivel != "padrao":
            try:
                cfg.thinking_config = types.ThinkingConfig(thinking_level=nivel)
            except Exception:  # SDK antigo ou modelo sem thinking_level
                cfg.thinking_config = types.ThinkingConfig(thinking_budget=0)
        ultimo = None
        for tentativa in range(3):
            try:
                resp = self.client.models.generate_content(model=self.modelo, contents=self._conteudos(messages), config=cfg)
                break
            except errors.APIError as e:
                ultimo = e
                if getattr(e, "code", 0) in (429, 500, 503) and tentativa < 2:
                    time.sleep(2 * (tentativa + 1))
                    continue
                raise LLMError(f"Erro do Gemini ({getattr(e, 'code', '?')}): {getattr(e, 'message', e)}") from e
            except Exception as e:  # rede etc.
                raise LLMError(f"Falha ao chamar o Gemini: {e}") from e
        else:  # pragma: no cover
            raise LLMError(str(ultimo))
        if not resp.candidates or not resp.candidates[0].content:
            return RespostaLLM(texto="Desculpe, não consegui responder agora. Pode reformular?")
        conteudo = resp.candidates[0].content
        texto, calls = "", []
        for p in conteudo.parts or []:
            if p.function_call:
                calls.append({"id": uuid.uuid4().hex[:8], "name": p.function_call.name, "args": dict(p.function_call.args or {})})
            elif p.text and not getattr(p, "thought", False):
                texto += p.text
        return RespostaLLM(texto=texto.strip(), tool_calls=calls, raw=conteudo)


# ---------------------------------------------------------------- Ollama
class OllamaLLM(LLM):
    def __init__(self):
        self.url = (os.getenv("OLLAMA_URL") or "http://localhost:11434").rstrip("/")
        self.modelo = os.getenv("OLLAMA_MODEL") or "qwen3:8b"

    def chat(self, system, messages, tools):
        msgs = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant":
                item = {"role": "assistant", "content": m.get("content", "")}
                if m.get("tool_calls"):
                    item["tool_calls"] = [{"function": {"name": t["name"], "arguments": t["args"]}} for t in m["tool_calls"]]
                msgs.append(item)
            elif m["role"] == "tool":
                msgs.append({"role": "tool", "tool_name": m["name"], "content": m["content"]})
            else:
                msgs.append({"role": "user", "content": m["content"]})
        corpo = {"model": self.modelo, "messages": msgs, "stream": False, "think": False,
                 "options": {"temperature": 0.3},
                 "tools": [{"type": "function", "function": t} for t in tools]}
        try:
            r = httpx.post(f"{self.url}/api/chat", json=corpo, timeout=180)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMError(f"Não consegui falar com o Ollama em {self.url} (ele está rodando e o modelo "
                           f"'{self.modelo}' foi baixado?): {e}") from e
        msg = r.json().get("message", {})
        texto = re.sub(r"<think>.*?</think>", "", msg.get("content") or "", flags=re.S).strip()
        calls = []
        for t in msg.get("tool_calls") or []:
            args = t["function"].get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args or "{}")
            calls.append({"id": uuid.uuid4().hex[:8], "name": t["function"]["name"], "args": args})
        return RespostaLLM(texto=texto, tool_calls=calls)


# ---------------------------------------------------------------- Fake (testes)
_DIAS_SEMANA = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]


class FakeLLM(LLM):
    """Roteiro determinístico baseado em regras: sem rede, ideal para testes e demonstração offline."""

    def chat(self, system, messages, tools):
        ultimo = messages[-1]
        if ultimo["role"] == "tool":
            return RespostaLLM(texto=self._resumir_ferramenta(ultimo))
        return self._responder_usuario(messages)

    # --- respostas após ferramenta
    def _resumir_ferramenta(self, m: dict) -> str:
        d = json.loads(m["content"])
        if "erro" in d:
            return f"Não consegui concluir: {d['erro']}"
        n = m["name"]
        if n == "buscar_informacao":
            tr = d.get("trechos") or []
            return tr[0]["resposta"] if tr else "Não encontrei essa informação. Posso ajudar com horários, convênios ou agendamentos."
        if n == "listar_horarios":
            hs = d.get("horarios") or []
            if not hs:
                return "Não há horários livres nesse período. Quer que eu procure em outras datas?"
            linhas = "\n".join(f"- {h['texto']} ({h['medico']})" for h in hs[:8])
            return (f"Encontrei estes horários de {hs[0]['especialidade']}:\n{linhas}\n"
                    "Qual prefere? Me passe também seu nome completo e telefone com DDD.")
        if n == "agendar":
            a = d["agendamento"]
            return (f"Agendamento confirmado! Código {a['codigo']}: {a['especialidade']} com {a['medico']}, "
                    f"{a['texto']}. Guarde o código para remarcar ou cancelar.")
        if n == "remarcar":
            a = d["agendamento"]
            return f"Remarcado! Código {a['codigo']}: nova data {a['texto']} com {a['medico']}."
        if n == "cancelar":
            return f"Agendamento {d['agendamento']['codigo']} cancelado."
        if n == "consultar_agendamento":
            return "\n".join(f"{a['codigo']}: {a['especialidade']}, {a['texto']} com {a['medico']} ({a['status']})"
                             for a in d["agendamentos"])
        return "Pronto."

    # --- interpretação da fala do usuário
    def _responder_usuario(self, messages: list[dict]) -> RespostaLLM:
        texto = messages[-1]["content"]
        t = ag.sem_acento(texto)
        usuario = " \n".join(m["content"] for m in messages if m["role"] == "user")
        u = ag.sem_acento(usuario)

        def chamar(_ferramenta, **args):
            return RespostaLLM(tool_calls=[{"id": uuid.uuid4().hex[:8], "name": _ferramenta, "args": args}])

        if re.search(r"dor no peito|desmai|falta de ar|sangramento|emergencia|urgencia|infarto", t):
            return RespostaLLM(texto="Isso parece uma situação de urgência. Ligue agora para o SAMU 192 ou vá ao pronto-socorro "
                                     "mais próximo. Não posso dar orientação médica por aqui.")
        codigo = self._codigo(texto)
        if "cancel" in t and codigo:
            return chamar("cancelar", codigo=codigo)
        if "remarc" in t and codigo:
            dt = self._data(t) and self._hora(t)
            if dt:
                return chamar("remarcar", codigo=codigo, nova_data_hora=f"{self._data(t)}T{self._hora(t)}")
            return RespostaLLM(texto="Para qual data e hora deseja remarcar?")
        if re.search(r"meu agendamento|consultar", t) and (codigo or self._telefone(texto)):
            return chamar("consultar_agendamento", **({"codigo": codigo} if codigo else {"telefone": self._telefone(texto)}))

        esp = ag.resolver_especialidade(u)
        quer_marcar = re.search(r"marcar|agendar|consulta|horario|vaga", u) is not None
        ja_listou = any(c["name"] == "listar_horarios" for m in messages for c in m.get("tool_calls", []))
        atual_tem_dado = bool(self._hora(t) or self._nome(texto) or self._telefone(texto)
                              or re.match(r"\W*(sim|confirmo|pode|isso|ok|certo)\b", t))
        quer_marcar_atual = re.search(r"marcar|agendar|vaga", t) is not None
        if esp and ((quer_marcar and not ja_listou) or (ja_listou and (atual_tem_dado or quer_marcar_atual))):
            if not ja_listou:
                periodo = "manha" if "manha" in t else "tarde" if "tarde" in t else "qualquer"
                data = self._data(t)
                return chamar("listar_horarios", especialidade=esp, data_inicio=data or ag.agora().date().isoformat(),
                              dias=1 if data else 3, periodo=periodo)
            return self._continuar_agendamento(messages, u, usuario, esp, chamar)

        if re.fullmatch(r"\W*(oi|ola|bom dia|boa tarde|boa noite)\W*", t):
            return RespostaLLM(texto="Olá! Sou a assistente virtual da Clínica Aurora Saúde (fictícia). Posso tirar dúvidas "
                                     "e agendar, remarcar ou cancelar consultas. Como posso ajudar?")
        return chamar("buscar_informacao", pergunta=texto)

    def _continuar_agendamento(self, messages, u, usuario, esp, chamar) -> RespostaLLM:
        hora, nome, tel = self._hora(u), self._nome(usuario), self._telefone(usuario)
        faltam = [x for x, v in (("o horário escolhido", hora), ("seu nome completo", nome), ("seu telefone com DDD", tel)) if not v]
        if faltam:
            return RespostaLLM(texto="Para continuar, preciso de " + ", ".join(faltam) + ".")
        data = self._data_do_slot(messages, hora)
        anteriores = [m["content"] for m in messages[:-1] if m["role"] == "assistant" and m.get("content")]
        confirmou = re.match(r"\W*(sim|confirmo|pode|isso|ok|certo)", ag.sem_acento(messages[-1]["content"])) is not None
        if anteriores and "Posso confirmar" in anteriores[-1] and confirmou:
            return chamar("agendar", nome=nome, telefone=tel, especialidade=esp, data_hora=f"{data}T{hora}")
        dt = ag.parse_data_hora(f"{data}T{hora}")
        return RespostaLLM(texto=f"Confirmando: {esp}, {ag.formatar(dt)}, paciente {nome}, telefone {tel}. Posso confirmar o agendamento?")

    # --- extração
    @staticmethod
    def _codigo(texto: str) -> str | None:
        m = re.search(r"codigo\s*:?\s*([A-Za-z0-9]{5})\b", ag.sem_acento(texto))
        if m:
            return m.group(1).upper()
        for tok in re.findall(r"\b[A-Za-z0-9]{5}\b", texto):
            if re.search(r"\d", tok) and re.search(r"[A-Za-z]", tok):
                return tok.upper()
        return None

    @staticmethod
    def _telefone(texto: str) -> str | None:
        m = re.search(r"\(?\b\d{2}\)?[\s-]?9?\d{4}[-\s]?\d{4}\b", texto)
        return ag.normalizar_telefone(m.group(0)) if m else None

    @staticmethod
    def _hora(t: str) -> str | None:
        t = re.sub(r"\(?\b\d{2}\)?[\s-]?9?\d{4}[-\s]?\d{4}\b", " ", t)  # tira telefones
        m = re.search(r"\b(\d{1,2}):(\d{2})\b", t) or re.search(r"\b(\d{1,2})\s*h(?:oras)?\s*(\d{2})?\b", t) \
            or re.search(r"\bas\s+(\d{1,2})()\b", t)
        if not m:
            return None
        return f"{int(m.group(1)):02d}:{m.group(2) or '00'}"

    @staticmethod
    def _nome(texto: str) -> str | None:
        m = re.search(r"(?:meu nome e|meu nome é|me chamo|nome:?)\s+([A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+)*?)"
                      r"(?=\s*[,.;\n\d]|\s+(?:e\s+)?(?:meu\s+)?(?:telefone|tel|fone|celular|whats)|$)", texto, flags=re.I)
        return " ".join(w.capitalize() for w in m.group(1).split()) if m else None

    @staticmethod
    def _data(t: str) -> str | None:
        hoje = ag.agora().date()
        if "amanha" in t:
            return (hoje + timedelta(days=1)).isoformat()
        if "hoje" in t:
            return hoje.isoformat()
        for i, dia in enumerate(_DIAS_SEMANA):
            if dia in t:
                return (hoje + timedelta(days=(i - hoje.weekday()) % 7 or 7)).isoformat()
        m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)
        if m:
            try:
                return ag.parse_data(m.group(0)).isoformat()
            except ag.ErroAgenda:
                return None
        return None

    @staticmethod
    def _data_do_slot(messages, hora: str) -> str:
        """Data do horário escolhido, a partir da última listagem de horários."""
        for m in reversed(messages):
            if m["role"] == "tool" and m["name"] == "listar_horarios":
                hs = json.loads(m["content"]).get("horarios", [])
                for h in hs:
                    if h["data_hora"].endswith(hora):
                        return h["data_hora"][:10]
                if hs:
                    return hs[0]["data_hora"][:10]
        return ag.agora().date().isoformat()


def obter_llm() -> LLM:
    prov = (os.getenv("LLM_PROVIDER") or "fake").lower()
    if prov == "gemini":
        return GeminiLLM()
    if prov == "ollama":
        return OllamaLLM()
    if prov == "fake":
        return FakeLLM()
    raise LLMError(f"LLM_PROVIDER inválido: '{prov}'. Use gemini, ollama ou fake.")
