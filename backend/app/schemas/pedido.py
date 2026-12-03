import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import List, Optional
from datetime import date, datetime
from decimal import Decimal

class ItemPedidoSchema(BaseModel):
    produto_id: int
    quantidade: int = Field(ge=1)


class ClientePedidoSchema(BaseModel):
    """Dados que o cliente digita no site ao fazer o pedido (sem login).
    O cliente e identificado pelo WhatsApp (services/cliente.py)."""

    nome: str = Field(min_length=1, max_length=100)
    whatsapp: str
    rua: str = Field(min_length=1, max_length=150)
    numero: str = Field(min_length=1, max_length=20)
    bairro: str = Field(min_length=1, max_length=50)

    @field_validator("nome", "rua", "numero", "bairro", mode="before")
    @classmethod
    def tirar_espacos(cls, valor):
        # "  " vira "" e e recusado pelo min_length.
        return valor.strip() if isinstance(valor, str) else valor

    @field_validator("whatsapp")
    @classmethod
    def normalizar_whatsapp(cls, valor: str) -> str:
        # Guarda so os digitos: "(51) 99999-0000" e "51999990000" sao a mesma pessoa.
        digitos = re.sub(r"\D", "", valor)
        if not 10 <= len(digitos) <= 13:
            raise ValueError("WhatsApp deve ter de 10 a 13 digitos, com DDD.")
        return digitos


class PedidoCreateSchema(BaseModel):
    cliente: ClientePedidoSchema
    itens: List[ItemPedidoSchema] = Field(min_length=1)


# Saida das rotas de admin: GET /pedidos-pendentes, confirmar pagamento,
# cancelar pedido e marcar/desfazer entrega.

class ClienteResumoSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    whatsapp: str


class ItemPedidoDetalheSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    produto_id: int
    produto_nome: str
    quantidade: int
    preco_unitario: Decimal


class PedidoDetalheSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pedido_id: int
    data_pedido: Optional[datetime] = None
    status_pagamento: str
    entregue_em: Optional[datetime] = None
    cliente: ClienteResumoSchema
    itens: List[ItemPedidoDetalheSchema]
    valor_frete: Decimal
    valor_total: Decimal


# Saida da rota de admin GET /producao-da-semana (regra 10: lotes).

class ProdutoProducaoSchema(BaseModel):
    """Marmitas de um produto no lote (quantidades)."""
    model_config = ConfigDict(from_attributes=True)

    produto_id: int
    produto_nome: str
    pagas: int
    pendentes: int
    total: int


class ResumoLoteSchema(BaseModel):
    """Contagem de pedidos do lote."""
    model_config = ConfigDict(from_attributes=True)

    pedidos: int
    pagos: int
    pendentes: int
    entregues: int


class PedidoDoLoteSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pedido_id: int
    cliente_nome: str
    status_pagamento: str
    entregue_em: Optional[datetime] = None


class LoteProducaoSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    data_entrega: date
    pedidos_de: date
    pedidos_ate: date
    situacao: str
    resumo: ResumoLoteSchema
    produtos: List[ProdutoProducaoSchema]
    pedidos: List[PedidoDoLoteSchema]
