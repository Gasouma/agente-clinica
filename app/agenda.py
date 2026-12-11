"""Agenda da clínica em SQLite (dados fictícios).

Horários livres = grade semanal dos médicos (slots de 30 min) menos consultas ativas.
Na demo, consultas fictícias são regeradas a cada dia para a agenda parecer viva.
"""
from __future__ import annotations

import os
import random
import secrets
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")
DURACAO_MIN = 30
DIAS_PT = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
DIAS_ABREV = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]

# nome -> (preço em R$, palavras-chave para reconhecer o pedido)
ESPECIALIDADES = {
    "Clínica Geral": (220, ["clinic", "geral", "clinico"]),
    "Dermatologia": (320, ["dermat", "pele"]),
    "Pediatria": (260, ["pediat", "crianca"]),
    "Cardiologia": (350, ["cardio", "coracao"]),
    "Ortopedia": (330, ["ortop", "traumat"]),
    "Ginecologia": (300, ["gineco", "obstet"]),
}

# (nome, especialidade, [(dia_semana 0=seg, início, fim), ...])
_MANHA, _TARDE = ("08:00", "12:00"), ("14:00", "18:00")
MEDICOS = [
    ("Dr. Rafael Moura", "Clínica Geral", [(d, *_MANHA) for d in range(5)] + [(d, *_TARDE) for d in (0, 2, 4)]),
    ("Dra. Beatriz Lemos", "Clínica Geral", [(d, *_TARDE) for d in range(5)] + [(5, "08:00", "12:00")]),
    ("Dra. Helena Prado", "Dermatologia", [(d, *_MANHA) for d in (0, 2, 4)] + [(d, *_TARDE) for d in (1, 3)] + [(5, "08:00", "12:00")]),
    ("Dr. Otávio Neves", "Pediatria", [(d, *_MANHA) for d in range(5)] + [(1, *_TARDE), (3, *_TARDE), (5, "08:00", "12:00")]),
    ("Dra. Camila Duarte", "Cardiologia", [(d, *_MANHA) for d in (1, 3)] + [(d, *_TARDE) for d in (0, 2, 4)] + [(5, "08:00", "12:00")]),
    ("Dr. Henrique Salles", "Ortopedia", [(d, *_TARDE) for d in range(5)] + [(5, "08:00", "12:00")]),
    ("Dra. Marina Teles", "Ginecologia", [(d, *_MANHA) for d in (0, 1, 3)] + [(5, "08:00", "12:00")]),
]

_NOMES_DEMO = ["Ana Souza", "Bruno Lima", "Carla Dias", "Diego Reis", "Elisa Cunha", "Felipe Alves",
               "Gabriela Rocha", "Hugo Pinto", "Isabela Melo", "João Ramos", "Karina Lopes", "Lucas Freitas"]


class ErroAgenda(Exception):
    """Erro de regra de negócio, com mensagem pronta para o usuário."""


def agora() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None, microsecond=0)  # horário local "ingênuo"


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


def parse_data(texto: str, hoje: date | None = None) -> date:
    """Aceita AAAA-MM-DD, DD/MM(/AAAA), 'hoje' e 'amanhã'."""
    hoje = hoje or agora().date()
    t = sem_acento(str(texto)).strip()
    if t in ("hoje", ""):
        return hoje
    if t == "amanha":
        return hoje + timedelta(days=1)
    try:
        return date.fromisoformat(t[:10])
    except ValueError:
        pass
    partes = t.split("/")
    try:
        if len(partes) >= 2:
            ano = int(partes[2]) if len(partes) > 2 else hoje.year
            return date(ano if ano > 99 else 2000 + ano, int(partes[1]), int(partes[0]))
    except ValueError:
        pass
    raise ErroAgenda(f"Não entendi a data '{texto}'. Use o formato AAAA-MM-DD.")


def parse_data_hora(texto: str) -> datetime:
    try:
        return datetime.fromisoformat(str(texto).strip().replace("/", "-")).replace(second=0, microsecond=0, tzinfo=None)
    except ValueError:
        raise ErroAgenda(f"Não entendi a data/hora '{texto}'. Use AAAA-MM-DDTHH:MM.") from None


def formatar(dt: datetime) -> str:
    return f"{DIAS_ABREV[dt.weekday()]} {dt:%d/%m} às {dt:%H:%M}"


def normalizar_telefone(tel: str) -> str:
    d = "".join(c for c in str(tel) if c.isdigit())
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    return d


def mascarar_nome(nome: str) -> str:
    p = nome.split()
    return p[0] if len(p) == 1 else f"{p[0]} {p[-1][0]}."


def resolver_especialidade(texto: str) -> str | None:
    t = sem_acento(texto or "")
    for nome, (_, chaves) in ESPECIALIDADES.items():
        if sem_acento(nome) in t or any(c in t for c in chaves):
            return nome
    return None


class Agenda:
    def __init__(self, caminho: str | Path | None = None):
        caminho = caminho or os.getenv("AGENDA_DB") or Path(__file__).resolve().parent.parent / "data" / "agenda.db"
        self.caminho = str(caminho)
        Path(self.caminho).parent.mkdir(parents=True, exist_ok=True)
        self._criar()
        self.renovar_demo()

    @contextmanager
    def _con(self):
        con = sqlite3.connect(self.caminho, timeout=10)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def _criar(self) -> None:
        with self._con() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS medicos(id INTEGER PRIMARY KEY, nome TEXT, especialidade TEXT);
            CREATE TABLE IF NOT EXISTS grade(medico_id INTEGER, dia_semana INTEGER, inicio TEXT, fim TEXT);
            CREATE TABLE IF NOT EXISTS agendamentos(
                codigo TEXT PRIMARY KEY, medico_id INTEGER, nome TEXT, telefone TEXT,
                data_hora TEXT, status TEXT DEFAULT 'ativo', demo INTEGER DEFAULT 0, criado_em TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS ux_slot ON agendamentos(medico_id, data_hora) WHERE status='ativo';
            """)
            if c.execute("SELECT COUNT(*) FROM medicos").fetchone()[0] == 0:
                for nome, esp, grade in MEDICOS:
                    mid = c.execute("INSERT INTO medicos(nome, especialidade) VALUES(?,?)", (nome, esp)).lastrowid
                    c.executemany("INSERT INTO grade VALUES(?,?,?,?)", [(mid, *g) for g in grade])

    # ---------- dados demo ----------
    def renovar_demo(self, dias: int = 10) -> None:
        """Remove consultas demo passadas e cria novas para os próximos dias (determinístico por data)."""
        hoje = agora()
        with self._con() as c:
            c.execute("DELETE FROM agendamentos WHERE demo=1 AND data_hora < ?", (hoje.strftime("%Y-%m-%dT00:00"),))
            for i in range(dias):
                dia = hoje.date() + timedelta(days=i)
                for medico in c.execute("SELECT id FROM medicos").fetchall():
                    ja = c.execute("SELECT COUNT(*) FROM agendamentos WHERE demo=1 AND medico_id=? AND data_hora LIKE ?",
                                   (medico["id"], f"{dia.isoformat()}%")).fetchone()[0]
                    if ja:
                        continue
                    slots = self._slots_do_dia(c, medico["id"], dia)
                    rnd = random.Random(f"{dia}-{medico['id']}")
                    for s in rnd.sample(slots, k=min(len(slots), int(len(slots) * 0.4))):
                        c.execute("INSERT OR IGNORE INTO agendamentos VALUES(?,?,?,?,?, 'ativo',1,?)",
                                  (self._novo_codigo(c), medico["id"], rnd.choice(_NOMES_DEMO), "00000000000",
                                   s.strftime("%Y-%m-%dT%H:%M"), hoje.isoformat()))

    def _novo_codigo(self, c) -> str:
        alfabeto = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
        while True:
            cod = "".join(secrets.choice(alfabeto) for _ in range(5))
            if not c.execute("SELECT 1 FROM agendamentos WHERE codigo=?", (cod,)).fetchone():
                return cod

    @staticmethod
    def _slots_do_dia(c, medico_id: int, dia: date) -> list[datetime]:
        out = []
        for g in c.execute("SELECT inicio, fim FROM grade WHERE medico_id=? AND dia_semana=?", (medico_id, dia.weekday())):
            t = datetime.combine(dia, datetime.strptime(g["inicio"], "%H:%M").time())
            fim = datetime.combine(dia, datetime.strptime(g["fim"], "%H:%M").time())
            while t + timedelta(minutes=DURACAO_MIN) <= fim:
                out.append(t)
                t += timedelta(minutes=DURACAO_MIN)
        return sorted(out)

    # ---------- consultas ----------
    def especialidades(self) -> list[dict]:
        return [{"nome": n, "preco": p} for n, (p, _) in ESPECIALIDADES.items()]

    def listar_horarios(self, especialidade: str, data_inicio: str = "hoje", dias: int = 1,
                        periodo: str = "qualquer", limite: int = 12) -> list[dict]:
        esp = resolver_especialidade(especialidade)
        if not esp:
            nomes = ", ".join(ESPECIALIDADES)
            raise ErroAgenda(f"Não encontrei a especialidade '{especialidade}'. Atendemos: {nomes}.")
        inicio = parse_data(data_inicio)
        dias = max(1, min(int(dias or 1), 14))
        periodo = sem_acento(periodo or "qualquer")
        agora_ = agora()
        livres: dict[str, dict] = {}
        with self._con() as c:
            medicos = c.execute("SELECT id, nome FROM medicos WHERE especialidade=?", (esp,)).fetchall()
            for i in range(dias):
                dia = inicio + timedelta(days=i)
                for m in medicos:
                    ocup = {r[0] for r in c.execute(
                        "SELECT data_hora FROM agendamentos WHERE medico_id=? AND status='ativo' AND data_hora LIKE ?",
                        (m["id"], f"{dia.isoformat()}%"))}
                    for s in self._slots_do_dia(c, m["id"], dia):
                        iso = s.strftime("%Y-%m-%dT%H:%M")
                        if s <= agora_ or iso in ocup:
                            continue
                        if periodo.startswith("manha") and s.hour >= 12:
                            continue
                        if periodo.startswith("tarde") and s.hour < 12:
                            continue
                        livres.setdefault(iso, {"data_hora": iso, "texto": formatar(s), "medico": m["nome"],
                                                "especialidade": esp})
        return [livres[k] for k in sorted(livres)][: max(1, limite)]

    def agendar(self, nome: str, telefone: str, especialidade: str, data_hora: str) -> dict:
        nome = (nome or "").strip()
        tel = normalizar_telefone(telefone)
        if len(nome.split()) < 2:
            raise ErroAgenda("Preciso do nome completo do paciente.")
        if len(tel) not in (10, 11):
            raise ErroAgenda("Telefone inválido. Informe DDD + número.")
        esp = resolver_especialidade(especialidade)
        if not esp:
            raise ErroAgenda(f"Especialidade '{especialidade}' não encontrada.")
        dt = parse_data_hora(data_hora)
        if dt <= agora():
            raise ErroAgenda("Esse horário já passou. Escolha um horário futuro.")
        with self._con() as c:
            medico = self._medico_livre(c, esp, dt)
            if not medico:
                raise ErroAgenda("Esse horário não está mais disponível. Posso listar outros horários?")
            cod = self._novo_codigo(c)
            try:
                c.execute("INSERT INTO agendamentos VALUES(?,?,?,?,?, 'ativo',0,?)",
                          (cod, medico["id"], nome, tel, dt.strftime("%Y-%m-%dT%H:%M"), agora().isoformat()))
            except sqlite3.IntegrityError:
                raise ErroAgenda("Esse horário acabou de ser ocupado. Posso listar outros?") from None
        return self.consultar(codigo=cod)[0]

    def _medico_livre(self, c, esp: str, dt: datetime):
        for m in c.execute("SELECT id, nome FROM medicos WHERE especialidade=? ORDER BY id", (esp,)):
            if dt in self._slots_do_dia(c, m["id"], dt.date()) and not c.execute(
                    "SELECT 1 FROM agendamentos WHERE medico_id=? AND data_hora=? AND status='ativo'",
                    (m["id"], dt.strftime("%Y-%m-%dT%H:%M"))).fetchone():
                return m
        return None

    def _linha(self, c, codigo: str):
        return c.execute("""SELECT a.*, m.nome AS medico, m.especialidade FROM agendamentos a
                            JOIN medicos m ON m.id=a.medico_id WHERE a.codigo=?""", (codigo.strip().upper(),)).fetchone()

    @staticmethod
    def _dict(r) -> dict:
        dt = datetime.fromisoformat(r["data_hora"])
        return {"codigo": r["codigo"], "paciente": r["nome"], "especialidade": r["especialidade"],
                "medico": r["medico"], "data_hora": r["data_hora"], "texto": formatar(dt), "status": r["status"]}

    def consultar(self, codigo: str | None = None, telefone: str | None = None) -> list[dict]:
        with self._con() as c:
            if codigo:
                r = self._linha(c, codigo)
                rows = [r] if r else []
            elif telefone:
                rows = c.execute("""SELECT a.*, m.nome AS medico, m.especialidade FROM agendamentos a
                    JOIN medicos m ON m.id=a.medico_id WHERE a.telefone=? AND a.status='ativo' AND a.demo=0
                    AND a.data_hora>=? ORDER BY a.data_hora""",
                                 (normalizar_telefone(telefone), agora().strftime("%Y-%m-%dT%H:%M"))).fetchall()
            else:
                raise ErroAgenda("Informe o código ou o telefone.")
            if not rows:
                raise ErroAgenda("Não encontrei agendamento com esses dados.")
            return [self._dict(r) for r in rows]

    def remarcar(self, codigo: str, nova_data_hora: str) -> dict:
        dt = parse_data_hora(nova_data_hora)
        if dt <= agora():
            raise ErroAgenda("Esse horário já passou. Escolha um horário futuro.")
        with self._con() as c:
            r = self._linha(c, codigo)
            if not r or r["status"] != "ativo":
                raise ErroAgenda("Agendamento não encontrado ou já cancelado.")
            if dt.strftime("%Y-%m-%dT%H:%M") == r["data_hora"]:
                raise ErroAgenda("A nova data é igual à atual.")
            medico = self._medico_livre(c, r["especialidade"], dt)
            if not medico:
                raise ErroAgenda("Esse horário não está disponível. Posso listar outros?")
            try:
                c.execute("UPDATE agendamentos SET medico_id=?, data_hora=? WHERE codigo=?",
                          (medico["id"], dt.strftime("%Y-%m-%dT%H:%M"), r["codigo"]))
            except sqlite3.IntegrityError:
                raise ErroAgenda("Esse horário acabou de ser ocupado.") from None
        return self.consultar(codigo=codigo)[0]

    def cancelar(self, codigo: str) -> dict:
        with self._con() as c:
            r = self._linha(c, codigo)
            if not r:
                raise ErroAgenda("Agendamento não encontrado.")
            if r["status"] != "ativo":
                raise ErroAgenda("Esse agendamento já estava cancelado.")
            c.execute("UPDATE agendamentos SET status='cancelado' WHERE codigo=?", (r["codigo"],))
        return self.consultar(codigo=codigo)[0]

    def agenda_do_dia(self, dia: str | date | None = None) -> dict:
        """Visão para a barra lateral: consultas do dia (nomes abreviados) e total de vagas livres."""
        d = parse_data(dia) if isinstance(dia, str) else (dia or agora().date())
        with self._con() as c:
            rows = c.execute("""SELECT a.codigo, a.nome, a.data_hora, a.demo, m.nome AS medico, m.especialidade
                FROM agendamentos a JOIN medicos m ON m.id=a.medico_id
                WHERE a.status='ativo' AND a.data_hora LIKE ? ORDER BY a.data_hora, m.nome""", (f"{d.isoformat()}%",)).fetchall()
            total = sum(len(self._slots_do_dia(c, m["id"], d)) for m in c.execute("SELECT id FROM medicos"))
        itens = [{"codigo": r["codigo"], "hora": r["data_hora"][11:16], "paciente": mascarar_nome(r["nome"]),
                  "medico": r["medico"], "especialidade": r["especialidade"], "novo": not r["demo"]} for r in rows]
        return {"data": d.isoformat(), "rotulo": f"{DIAS_PT[d.weekday()]}, {d:%d/%m}",
                "consultas": itens, "vagas_livres": max(0, total - len(itens))}
