import hashlib
import hmac
import json

import httpx

from app import whatsapp as wa


def assinar(corpo: bytes, segredo="segredo-teste") -> dict:
    return {"X-Hub-Signature-256": "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest(),
            "Content-Type": "application/json"}


def payload(msg_id="wamid.1", texto="Quais convênios aceitam?"):
    return {"entry": [{"changes": [{"value": {"messages": [
        {"id": msg_id, "from": "5511999998888", "type": "text", "text": {"body": texto}}]}}]}]}


def test_verificacao_get(cliente):
    ok = cliente.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "token-teste", "hub.challenge": "777"})
    assert ok.status_code == 200 and ok.text == "777"
    ruim = cliente.get("/webhook/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "errado", "hub.challenge": "777"})
    assert ruim.status_code == 403


def test_assinatura_invalida_rejeitada(cliente):
    corpo = json.dumps(payload()).encode()
    assert cliente.post("/webhook/whatsapp", content=corpo).status_code == 403
    assert cliente.post("/webhook/whatsapp", content=corpo, headers=assinar(corpo, "outro")).status_code == 403


def test_mensagem_valida_chama_graph_api_uma_vez(cliente, monkeypatch):
    chamadas = []

    def handler(req: httpx.Request):
        chamadas.append(req)
        return httpx.Response(200, json={"messages": [{"id": "x"}]})

    monkeypatch.setattr(wa, "_transport", httpx.MockTransport(handler))
    corpo = json.dumps(payload()).encode()
    for _ in range(2):  # reenvio da Meta: o mesmo id deve ser ignorado
        r = cliente.post("/webhook/whatsapp", content=corpo, headers=assinar(corpo))
        assert r.status_code == 200
    assert len(chamadas) == 1
    req = chamadas[0]
    assert str(req.url).startswith("https://graph.facebook.com/v") and req.url.path.endswith("/12345/messages")
    assert req.headers["authorization"] == "Bearer tok-wa"
    enviado = json.loads(req.content)
    assert enviado["to"] == "5511999998888" and "VidaPlus" in enviado["text"]["body"]
