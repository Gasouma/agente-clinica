# Aurora — agente de atendimento para clínicas

Um assistente que atende seus pacientes no WhatsApp a qualquer hora, tira as dúvidas mais comuns e marca, remarca e cancela consultas direto na agenda. A recepção deixa de repetir as mesmas respostas o dia inteiro, e o paciente deixa de esperar o horário comercial para conseguir uma vaga.

Demo ao vivo: https://agente-clinica-aurora.onrender.com (clínica fictícia; no plano gratuito o primeiro acesso pode demorar até 1 minuto)

![Demonstração do agente](docs/preview.png)

## O que ele faz

- **Atende 24 horas no WhatsApp.** Responde fora do expediente, no fim de semana e em horário de pico, sem fila.
- **Agenda sem sobrecarregar a secretária.** Consulta os horários livres reais, pede nome e telefone, repete os dados para confirmação e só então grava. O paciente recebe um código do agendamento.
- **Remarca e cancela pelo código ou pelo telefone**, sem ligação e sem troca de mensagens com a recepção.
- **Ajuda a reduzir faltas.** O paciente fica com o código e remarca ou cancela em segundos, em vez de simplesmente não aparecer. Lembretes automáticos não fazem parte desta demo (veja "Contrate").
- **Responde dúvidas com base no que a clínica escreveu**: horário, endereço, convênios, valores, documentos, preparo de exames, política de cancelamento. Se a informação não está no FAQ, ele diz que não sabe em vez de inventar.
- **Funciona também como chat na web**, para colocar no site da clínica.

## Personalize para a sua marca

O mesmo agente muda de identidade em segundos: 5 temas prontos, nome da clínica, cor principal e logo. Clique em **Personalizar** no topo da demo, escolha e copie o link. As mudanças valem na hora e o agente passa a se apresentar com o nome escolhido.

| Aurora | Clássico | Sorriso |
|---|---|---|
| ![Aurora](docs/temas/aurora.png) | ![Clássico](docs/temas/classico.png) | ![Sorriso](docs/temas/sorriso.png) |
| **Essência** | **Noturno** | **No celular (375 px)** |
| ![Essência](docs/temas/essencia.png) | ![Noturno](docs/temas/noturno.png) | ![Celular](docs/temas/mobile-375.png) |

Exemplo de link personalizado (abrir o link aplica tudo):

```
http://localhost:8000/?tema=essencia&marca=Cl%C3%ADnica%20Bem-Estar&cor=%23a5655a&logo=https%3A%2F%2Fexemplo.com%2Flogo.png
```

Parâmetros: `tema` (`aurora`, `classico`, `sorriso`, `essencia`, `noturno`), `marca` (até 40 caracteres: letras, números, espaço e `& . - '`), `cor` (`#RRGGBB`) e `logo` (somente `https`; se a imagem não carregar, aparece a inicial da marca).

## Como funciona

```mermaid
flowchart LR
    A[Paciente no WhatsApp<br/>WhatsApp Cloud API] --> C[FastAPI]
    B[Chat web] --> C
    C --> D[Agente com ferramentas]
    D --> E[(Agenda SQLite)]
    D --> F[FAQ com busca BM25]
    D <--> G[LLM: Gemini<br/>ou Ollama local]
```

O agente recebe a mensagem, decide qual ferramenta usar (buscar no FAQ, listar horários, agendar, remarcar, cancelar, consultar agendamento) e monta a resposta com o resultado. Horários nunca são inventados: vêm sempre da agenda. A cada mensagem são feitas no máximo 6 rodadas de ferramentas, e cada sessão guarda as últimas 30 mensagens.

## Tecnologias

Python 3.12, FastAPI, SQLite, rank-bm25 (busca no FAQ), Google Gemini (`google-genai`) ou Ollama (modelo local), WhatsApp Cloud API (Meta), Docker, Hugging Face Spaces. O projeto tem 34 testes automatizados com pytest.

## Rodar localmente

Requisitos: Windows, Python 3.12 ou superior, PowerShell.

1. Crie o ambiente virtual e instale as dependências.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
```

2. Copie `.env.example` para `.env` e preencha o que for usar. O `.env` nunca deve ser versionado.

3. Suba o servidor.

```powershell
scripts\rodar_local.ps1
```

O chat abre em http://localhost:8000. Para rodar os testes: `.venv\Scripts\python -m pytest -q`.

O modo do modelo é escolhido pela variável `LLM_PROVIDER`:

| Valor | O que usa | O que precisa |
|---|---|---|
| `gemini` | API do Google Gemini | `GEMINI_API_KEY` (e, se quiser trocar o modelo, `GEMINI_MODEL`) |
| `ollama` | Modelo rodando na sua máquina | Ollama instalado e o modelo baixado; `OLLAMA_URL` e `OLLAMA_MODEL` (padrão: `http://localhost:11434` e `qwen3:8b`) |
| `fake` | Roteiro por regras, sem rede e sem IA | Nada. Serve para testes e para ver o fluxo offline |

Se `LLM_PROVIDER` ficar vazio, o script usa `fake`.

## Publicar

O projeto já vem com `Dockerfile` pronto para Hugging Face Spaces (porta 7860, usuário não-root). Você precisa de uma conta no Hugging Face, de um token com permissão de escrita e, para o modo real, de uma chave do Gemini.

```powershell
scripts\configurar.ps1
```

O script faz o login no Hugging Face, pede as chaves (a digitação fica oculta), grava o `.env` local, cria o Space `agente-clinica-aurora` e publica o código, enviando as chaves como secrets do Space. No final ele mostra a URL do demo e a URL do webhook do WhatsApp.

Para atualizar só o código, sem mexer nas chaves:

```powershell
.venv\Scripts\python scripts\publicar_space.py --codigo
```

## WhatsApp

A integração usa a WhatsApp Cloud API oficial da Meta. As mensagens de teste com o número de teste da Meta não têm custo; para usar um número próprio em produção, as tarifas da Meta se aplicam.

1. Em developers.facebook.com, crie um app do tipo Business e adicione o produto WhatsApp.
2. Use o número de teste que a Meta fornece e adicione seu próprio número à lista de destinatários.
3. Gere um token permanente: crie um usuário do sistema (System User) no Gerenciador de Negócios, atribua o app a ele e gere o token com as permissões do WhatsApp. O token temporário expira em 24 horas.
4. Rode `scripts\configurar.ps1`. Ele pede o token, o Phone number ID e o App Secret, e gera o token de verificação (`WHATSAPP_VERIFY_TOKEN`), que aparece no final.
5. No painel da Meta, em WhatsApp, Configuração, Webhook, informe como URL de callback a URL do Space seguida de `/webhook/whatsapp` e o token de verificação gerado pelo script. Clique em Verificar e salvar.
6. Assine o campo `messages`.

Para testar o webhook sem publicar, `scripts\tunel.ps1` abre um túnel do Cloudflare para a porta 8000 e mostra a URL a colar na Meta (requer `cloudflared`).

## Segurança e LGPD

- Não dá diagnóstico, não indica remédio nem tratamento.
- Ao notar sinais de urgência (dor no peito, falta de ar, desmaio, sangramento intenso), orienta ligar para o 192 (SAMU) ou ir ao pronto-socorro, e não tenta agendar.
- O telefone do paciente nunca é exibido na interface; a agenda mostra só nomes abreviados.
- A assinatura de cada chamada do webhook (`X-Hub-Signature-256`) é validada com o App Secret. Sem assinatura válida, a requisição é recusada.
- Limite de taxa: 20 mensagens a cada 10 minutos por IP no chat web e 60 a cada 10 minutos por telefone no WhatsApp. Mensagens do chat web têm no máximo 500 caracteres.
- Reenvios do webhook pela Meta são ignorados (cada mensagem é processada uma vez).
- Chaves e tokens ficam só em variáveis de ambiente (`.env` local e secrets do Space), nunca no código nem na imagem Docker.
- O texto da conversa é enviado ao provedor do modelo. Para manter os dados dentro da sua infraestrutura, use o modo `ollama`. Em uma clínica real, a base legal, o aviso de privacidade e o contrato com o provedor precisam ser definidos junto com o responsável pela LGPD da clínica.

## Limites

- Esta é uma demonstração com clínica e dados fictícios. A agenda de exemplo é recriada quando o serviço reinicia.
- As sessões de conversa ficam em memória e se perdem ao reiniciar.
- O Space gratuito do Hugging Face dorme quando fica ocioso; o primeiro acesso depois disso pode demorar.
- Não há integração com prontuário ou sistema de gestão, nem lembretes automáticos.

## Contrate

Adapto o agente para a sua clínica ou consultório:

- integração com a sua agenda ou sistema de gestão, ou com o Google Calendar;
- FAQ, especialidades, profissionais e regras de horário da sua clínica;
- lembretes de consulta por WhatsApp;
- publicação no seu próprio servidor ou conta.

## Quer um agente assim?

Fale com Gabriel Martins: [WhatsApp +55 27 99994-1688](https://wa.me/5527999941688) ou [sgabrielm2001@hotmail.com](mailto:sgabrielm2001@hotmail.com).

Manter acordado: o workflow `.github/workflows/manter-acordado.yml` consulta `/health` a cada 10 minutos para o Render gratuito não dormir (o GitHub pausa crons após 60 dias sem commits no repositório).

## Licença

Todos os direitos reservados. O código é público apenas para avaliação técnica. Veja o arquivo `LICENSE`.
