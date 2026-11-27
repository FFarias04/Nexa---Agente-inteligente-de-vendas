from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.db import SessionLocal, init_db
from app.fluxo import processar_fluxo

app = FastAPI()

class WebhookRequest(BaseModel):
    telefone: str
    texto: str

# Garante que o banco está pronto
@app.on_event("startup")
def startup_event():
    init_db()

# Generator para a sessão do banco de dados
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/webhook")
def webhook(request: WebhookRequest, db: Session = Depends(get_db)):
    try:
        resposta = processar_fluxo(db, request.telefone, request.texto)
        return {"resposta": resposta}
    except Exception as e:
        # O rollback aqui depende de como o processar_fluxo lida com exceções
        # mas como o db é injetado via Depends, o yield garante o fechamento.
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)