from app.agenda import Agenda


def conversar(cliente, msg):
    r = cliente.post("/api/chat", json={"mensagem": msg})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_e_index(cliente):
    assert cliente.get("/health").json()["status"] == "ok"
    r = cliente.get("/")
    assert r.status_code == 200 and "Clínica Aurora" in r.text and "fictícia" in r.text


def test_faq_pelo_chat(cliente):
    assert "VidaPlus" in conversar(cliente, "Quais convênios aceitam?")["resposta"]


def test_fluxo_completo_de_agendamento(cliente):
    r1 = conversar(cliente, "Quero marcar dermatologista")
    assert "Dermatologia" in r1["resposta"] and "Qual prefere" in r1["resposta"]
    import re
    hora = re.search(r"às (\d\d:\d\d)", r1["resposta"]).group(1)
    r2 = conversar(cliente, f"pode ser às {hora}, meu nome é Maria Silva e meu telefone é (11) 99999-8888")
    assert "Posso confirmar" in r2["resposta"] and not r2["eventos"]  # pede confirmação antes
    r3 = conversar(cliente, "sim")
    assert "Agendamento confirmado" in r3["resposta"]
    ev = r3["eventos"][0]
    assert ev["tool"] == "agendar"
    # aparece na agenda lateral
    dia = cliente.get(f"/api/agenda?dia={ev['data']}").json()
    assert any(c["codigo"] == ev["codigo"] and c["novo"] for c in dia["consultas"])
    # cancelar pelo código
    r4 = conversar(cliente, f"quero cancelar o código {ev['codigo']}")
    assert "cancelado" in r4["resposta"]


def test_urgencia_orienta_192(cliente):
    assert "192" in conversar(cliente, "estou com dor no peito")["resposta"]


def test_limite_de_tamanho_e_taxa(cliente, monkeypatch):
    assert cliente.post("/api/chat", json={"mensagem": "x" * 501}).status_code == 413
    assert cliente.post("/api/chat", json={"mensagem": "  "}).status_code == 400
    monkeypatch.setenv("RATE_LIMIT_MAX", "3")
    from fastapi.testclient import TestClient
    from app.main import criar_app
    c = TestClient(criar_app())
    codigos = [c.post("/api/chat", json={"mensagem": "oi"}).status_code for _ in range(5)]
    assert codigos == [200, 200, 200, 429, 429]


def test_faq_no_meio_do_agendamento(cliente):
    conversar(cliente, "Quero marcar dermatologista")
    assert "VidaPlus" in conversar(cliente, "Quais convênios aceitam?")["resposta"]
