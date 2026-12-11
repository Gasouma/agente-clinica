import pytest

from app.agenda import ErroAgenda


def primeiro_horario(agenda, esp="Dermatologia"):
    hs = agenda.listar_horarios(esp, "hoje", 7)
    assert hs, "deveria haver horários livres"
    return hs[0]


def test_agendar_e_conflito(agenda):
    h = primeiro_horario(agenda)
    a = agenda.agendar("Maria Silva", "(11) 99999-8888", "dermatologista", h["data_hora"])
    assert len(a["codigo"]) == 5 and a["status"] == "ativo"
    with pytest.raises(ErroAgenda):  # mesmo horário (só há 1 dermatologista)
        agenda.agendar("João Souza", "11988887777", "Dermatologia", h["data_hora"])
    assert h["data_hora"] not in [x["data_hora"] for x in agenda.listar_horarios("Dermatologia", "hoje", 7, limite=500)]


def test_validacoes(agenda):
    h = primeiro_horario(agenda)
    with pytest.raises(ErroAgenda):
        agenda.agendar("Maria", "11999998888", "Dermatologia", h["data_hora"])       # nome incompleto
    with pytest.raises(ErroAgenda):
        agenda.agendar("Maria Silva", "123", "Dermatologia", h["data_hora"])         # telefone inválido
    with pytest.raises(ErroAgenda):
        agenda.agendar("Maria Silva", "11999998888", "Dermatologia", "2020-01-06T09:00")  # passado
    with pytest.raises(ErroAgenda):
        agenda.listar_horarios("Veterinária", "hoje", 1)


def test_remarcar_libera_horario_antigo(agenda):
    hs = agenda.listar_horarios("Dermatologia", "hoje", 7)
    a = agenda.agendar("Maria Silva", "11999998888", "Dermatologia", hs[0]["data_hora"])
    r = agenda.remarcar(a["codigo"], hs[1]["data_hora"])
    assert r["data_hora"] == hs[1]["data_hora"]
    outro = agenda.agendar("Ana Costa", "11977776666", "Dermatologia", hs[0]["data_hora"])  # voltou a ficar livre
    assert outro["data_hora"] == hs[0]["data_hora"]
    with pytest.raises(ErroAgenda):  # horário ocupado
        agenda.remarcar(r["codigo"], hs[0]["data_hora"])


def test_cancelar(agenda):
    h = primeiro_horario(agenda)
    a = agenda.agendar("Maria Silva", "11999998888", "Dermatologia", h["data_hora"])
    assert agenda.cancelar(a["codigo"])["status"] == "cancelado"
    with pytest.raises(ErroAgenda):
        agenda.cancelar(a["codigo"])
    with pytest.raises(ErroAgenda):
        agenda.cancelar("XXXXX")
    assert agenda.agendar("Ana Costa", "11977776666", "Dermatologia", h["data_hora"])  # horário liberado


def test_consultar_por_telefone_e_agenda_do_dia(agenda):
    h = primeiro_horario(agenda)
    a = agenda.agendar("Maria Silva", "11999998888", "Dermatologia", h["data_hora"])
    assert agenda.consultar(telefone="(11) 99999-8888")[0]["codigo"] == a["codigo"]
    dia = agenda.agenda_do_dia(h["data_hora"][:10])
    assert any(c["codigo"] == a["codigo"] and c["paciente"] == "Maria S." for c in dia["consultas"])
    assert dia["vagas_livres"] > 0


def test_demo_renova_sem_duplicar(agenda):
    antes = agenda.agenda_do_dia()["consultas"]
    agenda.renovar_demo()
    assert agenda.agenda_do_dia()["consultas"] == antes
