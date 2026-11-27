import streamlit as st
import requests
import random
import os
from dotenv import load_dotenv

load_dotenv()
API_URL = os.getenv("API_URL")

st.set_page_config(page_title="Simulador de WhatsApp", page_icon="💬")
st.title("💬 Simulador de WhatsApp")

if "telefone" not in st.session_state:
    st.session_state.telefone = f"55119{random.randint(10000000, 99999999)}"

if "historico" not in st.session_state:
    st.session_state.historico = []

st.info(f"Simulando como: **{st.session_state.telefone}**")

for msg in st.session_state.historico:
    role = "👤 Cliente" if msg["role"] == "cliente" else "🤖 Assistente"
    st.markdown(f"**{role}:** {msg['texto']}")

mensagem_usuario = st.chat_input("Digite sua mensagem aqui...")

if mensagem_usuario:
    st.session_state.historico.append({"role": "cliente", "texto": mensagem_usuario})

    try:
        response = requests.post(
            f"{API_URL}/webhook",
            json={"telefone": st.session_state.telefone, "texto": mensagem_usuario},
            timeout=60
        )
        response.raise_for_status()
        dados = response.json()

        resposta_bot = dados.get("resposta", "Desculpe, não entendi.")
        st.session_state.historico.append({"role": "assistente", "texto": resposta_bot})
        st.rerun()

    except Exception as e:
        st.error(f"Erro ao conectar com a API: {e}")