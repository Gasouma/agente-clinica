"""Busca simples no FAQ (BM25, sem GPU)."""
from __future__ import annotations

import re
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.agenda import sem_acento

FAQ_PATH = Path(__file__).resolve().parent / "conhecimento" / "faq.md"
_PARADAS = {"a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "em", "no", "na", "um", "uma", "para", "por",
            "com", "que", "se", "eu", "meu", "minha", "voces", "vcs", "qual", "quais", "como", "sao", "ha", "tem",
            "posso", "preciso", "e", "ou", "ao", "aos", "quanto", "quando", "onde"}


def _tokens(texto: str) -> list[str]:
    palavras = re.findall(r"[a-z0-9]+", sem_acento(texto))
    # remove plural simples ("convenios" -> "convenio") para casar singular/plural
    return [p[:-1] if len(p) > 3 and p.endswith("s") else p for p in palavras if p not in _PARADAS]


def carregar_faq(caminho: Path = FAQ_PATH) -> list[dict]:
    texto = caminho.read_text(encoding="utf-8")
    itens = []
    for bloco in re.split(r"^## ", texto, flags=re.M)[1:]:
        pergunta, _, resposta = bloco.partition("\n")
        itens.append({"pergunta": pergunta.strip(), "resposta": resposta.strip()})
    return itens


class BuscadorFAQ:
    def __init__(self, caminho: Path = FAQ_PATH):
        self.itens = carregar_faq(caminho)
        # a pergunta pesa mais: aparece duas vezes no documento indexado
        self.bm25 = BM25Okapi([_tokens(f"{i['pergunta']} {i['pergunta']} {i['resposta']}") for i in self.itens])

    def buscar(self, pergunta: str, k: int = 3) -> list[dict]:
        toks = _tokens(pergunta)
        if {"abre", "abrem", "fecha", "funciona"} & set(toks):  # sinônimos de "horário de funcionamento"
            toks += ["horario", "funcionamento"]
        if not toks:
            return []
        scores = self.bm25.get_scores(toks)
        ordem = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [self.itens[i] for i in ordem if scores[i] > 0]
