from app.conhecimento_busca import BuscadorFAQ


def test_faq_tem_perguntas():
    assert len(BuscadorFAQ().itens) >= 25


def test_buscas():
    b = BuscadorFAQ()
    casos = {
        "Quais convênios vocês aceitam?": "convênios",
        "qual o endereço de vocês": "endereço",
        "quanto custa consulta de cardiologia": "custa",
        "como me preparo pro exame de sangue": "sangue",
        "posso cancelar em cima da hora?": "cancelamento",
        "que horas abre": "horário",
    }
    for pergunta, trecho in casos.items():
        r = b.buscar(pergunta)
        assert r and trecho in r[0]["pergunta"].lower(), (pergunta, r[:1])


def test_busca_sem_resultado():
    assert BuscadorFAQ().buscar("zzzz qqqq") == []
