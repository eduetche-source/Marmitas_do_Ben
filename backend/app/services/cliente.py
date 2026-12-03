from sqlalchemy.orm import Session

from ..models.cliente import Cliente


def identificar_cliente(
    db: Session,
    nome: str,
    whatsapp: str,
    rua: str,
    numero: str,
    bairro: str,
) -> Cliente:
    """
    Identifica o cliente pelo WhatsApp (so digitos), sem login:
    - nao existe: cadastra;
    - existe: atualiza nome e endereco com o que foi digitado
      (decidido em 03/12/2026: vale o ultimo endereco informado).
    NAO faz commit: quem chama grava cliente e pedido juntos.
    """
    cliente = db.query(Cliente).filter(Cliente.whatsapp == whatsapp).first()
    if cliente is None:
        # cidade fica com o padrao do model (Porto Alegre).
        cliente = Cliente(whatsapp=whatsapp)
        db.add(cliente)

    cliente.nome = nome
    cliente.rua = rua
    cliente.numero = numero
    cliente.bairro = bairro
    return cliente
