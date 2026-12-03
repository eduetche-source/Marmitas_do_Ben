from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from ..models.cliente import Cliente
from ..models.produto import Produto, PedidoAvulso, ItemPedidoAvulso
from .cliente import identificar_cliente
from .cronograma import (
    Lote,
    calcular_data_entrega,
    calcular_data_entrega_pedido,
    lote_aberto_atual,
    lote_da_entrega,
    obter_ciclo_cardapio_atual,
    obter_data_atual_br,
)

STATUS_PAGAMENTO_PENDENTE = "Pendente"
STATUS_PAGAMENTO_PAGO = "Pago"
STATUS_PAGAMENTO_CANCELADO = "Cancelado"
# Decimal (e nao float) para somar com os precos sem erro de arredondamento.
VALOR_FRETE = Decimal("10.00")

# Desconto por quantidade (decidido em 03/12/2026): a partir de 5 marmitas no
# mesmo pedido (somando todos os sabores), a marmita de 23,90 sai por 21,90.
# O percentual sai desses dois precos: produto com outro preco recebe o mesmo
# percentual. Frete sem desconto. Mudar a promocao = mudar estes numeros.
QUANTIDADE_MINIMA_DESCONTO = 5
PRECO_REFERENCIA = Decimal("23.90")
PRECO_REFERENCIA_COM_DESCONTO = Decimal("21.90")
CENTAVOS = Decimal("0.01")


def preco_com_desconto(preco: Decimal) -> Decimal:
    """Preco unitario com o desconto por quantidade, arredondado em centavos."""
    # Multiplica antes de dividir: 23,90 * 21,90 / 23,90 da 21,90 exato.
    return (preco * PRECO_REFERENCIA_COM_DESCONTO / PRECO_REFERENCIA).quantize(
        CENTAVOS, rounding=ROUND_HALF_UP
    )


def percentual_desconto() -> Decimal:
    """Percentual do desconto (ex.: 8.37), para exibir no site."""
    return ((1 - PRECO_REFERENCIA_COM_DESCONTO / PRECO_REFERENCIA) * 100).quantize(
        CENTAVOS, rounding=ROUND_HALF_UP
    )


class PedidoError(Exception):
    """Base das excecoes de dominio do modulo de pedidos avulsos."""


class PedidoProdutoNaoEncontradoError(PedidoError):
    def __init__(self, produto_id: int):
        super().__init__(produto_id)
        self.produto_id = produto_id


class PedidoProdutoForaDoCicloError(PedidoError):
    def __init__(self, produto_id: int):
        super().__init__(produto_id)
        self.produto_id = produto_id


class PedidoNaoEncontradoError(PedidoError):
    def __init__(self, pedido_id: int):
        super().__init__(pedido_id)
        self.pedido_id = pedido_id


class PedidoNaoPendenteError(PedidoError):
    """O pedido ja foi pago ou cancelado."""

    def __init__(self, pedido_id: int, status_atual: str):
        super().__init__(pedido_id, status_atual)
        self.pedido_id = pedido_id
        self.status_atual = status_atual


class PedidoCanceladoError(PedidoError):
    """Pedido cancelado nao pode ser entregue."""

    def __init__(self, pedido_id: int):
        super().__init__(pedido_id)
        self.pedido_id = pedido_id


class PedidoJaEntregueError(PedidoError):
    """Pedido ja entregue: nao pode ser entregue de novo nem cancelado."""

    def __init__(self, pedido_id: int):
        super().__init__(pedido_id)
        self.pedido_id = pedido_id


class PedidoNaoEntregueError(PedidoError):
    """Nao ha entrega para desfazer."""

    def __init__(self, pedido_id: int):
        super().__init__(pedido_id)
        self.pedido_id = pedido_id


class PedidoNaoPagoError(PedidoError):
    """Nao ha pagamento para desfazer."""

    def __init__(self, pedido_id: int, status_atual: str):
        super().__init__(pedido_id, status_atual)
        self.pedido_id = pedido_id
        self.status_atual = status_atual


class PedidoNaoCanceladoError(PedidoError):
    """So pedido cancelado pode ser reaberto."""

    def __init__(self, pedido_id: int, status_atual: str):
        super().__init__(pedido_id, status_atual)
        self.pedido_id = pedido_id
        self.status_atual = status_atual


@dataclass
class ResultadoPedido:
    pedido: PedidoAvulso
    data_entrega_prevista: datetime
    valor_total: Decimal


def criar_pedido_avulso(db: Session, dados_cliente, itens: list) -> ResultadoPedido:
    """dados_cliente: nome, whatsapp (so digitos), rua, numero, bairro
    (validados no schema)."""
    # O cronograma calcula a previsao de entrega exibida ao cliente.
    data_entrega_prevista = calcular_data_entrega_pedido()

    # Pedido avulso segue o mesmo cardapio das assinaturas: so produtos
    # ativos e do ciclo atual.
    ciclo_atual = obter_ciclo_cardapio_atual()

    valor_total = VALOR_FRETE
    itens_pedido = []

    # Desconto por quantidade: conta todas as marmitas do pedido.
    total_marmitas = sum(item.quantidade for item in itens)
    aplicar_desconto = total_marmitas >= QUANTIDADE_MINIMA_DESCONTO

    # 1) Valida todos os itens ANTES de mexer no cliente: item invalido
    #    recusa o pedido inteiro e nada e gravado.
    for item in itens:
        produto = db.get(Produto, item.produto_id)
        if produto is None:
            raise PedidoProdutoNaoEncontradoError(item.produto_id)

        if not produto.ativo or produto.ciclo_cardapio != ciclo_atual:
            raise PedidoProdutoForaDoCicloError(item.produto_id)

        # O preco COBRADO e copiado para o item (ja com desconto, se houver):
        # mudar o preco do produto ou a promocao depois nao altera este pedido.
        preco_unitario = preco_com_desconto(produto.preco) if aplicar_desconto else produto.preco
        itens_pedido.append(
            ItemPedidoAvulso(
                produto_id=item.produto_id,
                quantidade=item.quantidade,
                preco_unitario=preco_unitario,
            )
        )
        valor_total += preco_unitario * item.quantidade

    # 2) Cliente pelo WhatsApp: cadastra ou atualiza o endereco.
    cliente = identificar_cliente(
        db,
        nome=dados_cliente.nome,
        whatsapp=dados_cliente.whatsapp,
        rua=dados_cliente.rua,
        numero=dados_cliente.numero,
        bairro=dados_cliente.bairro,
    )

    pedido = PedidoAvulso(
        cliente=cliente,
        valor_frete=VALOR_FRETE,
        status_pagamento=STATUS_PAGAMENTO_PENDENTE,
        itens=itens_pedido,
    )

    # Um unico commit: cliente, pedido e itens sao gravados juntos.
    db.add(pedido)
    db.commit()
    db.refresh(pedido)
    return ResultadoPedido(
        pedido=pedido,
        data_entrega_prevista=data_entrega_prevista,
        valor_total=valor_total,
    )


@dataclass
class ItemPedidoDetalhe:
    produto_id: int
    produto_nome: str
    quantidade: int
    preco_unitario: Decimal


@dataclass
class PedidoDetalhe:
    pedido_id: int
    data_pedido: datetime
    status_pagamento: str
    entregue_em: datetime | None
    cliente: Cliente
    itens: list[ItemPedidoDetalhe]
    valor_frete: Decimal
    valor_total: Decimal


def _montar_detalhe(pedido: PedidoAvulso) -> PedidoDetalhe:
    # Total pelo preco gravado em cada item (nao pelo preco atual do produto).
    valor_total = pedido.valor_frete + sum(
        (item.preco_unitario * item.quantidade for item in pedido.itens),
        Decimal("0.00"),
    )
    return PedidoDetalhe(
        pedido_id=pedido.id,
        data_pedido=pedido.data_pedido,
        status_pagamento=pedido.status_pagamento,
        entregue_em=pedido.entregue_em,
        cliente=pedido.cliente,
        itens=[
            ItemPedidoDetalhe(
                produto_id=item.produto_id,
                produto_nome=item.produto.nome,
                quantidade=item.quantidade,
                preco_unitario=item.preco_unitario,
            )
            for item in pedido.itens
        ],
        valor_frete=pedido.valor_frete,
        valor_total=valor_total,
    )


def listar_pedidos_pendentes(db: Session) -> list[PedidoDetalhe]:
    # Somente leitura: pedidos aguardando pagamento, do mais antigo para o
    # mais novo (quem espera ha mais tempo aparece primeiro).
    # selectinload busca clientes, itens e produtos em poucas consultas,
    # em vez de uma consulta por pedido.
    pedidos = (
        db.query(PedidoAvulso)
        .options(
            selectinload(PedidoAvulso.cliente),
            selectinload(PedidoAvulso.itens).selectinload(ItemPedidoAvulso.produto),
        )
        .filter(PedidoAvulso.status_pagamento == STATUS_PAGAMENTO_PENDENTE)
        .order_by(PedidoAvulso.data_pedido.asc(), PedidoAvulso.id.asc())
        .all()
    )

    return [_montar_detalhe(pedido) for pedido in pedidos]


def _buscar_pedido_travado(db: Session, pedido_id: int) -> PedidoAvulso:
    """Passo comum das acoes de admin sobre um pedido: busca e trava a linha."""
    # with_for_update trava a linha: duas acoes ao mesmo tempo no mesmo
    # pedido (ex.: confirmar e cancelar) sao atendidas uma de cada vez.
    pedido = (
        db.query(PedidoAvulso)
        .filter(PedidoAvulso.id == pedido_id)
        .with_for_update()
        .first()
    )
    if pedido is None:
        raise PedidoNaoEncontradoError(pedido_id)

    return pedido


def _buscar_pedido_pendente(db: Session, pedido_id: int) -> PedidoAvulso:
    """Passos comuns de confirmar e cancelar: trava o pedido e garante
    que ele ainda esta aguardando pagamento."""
    pedido = _buscar_pedido_travado(db, pedido_id)

    if pedido.status_pagamento != STATUS_PAGAMENTO_PENDENTE:
        raise PedidoNaoPendenteError(pedido_id, pedido.status_pagamento)

    return pedido


def confirmar_pagamento_pedido(db: Session, pedido_id: int) -> PedidoDetalhe:
    pedido = _buscar_pedido_pendente(db, pedido_id)
    pedido.status_pagamento = STATUS_PAGAMENTO_PAGO
    db.commit()
    return _montar_detalhe(pedido)


def cancelar_pedido(db: Session, pedido_id: int) -> PedidoDetalhe:
    # So pedido Pendente pode ser cancelado: devolucao de pedido Pago
    # seria outro fluxo (ainda nao existe).
    pedido = _buscar_pedido_pendente(db, pedido_id)
    # Pedido entregue nao pode ser cancelado: desfazer a entrega antes.
    if pedido.entregue_em is not None:
        raise PedidoJaEntregueError(pedido_id)
    pedido.status_pagamento = STATUS_PAGAMENTO_CANCELADO
    db.commit()
    return _montar_detalhe(pedido)


def marcar_pedido_entregue(db: Session, pedido_id: int) -> PedidoDetalhe:
    # Entrega e separada do pagamento: Pendente (paga depois) ou Pago
    # podem ser entregues; Cancelado nao.
    pedido = _buscar_pedido_travado(db, pedido_id)

    if pedido.status_pagamento == STATUS_PAGAMENTO_CANCELADO:
        raise PedidoCanceladoError(pedido_id)

    if pedido.entregue_em is not None:
        raise PedidoJaEntregueError(pedido_id)

    # Horario de Brasilia sem fuso, igual ao data_pedido gravado pelo banco
    # (coluna TIMESTAMP sem fuso; banco em America/Sao_Paulo).
    pedido.entregue_em = obter_data_atual_br().replace(tzinfo=None)
    db.commit()
    return _montar_detalhe(pedido)


def desfazer_entrega_pedido(db: Session, pedido_id: int) -> PedidoDetalhe:
    # Regra 9: toda acao de admin pode ser desfeita (ex.: clique errado).
    pedido = _buscar_pedido_travado(db, pedido_id)

    if pedido.entregue_em is None:
        raise PedidoNaoEntregueError(pedido_id)

    pedido.entregue_em = None
    db.commit()
    return _montar_detalhe(pedido)


def desfazer_pagamento_pedido(db: Session, pedido_id: int) -> PedidoDetalhe:
    # Regra 9: desfaz um "confirmar pagamento" (Pago -> Pendente).
    # A entrega nao muda: entregue e Pendente e um estado valido.
    pedido = _buscar_pedido_travado(db, pedido_id)

    if pedido.status_pagamento != STATUS_PAGAMENTO_PAGO:
        raise PedidoNaoPagoError(pedido_id, pedido.status_pagamento)

    pedido.status_pagamento = STATUS_PAGAMENTO_PENDENTE
    db.commit()
    return _montar_detalhe(pedido)


def reabrir_pedido(db: Session, pedido_id: int) -> PedidoDetalhe:
    # Regra 9: desfaz um "cancelar" (Cancelado -> Pendente). O pedido volta
    # para a producao, no lote da sua data (cancelado nunca esta entregue).
    pedido = _buscar_pedido_travado(db, pedido_id)

    if pedido.status_pagamento != STATUS_PAGAMENTO_CANCELADO:
        raise PedidoNaoCanceladoError(pedido_id, pedido.status_pagamento)

    pedido.status_pagamento = STATUS_PAGAMENTO_PENDENTE
    db.commit()
    return _montar_detalhe(pedido)


SITUACAO_LOTE_ABERTO = "Aberto"
SITUACAO_LOTE_FECHADO = "Fechado"


@dataclass
class ProdutoProducao:
    """Marmitas de um produto no lote (quantidades, nao pedidos)."""
    produto_id: int
    produto_nome: str
    pagas: int = 0
    pendentes: int = 0

    @property
    def total(self) -> int:
        return self.pagas + self.pendentes


@dataclass
class ResumoLote:
    """Contagem de pedidos (nao de marmitas) do lote."""
    pedidos: int
    pagos: int
    pendentes: int
    entregues: int


@dataclass
class PedidoDoLote:
    pedido_id: int
    cliente_nome: str
    status_pagamento: str
    entregue_em: datetime | None


@dataclass
class LoteProducao:
    data_entrega: date
    pedidos_de: date
    pedidos_ate: date
    situacao: str
    resumo: ResumoLote
    produtos: list[ProdutoProducao]
    pedidos: list[PedidoDoLote]


def _montar_lote(lote: Lote, situacao: str, pedidos: list[PedidoAvulso]) -> LoteProducao:
    # Soma as marmitas por produto, separando pagas e pendentes.
    produtos: dict[int, ProdutoProducao] = {}
    for pedido in pedidos:
        for item in pedido.itens:
            produto = produtos.setdefault(
                item.produto_id,
                ProdutoProducao(produto_id=item.produto_id, produto_nome=item.produto.nome),
            )
            if pedido.status_pagamento == STATUS_PAGAMENTO_PAGO:
                produto.pagas += item.quantidade
            else:
                produto.pendentes += item.quantidade

    return LoteProducao(
        data_entrega=lote.data_entrega,
        pedidos_de=lote.inicio.date(),
        pedidos_ate=lote.ultimo_dia,
        situacao=situacao,
        resumo=ResumoLote(
            pedidos=len(pedidos),
            pagos=sum(1 for p in pedidos if p.status_pagamento == STATUS_PAGAMENTO_PAGO),
            pendentes=sum(1 for p in pedidos if p.status_pagamento == STATUS_PAGAMENTO_PENDENTE),
            entregues=sum(1 for p in pedidos if p.entregue_em is not None),
        ),
        produtos=sorted(produtos.values(), key=lambda p: p.produto_nome),
        pedidos=[
            PedidoDoLote(
                pedido_id=p.id,
                cliente_nome=p.cliente.nome,
                status_pagamento=p.status_pagamento,
                entregue_em=p.entregue_em,
            )
            for p in pedidos
        ],
    )


def listar_producao(db: Session) -> list[LoteProducao]:
    """Somente leitura (regra 10): o lote aberto e os lotes fechados ainda nao
    concluidos (algum pedido nao cancelado falta pagar ou entregar), do mais
    antigo para o mais novo. Cancelados nao entram em nada."""
    lote_aberto = lote_aberto_atual()

    # 1) Quais lotes fechados tem pendencia: pedidos antes do lote aberto,
    #    nao cancelados, que ainda nao estao Pagos E entregues.
    pendencias = (
        db.query(PedidoAvulso.data_pedido)
        .filter(
            PedidoAvulso.data_pedido < lote_aberto.inicio,
            PedidoAvulso.status_pagamento != STATUS_PAGAMENTO_CANCELADO,
            or_(
                PedidoAvulso.status_pagamento != STATUS_PAGAMENTO_PAGO,
                PedidoAvulso.entregue_em.is_(None),
            ),
        )
        .all()
    )
    entregas = {calcular_data_entrega(data_pedido) for (data_pedido,) in pendencias}
    entregas.add(lote_aberto.data_entrega)
    lotes = [lote_da_entrega(entrega) for entrega in sorted(entregas)]

    # 2) Todos os pedidos nao cancelados do lote mais antigo ate o aberto,
    #    numa consulta so; cada pedido vai para o lote da sua data de entrega
    #    (a mesma regra do POST /pedidos).
    pedidos = (
        db.query(PedidoAvulso)
        .options(
            selectinload(PedidoAvulso.cliente),
            selectinload(PedidoAvulso.itens).selectinload(ItemPedidoAvulso.produto),
        )
        .filter(
            PedidoAvulso.data_pedido >= lotes[0].inicio,
            PedidoAvulso.data_pedido < lote_aberto.fim,
            PedidoAvulso.status_pagamento != STATUS_PAGAMENTO_CANCELADO,
        )
        .order_by(PedidoAvulso.data_pedido.asc(), PedidoAvulso.id.asc())
        .all()
    )
    pedidos_por_entrega: dict[date, list[PedidoAvulso]] = defaultdict(list)
    for pedido in pedidos:
        pedidos_por_entrega[calcular_data_entrega(pedido.data_pedido)].append(pedido)

    return [
        _montar_lote(
            lote,
            SITUACAO_LOTE_ABERTO if lote == lote_aberto else SITUACAO_LOTE_FECHADO,
            pedidos_por_entrega[lote.data_entrega],
        )
        for lote in lotes
    ]
