import os
import re

from dotenv import load_dotenv

# Configuracoes que mudam sem mexer no codigo: ficam no .env (raiz do projeto,
# fora do git). Mudou o .env -> reiniciar o servidor.
load_dotenv()

# WhatsApp da loja, so digitos (55 + DDD + numero). Vazio = o site nao mostra
# o botao "Enviar pedido pelo WhatsApp" (o pedido continua sendo gravado).
WHATSAPP_LOJA = re.sub(r"\D", "", os.getenv("WHATSAPP_LOJA", ""))
