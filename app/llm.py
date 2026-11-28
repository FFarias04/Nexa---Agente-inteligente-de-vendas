import os
import json
from typing import Dict, Any
from dotenv import load_dotenv
from google import genai
from google.genai import types
import ollama

load_dotenv()

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:12b")

SCHEMA_PADRAO = {
    "intencao": "duvida",
    "produto": None,
    "cor": None,
    "tamanho": None,
    "quantidade": None,
    "confirmacao": None,
    "resposta_duvida": None,
}


def _montar_prompt(mensagem: str, rascunho: dict) -> str:
    return f"""Você é o interpretador de mensagens de uma loja de confecção.
Analise a mensagem do cliente considerando o rascunho atual do pedido e retorne APENAS um JSON válido com estas chaves exatas:
- "intencao": "saudacao" | "duvida" | "montar_pedido" | "caso_complexo"
- "produto": string ou null
- "cor": string ou null
- "tamanho": string ou null
- "quantidade": inteiro ou null
- "confirmacao": "sim" | "nao" | null
- "resposta_duvida": string ou null

Regras:
- Se o cliente apenas cumprimentar (ex: "oi", "olá", "bom dia", "boa tarde", "boa noite", "e aí", "tudo bem?") sem perguntar de produtos nem pedir nada, use "intencao": "saudacao".
- Se o cliente reclamar, pedir reembolso, troca com defeito ou falar com atendente, use "intencao": "caso_complexo".
- Se perguntar preço, cores, tamanhos ou catálogo sem pedir ainda, use "intencao": "duvida".
- Se quiser comprar, escolher item, alterar item ou responder "sim"/"não" para fechar pedido, use "intencao": "montar_pedido".
- Preencha apenas os campos mencionados na mensagem atual (deixe null no que não foi dito agora).

Exemplo 1:
Rascunho atual: {{}}
Mensagem: "Oi, tudo bem?"
Saída JSON:
{{"intencao": "saudacao", "produto": null, "cor": null, "tamanho": null, "quantidade": null, "confirmacao": null, "resposta_duvida": null}}

Exemplo 2:
Rascunho atual: {{}}
Mensagem: "Quero 2 camisetas pretas tamanho M"
Saída JSON:
{{"intencao": "montar_pedido", "produto": "Camiseta Básica", "cor": "Preto", "tamanho": "M", "quantidade": 2, "confirmacao": null, "resposta_duvida": null}}

Exemplo 3:
Rascunho atual: {{"produto": "Camiseta Básica", "cor": "Preto", "tamanho": "M", "quantidade": 2}}
Mensagem: "Sim, pode fechar"
Saída JSON:
{{"intencao": "montar_pedido", "produto": null, "cor": null, "tamanho": null, "quantidade": null, "confirmacao": "sim", "resposta_duvida": null}}

Agora processe:
Rascunho atual: {json.dumps(rascunho, ensure_ascii=False)}
Mensagem: "{mensagem}"
"""


def _normalizar_resposta(dados: dict) -> Dict[str, Any]:
    resultado = SCHEMA_PADRAO.copy()
    for chave in resultado:
        if chave in dados:
            resultado[chave] = dados[chave]
    return resultado


def _chamar_ollama(prompt: str) -> Dict[str, Any]:
    response = ollama.generate(
        model=OLLAMA_MODEL,
        prompt=prompt,
        format="json",
    )
    dados = json.loads(response["response"])
    return _normalizar_resposta(dados)


def _chamar_gemini(prompt: str) -> Dict[str, Any]:
    if not GEMINI_API_KEY or not GEMINI_MODEL:
        raise ValueError("GEMINI_API_KEY ou GEMINI_MODEL não configurados no .env")

    client = genai.Client(api_key=GEMINI_API_KEY)
    modelos = list(dict.fromkeys([GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.7-flash"]))
    ultimo_erro = None

    for modelo in modelos:
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                ),
            )
            dados = json.loads(response.text)
            return _normalizar_resposta(dados)
        except Exception as e:
            ultimo_erro = e

    raise ultimo_erro


def interpretar(mensagem: str, rascunho: dict | None = None) -> Dict[str, Any]:
    rascunho_atual = rascunho or {}
    prompt = _montar_prompt(mensagem, rascunho_atual)

    if LLM_PROVIDER == "gemini":
        try:
            return _chamar_gemini(prompt)
        except Exception as e:
            print(f"[FALLBACK] Falha no Gemini ({e}), usando Ollama...")
            return _chamar_ollama(prompt)

    return _chamar_ollama(prompt)