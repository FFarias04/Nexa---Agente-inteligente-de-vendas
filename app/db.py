import os
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Configuração do banco de dados (lê do .env ou usa SQLite padrão)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./database.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Modelos das Tabelas
class Produto(Base):
    __tablename__ = "produtos"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String)
    cor = Column(String)
    tamanho = Column(String)
    preco = Column(Float)
    estoque = Column(Integer)

class Pedido(Base):
    __tablename__ = "pedidos"
    id = Column(Integer, primary_key=True, index=True)
    telefone = Column(String)
    total = Column(Float)
    status = Column(String)
    criado_em = Column(DateTime, default=datetime.utcnow)

class ItemPedido(Base):
    __tablename__ = "itens_pedido"
    id = Column(Integer, primary_key=True, index=True)
    pedido_id = Column(Integer, ForeignKey("pedidos.id"))
    produto_id = Column(Integer, ForeignKey("produtos.id"))
    quantidade = Column(Integer)
    preco_unitario = Column(Float)

class Conversa(Base):
    __tablename__ = "conversas"
    telefone = Column(String, primary_key=True)
    estado = Column(String) # inicio, coletando, aguardando_confirmacao
    rascunho = Column(Text) # Armazenado como JSON string
    atendimento_humano = Column(Boolean, default=False)

class Log(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True, index=True)
    telefone = Column(String)
    evento = Column(String)
    detalhes = Column(Text)
    criado_em = Column(DateTime, default=datetime.utcnow)

# Criação das tabelas
def init_db():
    Base.metadata.create_all(bind=engine)

def seed_data():
    db = SessionLocal()
    try:
        if db.query(Produto).count() == 0:
            produtos = [
                Produto(nome="Camiseta Básica", cor="Branco", tamanho="M", preco=49.90, estoque=50),
                Produto(nome="Camiseta Básica", cor="Preto", tamanho="M", preco=49.90, estoque=30),
                Produto(nome="Camiseta Básica", cor="Azul", tamanho="G", preco=54.90, estoque=15),
                Produto(nome="Calça Jeans Slim", cor="Azul Escuro", tamanho="42", preco=189.00, estoque=10),
                Produto(nome="Calça Jeans Slim", cor="Preto", tamanho="40", preco=189.00, estoque=0),
                Produto(nome="Moleton Oversized", cor="Cinza", tamanho="L", preco=159.00, estoque=20),
                Produto(nome="Moleton Oversized", cor="Bege", tamanho="L", preco=159.00, estoque=12),
                Produto(nome="Jaqueta Corta Vento", cor="Verde Militar", tamanho="GG", preco=210.00, estoque=8),
                Produto(nome="Boné Aba Curva", cor="Preto", tamanho="Único", preco=35.00, estoque=100),
                Produto(nome="Meias Algodão", cor="Branco", tamanho="P", preco=15.00, estoque=200),
            ]
            db.add_all(produtos)
            db.commit()
            print("Seed de 10 produtos concluída com sucesso.")
        else:
            print("Banco de dados já populado.")
    except Exception as e:
        db.rollback()
        print(f"Erro ao inserir seed: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
    seed_data()
    
    db = SessionLocal()
    print("\n--- Produtos no Banco de Dados ---")
    produtos = db.query(Produto).all()
    for p in produtos:
        print(f"ID: {p.id} | Nome: {p.nome} | Cor: {p.cor} | Tam: {p.tamanho} | Preço: R${p.preco:.2f} | Estoque: {p.estoque}")
    db.close()