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

with st.sidebar:
    st.header("Configurações")
    if st.button("Novo Cliente"):
        st.session_state.telefone = f"55119{random.randint(10000000, 99999999)}"
        st.session_state.historico = []
        st.rerun()
    st.write(f"Telefone atual: **{st.session_state.telefone}**")

for msg in st.session_state.historico:
    with st.chat_message("user" if msg["role"] == "cliente" else "assistant"):
        st.write(msg["texto"])

mensagem_usuario = st.chat_input("Digite sua mensagem aqui...")

if mensagem_usuario:
    with st.chat_message("user"):
        st.write(mensagem_usuario)
    st.session_state.historico.append({"role": "cliente", "texto": mensagem_usuario})

    try:
        response = requests.post(
            f"{API_URL}/webhook",
            json={"telefone": st.session_state.telefone, "texto": mensagem_usuario},
            timeout=120
        )
        response.raise_for_status()
        dados = response.json()

        resposta_bot = dados.get("resposta", "Desculpe, não entendi.")
        with st.chat_message("assistant"):
            st.write(resposta_bot)
        st.session_state.historico.append({"role": "assistente", "texto": resposta_bot})
        st.rerun()

    except Exception as e:
        st.error(f"Erro ao conectar com a API: {e}")