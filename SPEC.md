# SPEC - Agente Inteligente de Vendas

Construa o projeto "Agente Inteligente de Vendas" em Python, POR ETAPAS.
Ao fim de cada etapa, crie/atualize o `requirements.txt`, rode um teste e pare para mostrar o resultado. Nunca avance de etapa sem permissão.

## Regras de Arquitetura
- Nenhuma URL fixa (`localhost`, `127.0.0.1`) ou caminho absoluto (`C:\...`) no código. Leia tudo do `.env` usando `python-dotenv`.
- Código simples, modular e comentado em português.

## Stack
- Backend: FastAPI + Uvicorn
- Banco de dados: SQLAlchemy lendo `DATABASE_URL` do `.env` (padrão SQLite, compatível com PostgreSQL).
- Interfaces: Streamlit (dois apps separados: simulador do cliente e painel do lojista).
- IA (`app/llm.py`): função `interpretar(mensagem: str, rascunho: dict) -> dict` selecionando o provedor por `LLM_PROVIDER` no `.env`:
  - `"gemini"`: SDK `google-genai`, modelo definido em `GEMINI_MODEL`, forçando resposta em JSON.
  - `"ollama"`: biblioteca `ollama`, modelo definido em `OLLAMA_MODEL` (`gemma4:12b`), usando `format="json"`.
  - Fallback automático: se `LLM_PROVIDER=gemini` falhar (erro de rede ou cota 429), chamar o Ollama automaticamente e registrar o fallback na tabela `logs`.

## Estrutura de Pastas
- `app/db.py`: conexão SQLAlchemy, modelos e seed inicial.
- `app/llm.py`: integração Gemini + Ollama com saída JSON padronizada.
- `app/fluxo.py`: máquina de estados em Python puro.
- `app/main.py`: API FastAPI com endpoint `POST /webhook`.
- `painel/simulador.py`: chat Streamlit simulando WhatsApp (gera um telefone aleatório único na `st.session_state` para cada aba/usuário).
- `painel/lojista.py`: dashboard Streamlit mostrando pedidos, itens, conversas em atendimento humano e logs.
- `testes.py`: script automatizado testando os 5 cenários principais.

## Banco de Dados (`app/db.py`)
Tabelas:
1. `produtos`: `id`, `nome`, `cor`, `tamanho`, `preco` (float), `estoque` (int).
2. `pedidos`: `id`, `telefone`, `total` (float), `status`, `criado_em`.
3. `itens_pedido`: `id`, `pedido_id`, `produto_id`, `quantidade`, `preco_unitario`.
4. `conversas`: `telefone` (PK), `estado` (`inicio` | `coletando` | `aguardando_confirmacao`), `rascunho` (JSON/texto), `atendimento_humano` (bool, padrão False).
5. `logs`: `id`, `telefone`, `evento`, `detalhes`, `criado_em`.

Seed: inserir 10 produtos de confecção variados (camisetas, calças, moletons com cores, tamanhos e preços distintos), incluindo pelo menos 1 produto com `estoque = 0` para testes.

## Fluxo da Máquina de Estados (`app/fluxo.py` e `POST /webhook`)
O LLM apenas classifica e extrai dados; o código Python controla todas as decisões:
1. `POST /webhook` recebe `{"telefone": str, "texto": str}`.
2. Se a conversa já tiver `atendimento_humano = True`, não chama o LLM e retorna aviso de que um atendente humano já foi acionado.
3. Chama `interpretar(texto, rascunho)` que retorna sempre o JSON:
   `{"intencao": "duvida" | "montar_pedido" | "caso_complexo", "produto": str|null, "cor": str|null, "tamanho": str|null, "quantidade": int|null, "confirmacao": "sim"|"nao"|null, "resposta_duvida": str|null}`
   *(Incluir 2 exemplos few-shot no prompt do sistema para garantir JSON válido no Gemma).*
4. Se `intencao == "caso_complexo"`: marca `atendimento_humano = True`, grava log e responde informando transferência para atendente humano.
5. Se `intencao == "duvida"`: consulta catálogo/preços no banco e responde com base nos produtos reais cadastrados.
6. Se `intencao == "montar_pedido"`:
   - Atualiza o `rascunho` da conversa apenas com os campos novos que não vieram `null`.
   - Se faltar `produto`, `cor`, `tamanho` ou `quantidade`: muda estado para `coletando` e pergunta SOMENTE os campos que faltam.
   - Quando todos os 4 campos estiverem preenchidos: verifica estoque no banco.
     - Sem estoque suficiente: informa indisponibilidade e sugere outras cores/tamanhos disponíveis desse produto.
     - Com estoque suficiente: calcula total, mostra resumo e muda estado para `aguardando_confirmacao` pedindo confirmação ("Sim" ou "Não").
   - Se o estado já era `aguardando_confirmacao`:
     - Se `confirmacao == "sim"`: desconta do estoque, grava em `pedidos` e `itens_pedido`, limpa o `rascunho`, volta estado para `inicio` e confirma o pedido.
     - Se `confirmacao == "nao"`: limpa o `rascunho`, volta estado para `inicio` e pergunta o que o cliente gostaria de mudar.
7. Gravar todo evento importante na tabela `logs`.

## Etapas de Construção
- **Etapa 1:** `app/db.py` + seed dos 10 produtos + script rápido listando os produtos no terminal.
- **Etapa 2:** `app/llm.py` + teste isolado enviando 3 frases e imprimindo o JSON retornado.
- **Etapa 3:** `app/fluxo.py` + `app/main.py` (`POST /webhook`).
- **Etapa 4:** `painel/simulador.py` (chat Streamlit).
- **Etapa 5:** `painel/lojista.py` (painel administrativo Streamlit).
- **Etapa 6:** `testes.py` (5 cenários: pedido completo, pedido faltando cor, produto sem estoque, dúvida de preço, reclamação/caso complexo) + `README.md`.