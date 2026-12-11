"""API FastAPI: chat web de demonstração, webhook do WhatsApp e health."""
from __future__ import annotations

import json
import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from fastapi.concurrency import run_in_threadpool
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import agenda as ag
from app import whatsapp as wa
from app.agente import Agente, limpar_marca
from app.llm import obter_llm
from app.sessoes import LimiteTaxa, Sessoes

STATIC = Path(__file__).resolve().parent / "static"
MAX_MSG = 500
log = logging.getLogger("clinica")


def _ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    return xff.split(",")[0].strip() if xff else (request.client.host if request.client else "?")


def criar_app() -> FastAPI:
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    app = FastAPI(title="Agente de atendimento - Clínica Aurora Saúde (fictícia)", docs_url=None, redoc_url=None)
    agenda = ag.Agenda()
    agente = Agente(obter_llm(), agenda)
    sessoes = Sessoes(ttl_s=int(os.getenv("SESSAO_TTL_S", "1800")))
    limite_web = LimiteTaxa(int(os.getenv("RATE_LIMIT_MAX") or 20), int(os.getenv("RATE_LIMIT_JANELA_S") or 600))
    limite_wa = LimiteTaxa(60, 600)
    vistas = wa.MensagensVistas()

    @app.get("/health")
    def health():
        return {"status": "ok", "llm": os.getenv("LLM_PROVIDER", "fake")}

    @app.get("/api/agenda")
    def api_agenda(dia: str | None = None):
        try:
            return agenda.agenda_do_dia(dia) if dia else agenda.agenda_do_dia()
        except ag.ErroAgenda as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/chat")
    async def api_chat(request: Request, response: Response):
        try:
            dados = await request.json()
            texto = str(dados.get("mensagem", "")).strip()
        except (ValueError, AttributeError):  # inclui JSON e UTF-8 inválidos
            return JSONResponse({"erro": "Requisição inválida."}, status_code=400)
        if not texto:
            return JSONResponse({"erro": "Digite uma mensagem."}, status_code=400)
        if len(texto) > MAX_MSG:
            return JSONResponse({"erro": f"Mensagem muito longa (máximo {MAX_MSG} caracteres)."}, status_code=413)
        if not limite_web.permitir(_ip(request)):
            return JSONResponse({"erro": "Muitas mensagens em pouco tempo. Aguarde alguns minutos e tente de novo."},
                                status_code=429)
        sid = request.cookies.get("sid") or secrets.token_urlsafe(16)
        https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
        # Em iframe (Hugging Face) o cookie precisa de SameSite=None; Secure
        response.set_cookie("sid", sid, max_age=86400, httponly=True,
                            samesite="none" if https else "lax", secure=https)
        hist = sessoes.obter("web:" + sid)
        marca = limpar_marca(dados.get("marca"))  # inválida ou ausente: usa o nome padrão
        resposta, eventos = await run_in_threadpool(lambda: agente.responder(hist, texto, marca=marca))
        return {"resposta": resposta, "eventos": eventos}

    # ---------------- WhatsApp
    @app.get("/webhook/whatsapp")
    def webhook_verificar(request: Request):
        q = request.query_params
        token = os.getenv("WHATSAPP_VERIFY_TOKEN")
        if token and q.get("hub.mode") == "subscribe" and secrets.compare_digest(q.get("hub.verify_token", ""), token):
            return PlainTextResponse(q.get("hub.challenge", ""))
        raise HTTPException(403, "Verificação recusada.")

    def processar_whatsapp(telefone: str, texto: str) -> None:
        if not limite_wa.permitir(telefone):
            return
        try:
            resposta, _ = agente.responder(sessoes.obter("wa:" + telefone), texto[:1000], telefone=telefone)
        except Exception:  # nunca derrubar a tarefa em background
            log.exception("erro ao processar mensagem do WhatsApp")
            resposta = "Desculpe, tive um problema técnico. Tente novamente em instantes."
        wa.enviar_texto(telefone, resposta)

    @app.post("/webhook/whatsapp")
    async def webhook_receber(request: Request, tarefas: BackgroundTasks):
        corpo = await request.body()
        if not wa.assinatura_valida(corpo, request.headers.get("x-hub-signature-256")):
            raise HTTPException(403, "Assinatura inválida.")
        try:
            payload = json.loads(corpo)
        except json.JSONDecodeError:
            raise HTTPException(400, "JSON inválido.") from None
        for m in wa.extrair_mensagens(payload):
            if not m["id"] or not m["telefone"] or not vistas.nova(m["id"]):
                continue  # repetida (reenvio da Meta) ou malformada
            texto = m["texto"] if m["tipo"] == "text" and m["texto"] else "[mensagem não textual]"
            if texto == "[mensagem não textual]":
                tarefas.add_task(wa.enviar_texto, m["telefone"], "Por enquanto só consigo ler mensagens de texto. Como posso ajudar?")
            else:
                tarefas.add_task(processar_whatsapp, m["telefone"], texto)
        return {"status": "ok"}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
