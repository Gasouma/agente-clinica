"""Publica (ou atualiza) o demo no Hugging Face Spaces.

Uso:
  python scripts/publicar_space.py            # envia o código e grava os secrets lidos do .env
  python scripts/publicar_space.py --codigo   # só envia o código (não mexe nos secrets)

Os valores secretos são lidos do arquivo .env e enviados direto à API do Hugging Face;
nada é impresso na tela.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

RAIZ = Path(__file__).resolve().parent.parent
NOME_SPACE = "agente-clinica-aurora"
SEGREDOS = ["GEMINI_API_KEY", "WHATSAPP_TOKEN", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN"]
VARIAVEIS = ["LLM_PROVIDER", "GEMINI_MODEL", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_GRAPH_VERSION"]
IGNORAR = [".venv", ".env", "data", "__pycache__", ".pytest_cache", "tests", "space", "*.db", ".git"]


def ler_env() -> dict[str, str]:
    arq = RAIZ / ".env"
    vals: dict[str, str] = {}
    if not arq.exists():
        return vals
    for linha in arq.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        v = v.split("#", 1)[0].strip() if not v.strip().startswith(("'", '"')) else v.strip().strip("'\"")
        if v:
            vals[k.strip()] = v
    return vals


def main() -> int:
    so_codigo = "--codigo" in sys.argv
    api = HfApi()
    usuario = api.whoami()["name"]
    repo = f"{usuario}/{NOME_SPACE}"
    api.create_repo(repo, repo_type="space", space_sdk="docker", exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        destino = Path(tmp) / "space"
        shutil.copytree(RAIZ, destino, ignore=shutil.ignore_patterns(*IGNORAR))
        shutil.copy(RAIZ / "space" / "README.md", destino / "README.md")
        api.upload_folder(repo_id=repo, repo_type="space", folder_path=str(destino),
                          commit_message="Atualiza demo")

    if not so_codigo:
        env = ler_env()
        env.setdefault("LLM_PROVIDER", "gemini" if env.get("GEMINI_API_KEY") else "fake")
        for k in SEGREDOS:
            if env.get(k):
                api.add_space_secret(repo, k, env[k])
        for k in VARIAVEIS:
            if env.get(k):
                api.add_space_variable(repo, k, env[k])
        print("Secrets gravados:", ", ".join(k for k in SEGREDOS if env.get(k)) or "nenhum")

    sub = f"{usuario}-{NOME_SPACE}".lower().replace("_", "-")
    print(f"Space:   https://huggingface.co/spaces/{repo}")
    print(f"Demo:    https://{sub}.hf.space/")
    print(f"Webhook: https://{sub}.hf.space/webhook/whatsapp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
