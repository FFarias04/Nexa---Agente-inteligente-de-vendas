import os
import sys
import streamlit as st
import pandas as pd

# Garante que a pasta raiz do projeto esteja no path para importar app/db.py
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import SessionLocal, Produto, Pedido, ItemPedido, Conversa, Log

st.set_page_config(page_title="Painel do Lojista", page_icon="📊", layout="wide")

col_titulo, col_botao = st.columns([4, 1])
with col_titulo:
    st.title("📊 Painel Administrativo do Lojista")
with col_botao:
    st.write("")
    if st.button("🔄 Atualizar Dados", use_container_width=True):
        st.rerun()

db = SessionLocal()

try:
    produtos = db.query(Produto).all()
    mapa_produtos = {p.id: f"{p.nome} ({p.cor}/{p.tamanho})" for p in produtos}

    # 1. Pedidos Realizados
    st.header("📦 Pedidos Realizados")
    pedidos = db.query(Pedido).order_by(Pedido.id.desc()).all()
    if pedidos:
        data_pedidos = []
        for p in pedidos:
            itens = db.query(ItemPedido).filter(ItemPedido.pedido_id == p.id).all()
            itens_str = ", ".join(
                [f"{mapa_produtos.get(i.produto_id, f'ID {i.produto_id}')} (x{i.quantidade})" for i in itens]
            )
            data_val = getattr(p, "criado_em", None) or getattr(p, "data_criacao", None)
            data_pedidos.append({
                "ID": p.id,
                "Telefone": p.telefone,
                "Itens": itens_str,
                "Total (R$)": f"{p.total:.2f}",
                "Status": p.status,
                "Data": data_val.strftime("%d/%m/%Y %H:%M") if data_val else "N/A",
            })
        st.dataframe(pd.DataFrame(data_pedidos), use_container_width=True)

        pedidos_confirmados = [p for p in pedidos if p.status == "confirmado"]
        if pedidos_confirmados:
            col_sel, col_btn, _ = st.columns([2, 1, 2], vertical_alignment="bottom")
            opcoes = {f"Pedido #{p.id} - {p.telefone} (R${p.total:.2f})": p.id for p in pedidos_confirmados}
            escolhido = col_sel.selectbox("Atualizar status de envio:", list(opcoes.keys()))
            if col_btn.button("🚚 Marcar como Enviado", use_container_width=True):
                ped = db.query(Pedido).filter(Pedido.id == opcoes[escolhido]).first()
                if ped:
                    ped.status = "enviado"
                    db.add(Log(telefone=ped.telefone, evento="PEDIDO_ENVIADO", detalhes=f"Pedido #{ped.id} marcado como enviado."))
                    db.commit()
                    st.rerun()
    else:
        st.info("Nenhum pedido registrado ainda.")

    # 2. Conversas em Atendimento Humano
    st.header("👤 Conversas em Atendimento Humano")
    conversas_humano = db.query(Conversa).filter(Conversa.atendimento_humano == True).all()
    if conversas_humano:
        df_humano = pd.DataFrame([
            {
                "Telefone": c.telefone,
                "Estado": c.estado,
                "Rascunho": c.rascunho,
            }
            for c in conversas_humano
        ])
        st.dataframe(df_humano, use_container_width=True)
    else:
        st.info("Nenhuma conversa aguardando atendimento humano no momento.")

    # 3. Estoque Atual
    st.header("👕 Estoque Atual de Produtos")
    if produtos:
        df_estoque = pd.DataFrame([
            {
                "ID": p.id,
                "Produto": p.nome,
                "Cor": p.cor,
                "Tamanho": p.tamanho,
                "Preço (R$)": f"{p.preco:.2f}",
                "Estoque": p.estoque,
            }
            for p in produtos
        ])
        st.dataframe(df_estoque, use_container_width=True)
    else:
        st.info("Nenhum produto cadastrado.")

    # 4. Logs do Sistema
    st.header("📜 Logs do Sistema")
    logs = db.query(Log).order_by(Log.id.desc()).limit(50).all()
    if logs:
        data_logs = []
        for l in logs:
            data_log = getattr(l, "criado_em", None) or getattr(l, "data_criacao", None)
            data_logs.append({
                "ID": l.id,
                "Telefone": l.telefone,
                "Evento": l.evento,
                "Detalhes": l.detalhes,
                "Data": data_log.strftime("%d/%m/%Y %H:%M:%S") if data_log else "N/A",
            })
        st.dataframe(pd.DataFrame(data_logs), use_container_width=True)
    else:
        st.info("Nenhum log registrado.")

finally:
    db.close()