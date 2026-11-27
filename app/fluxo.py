import json
from sqlalchemy.orm import Session
from app.db import Produto, Pedido, ItemPedido, Conversa, Log
from app.llm import interpretar


def processar_fluxo(db: Session, telefone: str, texto: str) -> str:
    # 1. Obter ou criar conversa
    conversa = db.query(Conversa).filter(Conversa.telefone == telefone).first()
    if not conversa:
        conversa = Conversa(telefone=telefone, estado="inicio", rascunho="{}")
        db.add(conversa)
        db.commit()
        db.refresh(conversa)

    # 2. Verificar atendimento humano
    if conversa.atendimento_humano:
        return "Atendente humano já foi acionado para esta conversa."

    rascunho_dict = json.loads(conversa.rascunho or "{}")
    resultado_llm = interpretar(texto, rascunho_dict)
    intencao = resultado_llm.get("intencao")
    confirmacao = resultado_llm.get("confirmacao")
    texto_limpo = texto.strip().lower()

    # 3. Caso complexo tem prioridade máxima em qualquer estado
    if intencao == "caso_complexo":
        conversa.atendimento_humano = True
        db.add(Log(telefone=telefone, evento="TRANSFERENCIA", detalhes=f"Caso complexo: {texto}"))
        db.commit()
        return "Sua solicitação requer atendimento especializado. Estou transferindo você para um atendente humano."

    # 4. Se já está aguardando confirmação, trata o Sim/Não ANTES de montar pedido de novo
    if conversa.estado == "aguardando_confirmacao":
        if confirmacao == "sim" or texto_limpo in ["sim", "s", "confirmo", "pode fechar", "ok"]:
            prod = db.query(Produto).filter(
                Produto.nome.ilike(f"%{rascunho_dict['produto']}%"),
                Produto.cor.ilike(f"%{rascunho_dict['cor']}%"),
                Produto.tamanho.ilike(f"%{rascunho_dict['tamanho']}%")
            ).first()

            qtd = int(rascunho_dict["quantidade"])
            if not prod or prod.estoque < qtd:
                conversa.estado = "inicio"
                conversa.rascunho = "{}"
                db.commit()
                return "Ops, esse item acabou no estoque enquanto fechávamos. Vamos refazer o pedido?"

            prod.estoque -= qtd
            total = prod.preco * qtd

            novo_pedido = Pedido(telefone=telefone, total=total, status="confirmado")
            db.add(novo_pedido)
            db.flush()

            item = ItemPedido(
                pedido_id=novo_pedido.id,
                produto_id=prod.id,
                quantidade=qtd,
                preco_unitario=prod.preco
            )
            db.add(item)
            db.add(Log(telefone=telefone, evento="PEDIDO_CONFIRMADO", detalhes=f"Pedido #{novo_pedido.id} - R${total:.2f}"))

            conversa.estado = "inicio"
            conversa.rascunho = "{}"
            db.commit()
            return f"Pedido #{novo_pedido.id} confirmado com sucesso! Total: R${total:.2f}. Obrigado pela compra!"

        if confirmacao == "nao" or texto_limpo in ["não", "nao", "n", "cancelar"]:
            conversa.estado = "inicio"
            conversa.rascunho = "{}"
            db.add(Log(telefone=telefone, evento="PEDIDO_CANCELADO", detalhes="Cliente recusou o resumo."))
            db.commit()
            return "Pedido cancelado. O que você gostaria de pedir ou alterar?"

    # 5. Dúvida sobre catálogo/preços
    if intencao == "duvida":
        produto_nome = resultado_llm.get("produto")
        if produto_nome:
            produtos = db.query(Produto).filter(Produto.nome.ilike(f"%{produto_nome}%")).all()
            if produtos:
                linhas = [f"- {p.nome} ({p.cor}, Tam {p.tamanho}): R${p.preco:.2f} (Estoque: {p.estoque})" for p in produtos]
                resposta = "Encontrei estas opções:\n" + "\n".join(linhas)
            else:
                resposta = f"Não encontrei '{produto_nome}' no catálogo."
        else:
            produtos = db.query(Produto).limit(5).all()
            linhas = [f"- {p.nome} ({p.cor}/{p.tamanho}): R${p.preco:.2f}" for p in produtos]
            resposta = "Alguns itens do nosso catálogo:\n" + "\n".join(linhas)

        db.add(Log(telefone=telefone, evento="DUVIDA", detalhes=f"Pergunta: {texto}"))
        db.commit()
        return resposta

    # 6. Montar pedido
    if intencao == "montar_pedido":
        for chave in ["produto", "cor", "tamanho", "quantidade"]:
            if resultado_llm.get(chave) is not None:
                rascunho_dict[chave] = resultado_llm.get(chave)

        conversa.rascunho = json.dumps(rascunho_dict, ensure_ascii=False)
        db.commit()

        campos_obrigatorios = ["produto", "cor", "tamanho", "quantidade"]
        faltantes = [f for f in campos_obrigatorios if rascunho_dict.get(f) is None]

        if faltantes:
            conversa.estado = "coletando"
            db.add(Log(telefone=telefone, evento="COLETANDO", detalhes=f"Faltam: {faltantes}"))
            db.commit()
            return f"Para completar seu pedido, por favor informe: {', '.join(faltantes)}."

        prod_nome = rascunho_dict["produto"]
        cor_alvo = rascunho_dict["cor"]
        tam_alvo = rascunho_dict["tamanho"]
        qtd_alvo = int(rascunho_dict["quantidade"])

        prod = db.query(Produto).filter(
            Produto.nome.ilike(f"%{prod_nome}%"),
            Produto.cor.ilike(f"%{cor_alvo}%"),
            Produto.tamanho.ilike(f"%{tam_alvo}%")
        ).first()

        if not prod:
            conversa.estado = "coletando"
            db.commit()
            return f"Não encontrei {prod_nome} na cor {cor_alvo} e tamanho {tam_alvo}. Quer tentar outra cor ou tamanho?"

        if prod.estoque < qtd_alvo:
            outras_opcoes = db.query(Produto).filter(
                Produto.nome.ilike(f"%{prod_nome}%"),
                Produto.estoque > 0
            ).all()
            sugestoes = ", ".join([f"{p.cor}/{p.tamanho}" for p in outras_opcoes]) or "nenhuma no momento"
            conversa.estado = "coletando"
            db.commit()
            return f"Sem estoque suficiente de {prod.nome} ({cor_alvo}/{tam_alvo}). Disponíveis: {sugestoes}."

        total = prod.preco * qtd_alvo
        conversa.estado = "aguardando_confirmacao"
        db.add(Log(telefone=telefone, evento="AGUARDANDO_CONFIRMACAO", detalhes=f"{prod.nome} x{qtd_alvo} = R${total:.2f}"))
        db.commit()
        return f"Resumo do pedido: {prod.nome} ({prod.cor} / {prod.tamanho}) x {qtd_alvo} = R${total:.2f}. Confirma o pedido? (Responda 'Sim' ou 'Não')"

    db.commit()
    return "Como posso ajudar? Você pode pedir algum produto ou tirar dúvidas sobre preços."