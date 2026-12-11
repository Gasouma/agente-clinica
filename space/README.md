---
title: Agente de atendimento para clínica
emoji: 🩺
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Demo de agente que agenda consultas (clínica fictícia)
---

Demonstração de um agente de atendimento para clínica fictícia: tira dúvidas, mostra horários livres,
agenda, remarca e cancela consultas. Defina `LLM_PROVIDER=gemini` e o secret `GEMINI_API_KEY` nas
configurações do Space. No deploy, este arquivo vira o `README.md` na raiz do repositório do Space.
