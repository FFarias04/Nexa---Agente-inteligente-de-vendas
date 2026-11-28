import requests
import random
import json
import time

BASE_URL = "http://127.0.0.1:8000/webhook"

def test_scenario(name, phone, messages):
    print(f"Running scenario: {name}")
    current_response = ""
    for i, msg in enumerate(messages):
        payload = {"telefone": phone, "texto": msg}
        try:
            response = requests.post(BASE_URL, json=payload, timeout=120)
            response.raise_for_status()
            data = response.json()
            current_response = data.get("resposta", "")
            print(f"  Msg: {msg} -> Resp: {current_response}")

            # If the logic requires a follow-up message (like 'Sim'), we check the current response
            # and continue to the next message in the list.
            # But for the final message in the list, we might need an assertion.

            # The prompt says: "Valide com assert estes 5 cenários"
            # Let's check the logic.
            # 1. Dúvida: check "159.00"
            # 2. Pedido direto: check "35.00", send "Sim", check "confirmado"
            # 3. Pedido em etapas: check "informe", send "...", check "30.00"
            # 4. Estoque zerado: check "estoque" or "disponíveis"
            # 5. Transbordo humano: check "humano", send "Ainda aí?", check "já foi acionado"

        except Exception as e:
            print(f"  Error during request: {e}")
            return False
    return True

def run_tests():
    # 1. Dúvida
    # "Moletom Oversized" e checar "159.00"
    phone1 = f"55119{random.randint(10000000, 99999999)}"
    res1 = requests.post(BASE_URL, json={"telefone": phone1, "texto": "Qual o preço do Moletom Oversized?"}, timeout=120).json()
    assert "159.00" in res1.get("resposta", ""), f"Expected 159.00 in {res1.get('resposta')}"
    print("Scenario 1 Passed")

    # 2. Pedido direto
    # "1 Boné Aba Curva preto tamanho único", checar "35.00", mandar "Sim" e checar "confirmado"
    phone2 = f"55119{random.randint(10000000, 99999999)}"
    res2a = requests.post(BASE_URL, json={"telefone": phone2, "texto": "1 Boné Aba Curva preto tamanho único"}, timeout=120).json()
    assert "35.00" in res2a.get("resposta", ""), f"Expected 35.00 in {res2a.get('resposta')}"
    res2b = requests.post(BASE_URL, json={"telefone": phone2, "texto": "Sim"}, timeout=120).json()
    assert "confirmado" in res2b.get("resposta", "").lower(), f"Expected confirmado in {res2b.get('resposta')}"
    print("Scenario 2 Passed")

    # 3. Pedido em etapas
    # "2 Meias Algodão", checar "informe", mandar "Quero na cor branca tamanho P" e checar "30.00"
    phone3 = f"55119{random.randint(10000000, 99999999)}"
    res3a = requests.post(BASE_URL, json={"telefone": phone3, "texto": "2 Meias Algodão"}, timeout=120).json()
    assert "informe" in res3a.get("resposta", "").lower(), f"Expected informe in {res3a.get('resposta')}"
    res3b = requests.post(BASE_URL, json={"telefone": phone3, "texto": "Quero na cor branca tamanho P"}, timeout=120).json()
    assert "30.00" in res3b.get("resposta", ""), f"Expected 30.00 in {res3b.get('resposta')}"
    print("Scenario 3 Passed")

    # 4. Estoque zerado
    # "1 Calça Jeans Slim preta tamanho 40" e checar "estoque" ou "disponíveis"
    phone4 = f"55119{random.randint(10000000, 99999999)}"
    res4 = requests.post(BASE_URL, json={"telefone": phone4, "texto": "1 Calça Jeans Slim preta tamanho 40"}, timeout=120).json()
    assert "estoque" in res4.get("resposta", "").lower() or "disponíveis" in res4.get("resposta", "").lower(), f"Expected estoque/disponíveis in {res4.get('resposta')}"
    print("Scenario 4 Passed")

    # 5. Transbordo humano
    # mandar "Minha encomenda veio rasgada, quero falar com um atendente", checar "humano", mandar "Ainda aí?" e checar "já foi acionado"
    phone5 = f"55119{random.randint(10000000, 99999999)}"
    res5a = requests.post(BASE_URL, json={"telefone": phone5, "texto": "Minha encomenda veio rasgada, quero falar com um atendente"}, timeout=120).json()
    assert "humano" in res5a.get("resposta", "").lower(), f"Expected humano in {res5a.get('resposta')}"
    res5b = requests.post(BASE_URL, json={"telefone": phone5, "texto": "Ainda aí?"}, timeout=120).json()
    assert "já foi acionado" in res5b.get("resposta", "").lower(), f"Expected já foi acionado in {res5b.get('resposta')}"
    print("Scenario 5 Passed")

    print("Todos os 5 cenários passaram!")

if __name__ == "__main__":
    run_tests()
