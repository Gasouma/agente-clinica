"""Confere, sem rede, que o histórico vira conteúdos válidos do SDK do Gemini."""
import json

from app.agente import FERRAMENTAS


def test_conversao_para_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa")
    from app.llm import GeminiLLM
    from google.genai import types
    llm = GeminiLLM()
    msgs = [{"role": "user", "content": "oi"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "name": "buscar_informacao", "args": {"pergunta": "x"}},
                                                               {"id": "2", "name": "cancelar", "args": {"codigo": "A"}}]},
            {"role": "tool", "tool_call_id": "1", "name": "buscar_informacao", "content": json.dumps({"trechos": []})},
            {"role": "tool", "tool_call_id": "2", "name": "cancelar", "content": json.dumps({"erro": "x"})}]
    c = llm._conteudos(msgs)
    assert [x.role for x in c] == ["user", "model", "user"] and len(c[2].parts) == 2
    for t in FERRAMENTAS:
        types.FunctionDeclaration(name=t["name"], description=t["description"], parameters_json_schema=t["parameters"])
