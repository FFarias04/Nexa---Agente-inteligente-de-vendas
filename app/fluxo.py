import json
import unicodedata
from sqlalchemy.orm import Session
from app.db import Produto, Pedido, ItemPedido, Conversa, Log
from app.llm import interpretar


def normalizar(texto: str) -> str:
    if not texto:
        return ""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", str(texto))
        if unicodedata.category(c) != "Mn"
    )
    return sem_acento.lower().strip()


def cor_bate(cor_banco: str, cor_cliente: str) -> bool:
    b = normalizar(cor_banco)
    c = normalizar(cor_cliente)
    if not b or not c:
        return False
    if c in b or b in c:
        return True
    return len(b) >= 4 and len(c) >= 4 and b[:4] == c[:4]


def limpar_tamanho(tam: str) -> str:
    t = normalizar(tam)
    for prefixo in ["tamanho ", "tam. ", "tam ", "numero ", "num. ", "num "]:
        if t.startswith(prefixo):
            t = t[len(prefixo):].strip()
    return t

def nome_bate(nome_banco: str, nome_cliente: str) -> bool:
    b = normalizar(nome_banco)
    c = normalizar(nome_cliente)
    if not b or not c:
        return False
    if c in b or b in c:
        return True
    tokens_b = {p.rstrip("s") for p in b.split() if p}
    tokens_c = {p.rstrip("s") for p in c.split() if p}
    return bool(tokens_c) and tokens_c.issubset(tokens_b)


def buscar_produtos_por_nome(db: Session, nome: str):
    return [p for p in db.query(Produto).all() if nome_bate(p.nome, nome)]


def buscar_produto_exato(db: Session, nome: str, cor: str, tamanho: str):
    tam_alvo = limpar_tamanho(tamanho)
    for p in db.query(Produto).all():
        if (
            nome_bate(p.nome, nome)
            and cor_bate(p.cor, cor)
            and limpar_tamanho(p.tamanho) == tam_alvo
        ):
            return p
    return None

def processar_fluxo(db: Session, telefone: str, texto: str) -> str:
    conversa = db.query(Conversa).filter(Conversa.telefone == telefone).first()
    if not conversa:
        conversa = Conversa(telefone=telefone, estado="inicio", rascunho="{}")
        db.add(conversa)
        db.commit()
        db.refresh(conversa)

    if conversa.atendimento_humano:
        return "Atendente humano já foi acionado para esta conversa."

    rascunho_dict = json.loads(conversa.rascunho or "{}")
    resultado_llm = interpretar(texto, rascunho_dict)
    intencao = resultado_llm.get("intencao")
    confirmacao = resultado_llm.get("confirmacao")
    texto_limpo = texto.strip().lower()

    saudacoes = ["oi", "ola", "olá", "bom dia", "boa tarde", "boa noite", "e ai", "e aí", "opa", "salve", "tudo bem", "tudo bem?"]
    if intencao == "saudacao" or (conversa.estado == "inicio" and texto_limpo in saudacoes):
        db.add(Log(telefone=telefone, evento="SAUDACAO", detalhes=f"Saudação: {texto}"))
        db.commit()
        return "Olá! Bem-vindo à nossa loja! Posso te mostrar nosso catálogo, informar preços ou anotar seu pedido. Como posso ajudar?"

    if intencao == "caso_complexo":
        conversa.atendimento_humano = True
        db.add(Log(telefone=telefone, evento="TRANSFERENCIA", detalhes=f"Caso complexo: {texto}"))
        db.commit()
        return "Sua solicitação requer atendimento especializado. Estou transferindo você para um atendente humano."

    if conversa.estado == "aguardando_confirmacao":
        if confirmacao == "sim" or texto_limpo in ["sim", "s", "confirmo", "pode fechar", "ok"]:
            prod = buscar_produto_exato(
                db,
                rascunho_dict.get("produto", ""),
                rascunho_dict.get("cor", ""),
                rascunho_dict.get("tamanho", ""),
            )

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
                preco_unitario=prod.preco,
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

    if intencao == "duvida":
        produto_nome = resultado_llm.get("produto")
        if produto_nome:
            produtos = buscar_produtos_por_nome(db, produto_nome)
            if produtos:
                linhas = [f"- {p.nome} ({p.cor}, Tam {p.tamanho}): R${p.preco:.2f} (Estoque: {p.estoque})" for p in produtos]
                resposta = "Encontrei estas opções:\n" + "\n".join(linhas)
            else:
                resposta = f"Não encontrei '{produto_nome}' no catálogo."
        else:
            produtos = db.query(Produto).all()
            linhas = [f"- {p.nome} ({p.cor}/{p.tamanho}): R${p.preco:.2f}" for p in produtos]
            resposta = "Itens do nosso catálogo:\n" + "\n".join(linhas)

        db.add(Log(telefone=telefone, evento="DUVIDA", detalhes=f"Pergunta: {texto}"))
        db.commit()
        return resposta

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

        prod = buscar_produto_exato(db, prod_nome, cor_alvo, tam_alvo)

        if not prod:
            conversa.estado = "coletando"
            db.commit()
            return f"Não encontrei {prod_nome} na cor {cor_alvo} e tamanho {tam_alvo}. Quer tentar outra cor ou tamanho?"

        if prod.estoque < qtd_alvo:
            outras_opcoes = [p for p in buscar_produtos_por_nome(db, prod_nome) if p.estoque > 0]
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