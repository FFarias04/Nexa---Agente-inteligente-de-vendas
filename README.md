# Agente Inteligente de Vendas

Projeto de um sistema de atendimento automatizado para lojas de confecção, utilizando IA para processar pedidos e tirar dúvidas via WhatsApp.

## Arquitetura

O sistema é composto pelos seguintes módulos principais:

- `app/db.py`: Configuração da conexão com o banco de dados SQLAlchemy, definição de modelos (Produtos, Pedidos, Itens, Conversas, Logs) e script de seed inicial.
- `app/llm.py`: Integração com modelos de linguagem (Gemini e Ollama) para interpretação de mensagens e extração de intenções em formato JSON.
- `app/fluxo.py`: Máquina de estados em Python puro que controla a lógica de conversas, validações de estoque e processamento de pedidos.
- `app/main.py`: API FastAPI que expõe o endpoint `POST /webhook` para receber e processar mensagens.
- `painel/simulador.py`: Interface Streamlit para simular o comportamento do cliente no WhatsApp (Porta 8501).
- `painel/lojista.py`: Dashboard Streamlit para o lojista acompanhar pedidos, estoque e conversas em atendimento humano (Porta 8502).

## Como Rodar (Windows)

### 1. Preparação
Certifique-se de que o Python está instalado e as dependências estão instaladas:
```powershell
pip install -r requirements.txt
```
Configure as variáveis de ambiente no arquivo `.env`.

### 2. Rodar a API (Backend)
Inicie o servidor FastAPI:
```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Rodar os Painéis (Frontend)
Abra dois terminais diferentes para rodar os simuladores:

**Simulador do Cliente:**
```powershell
streamlit run painel/simulador.py --server.port 8501
```

**Painel do Lojista:**
```powershell
streamlit run painel/lojista.py --server.port 8502
```

### 4. Executar Testes
Para validar o funcionamento dos cenários principais:
```powershell
python testes.py
```
