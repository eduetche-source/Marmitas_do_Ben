from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .database import get_db
from .config import WHATSAPP_LOJA

# Importa todos os models para que o SQLAlchemy registre
# os relacionamentos corretamente.
from .models.cliente import Cliente
from .models.produto import (
    Produto,
    PedidoAvulso,
    ItemPedidoAvulso,
)
from .models.assinatura import (
    Assinatura,
    EscolhaAssinante,
)

from .schemas.pedido import PedidoCreateSchema, PedidoDetalheSchema, LoteProducaoSchema

from .schemas.assinatura import (
    AssinaturaCreateSchema,
    AssinaturaResponseSchema,
    EscolhaCreateSchema,
    EscolhaRealizadaSchema,
    RenovacaoCreateSchema,
    CompraResponseSchema,
    AssinaturaDetalheSchema,
)

from .services.cronograma import (
    obter_ciclo_cardapio_atual,
    calcular_data_entrega_pedido,
    lote_aberto_atual,
)

from .services.assinatura import (
    contratar_assinatura,
    ClienteNaoEncontradoError,
    AssinaturaJaExisteError,
    AssinaturaNaoEncontradaError,
    AssinaturaNaoAtivaError,
    ProdutoNaoEncontradoError,
    ProdutoForaDoCicloError,
    SaldoInsuficienteError,
    escolher_marmita,
    renovar_assinatura,
    CompraPendenteError,
    confirmar_pagamento,
    SemCompraPendenteError,
    cancelar_compra,
    consultar_assinatura,
    listar_compras,
)

from .services.pedido import (
    criar_pedido_avulso,
    VALOR_FRETE,
    QUANTIDADE_MINIMA_DESCONTO,
    preco_com_desconto,
    percentual_desconto,
    PedidoProdutoNaoEncontradoError,
    PedidoProdutoForaDoCicloError,
    listar_pedidos_pendentes,
    confirmar_pagamento_pedido,
    cancelar_pedido,
    PedidoNaoEncontradoError,
    PedidoNaoPendenteError,
    marcar_pedido_entregue,
    desfazer_entrega_pedido,
    PedidoCanceladoError,
    PedidoJaEntregueError,
    PedidoNaoEntregueError,
    listar_producao,
    desfazer_pagamento_pedido,
    reabrir_pedido,
    PedidoNaoPagoError,
    PedidoNaoCanceladoError,
)

app = FastAPI(title="Marmitas do Ben API")

@app.get("/")
def home():
    return {"status": "Online", "projeto": "Marmitas do Ben"}

@app.get("/marmitas-ativas")
def listar_marmitas_ativas(db: Session = Depends(get_db)):
    ciclo_ativo = obter_ciclo_cardapio_atual()

    marmitas = db.query(Produto).filter(
        Produto.ativo == True,
        Produto.ciclo_cardapio == ciclo_ativo
    ).all()

    # Prazo do lote aberto (regra 10), para o site mostrar
    # "Pedidos até quinta ... · Entrega segunda ...".
    lote = lote_aberto_atual()

    return {
        "ciclo_vendas_atual": ciclo_ativo,
        "pedidos_ate": lote.ultimo_dia.isoformat(),
        "data_entrega": lote.data_entrega.isoformat(),
        # Frete e desconto vem do service: o site so exibe, nao repete regra.
        "valor_frete": VALOR_FRETE,
        "desconto": {
            "quantidade_minima": QUANTIDADE_MINIMA_DESCONTO,
            "percentual": percentual_desconto(),
        },
        # Para o botao do WhatsApp no fim do pedido (null = sem botao).
        "whatsapp_loja": WHATSAPP_LOJA or None,
        "total_produtos": len(marmitas),
        "produtos": [
            {
                "id": marmita.id,
                "nome": marmita.nome,
                "descricao": marmita.descricao,
                "preco": marmita.preco,
                "preco_com_desconto": preco_com_desconto(marmita.preco),
                "ativo": marmita.ativo,
                "ciclo_cardapio": marmita.ciclo_cardapio,
            }
            for marmita in marmitas
        ],
    }

@app.post("/pedidos", status_code=201)
def criar_pedido(payload: PedidoCreateSchema, db: Session = Depends(get_db)):
    try:
        resultado = criar_pedido_avulso(db, payload.cliente, payload.itens)
    except PedidoProdutoNaoEncontradoError as erro:
        raise HTTPException(status_code=404, detail=f"Marmita com ID {erro.produto_id} não encontrada.")
    except PedidoProdutoForaDoCicloError as erro:
        raise HTTPException(status_code=422, detail=f"A marmita com ID {erro.produto_id} não está disponível no cardápio atual.")

    return {
        "mensagem": "Pedido realizado com sucesso!",
        "pedido_id": resultado.pedido.id,
        "status_pagamento": resultado.pedido.status_pagamento,
        "data_entrega_prevista": resultado.data_entrega_prevista.strftime("%Y-%m-%d"),
        "total_itens": len(resultado.pedido.itens),
        "valor_total": str(resultado.valor_total),
    }


# Rota de ADMIN (ainda sem login): mostra nome e WhatsApp dos clientes.
@app.get("/pedidos-pendentes", response_model=list[PedidoDetalheSchema])
def obter_pedidos_pendentes(db: Session = Depends(get_db)):
    return listar_pedidos_pendentes(db)


# Rota de ADMIN (ainda sem login).
@app.post("/pedidos/{pedido_id}/confirmar-pagamento", response_model=PedidoDetalheSchema)
def criar_confirmacao_pagamento_pedido(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return confirmar_pagamento_pedido(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoNaoPendenteError as erro:
        raise HTTPException(status_code=409, detail=f"O pedido não está aguardando pagamento (status atual: {erro.status_atual}).")


# Rota de ADMIN (ainda sem login).
@app.post("/pedidos/{pedido_id}/cancelar", response_model=PedidoDetalheSchema)
def criar_cancelamento_pedido(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return cancelar_pedido(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoNaoPendenteError as erro:
        raise HTTPException(status_code=409, detail=f"O pedido não está aguardando pagamento (status atual: {erro.status_atual}).")
    except PedidoJaEntregueError:
        raise HTTPException(status_code=409, detail="O pedido já foi entregue. Desfaça a entrega antes de cancelar.")


# Rota de ADMIN (ainda sem login).
@app.post("/pedidos/{pedido_id}/marcar-entregue", response_model=PedidoDetalheSchema)
def criar_marcacao_entrega(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return marcar_pedido_entregue(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoCanceladoError:
        raise HTTPException(status_code=409, detail="Pedido cancelado não pode ser entregue.")
    except PedidoJaEntregueError:
        raise HTTPException(status_code=409, detail="O pedido já está marcado como entregue.")


# Rota de ADMIN (ainda sem login).
@app.post("/pedidos/{pedido_id}/desfazer-entrega", response_model=PedidoDetalheSchema)
def criar_desfazer_entrega(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return desfazer_entrega_pedido(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoNaoEntregueError:
        raise HTTPException(status_code=409, detail="O pedido não está marcado como entregue.")


# Rota de ADMIN (ainda sem login). Desfaz confirmar-pagamento (regra 9).
@app.post("/pedidos/{pedido_id}/desfazer-pagamento", response_model=PedidoDetalheSchema)
def criar_desfazer_pagamento_pedido(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return desfazer_pagamento_pedido(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoNaoPagoError as erro:
        raise HTTPException(status_code=409, detail=f"O pedido não está pago (status atual: {erro.status_atual}).")


# Rota de ADMIN (ainda sem login). Desfaz cancelar (regra 9).
@app.post("/pedidos/{pedido_id}/reabrir", response_model=PedidoDetalheSchema)
def criar_reabertura_pedido(pedido_id: int, db: Session = Depends(get_db)):
    try:
        return reabrir_pedido(db, pedido_id)
    except PedidoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Pedido com ID {pedido_id} não encontrado.")
    except PedidoNaoCanceladoError as erro:
        raise HTTPException(status_code=409, detail=f"Só pedido cancelado pode ser reaberto (status atual: {erro.status_atual}).")


# Rota de ADMIN (ainda sem login): mostra nome dos clientes.
# Lote aberto + lotes fechados ainda não concluídos (regra 10).
@app.get("/producao-da-semana", response_model=list[LoteProducaoSchema])
def obter_producao_da_semana(db: Session = Depends(get_db)):
    return listar_producao(db)


@app.post("/assinaturas", status_code=201, response_model=AssinaturaResponseSchema)
def criar_assinatura(payload: AssinaturaCreateSchema, db: Session = Depends(get_db)):
    try:
        return contratar_assinatura(db, payload.cliente_id, payload.plano_marmitas)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {payload.cliente_id} não encontrado.")
    except AssinaturaJaExisteError:
        raise HTTPException(status_code=409, detail="Este cliente já possui uma assinatura.")


@app.get("/assinaturas/{cliente_id}", response_model=AssinaturaDetalheSchema)
def obter_assinatura(cliente_id: int, db: Session = Depends(get_db)):
    try:
        return consultar_assinatura(db, cliente_id)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")


@app.get(
    "/assinaturas/{cliente_id}/compras",
    response_model=list[CompraResponseSchema],
)
def obter_compras(cliente_id: int, db: Session = Depends(get_db)):
    try:
        return listar_compras(db, cliente_id)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")


@app.post(
    "/assinaturas/{cliente_id}/escolhas",
    status_code=201,
    response_model=EscolhaRealizadaSchema,
)
def criar_escolha(cliente_id: int, payload: EscolhaCreateSchema, db: Session = Depends(get_db)):
    try:
        return escolher_marmita(db, cliente_id, payload.produto_id, payload.quantidade)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")
    except AssinaturaNaoAtivaError:
        raise HTTPException(status_code=409, detail="A assinatura não está ativa.")
    except ProdutoNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Marmita com ID {payload.produto_id} não encontrada.")
    except ProdutoForaDoCicloError:
        raise HTTPException(status_code=422, detail="Esta marmita não está disponível no cardápio atual.")
    except SaldoInsuficienteError:
        raise HTTPException(status_code=422, detail="Quantidade maior que o saldo restante da assinatura.")


@app.post(
    "/assinaturas/{cliente_id}/renovacoes",
    status_code=201,
    response_model=CompraResponseSchema,
)
def criar_renovacao(cliente_id: int, payload: RenovacaoCreateSchema, db: Session = Depends(get_db)):
    try:
        return renovar_assinatura(db, cliente_id, payload.plano_marmitas)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")
    except CompraPendenteError:
        raise HTTPException(status_code=409, detail="Já existe uma compra aguardando pagamento.")


@app.post(
    "/assinaturas/{cliente_id}/confirmar-pagamento",
    response_model=AssinaturaResponseSchema,
)
def criar_confirmacao_pagamento(cliente_id: int, db: Session = Depends(get_db)):
    try:
        return confirmar_pagamento(db, cliente_id)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")
    except SemCompraPendenteError:
        raise HTTPException(status_code=409, detail="Não há compra aguardando pagamento.")


@app.post(
    "/assinaturas/{cliente_id}/cancelar-compra",
    response_model=AssinaturaResponseSchema,
)
def criar_cancelamento_compra(cliente_id: int, db: Session = Depends(get_db)):
    try:
        return cancelar_compra(db, cliente_id)
    except ClienteNaoEncontradoError:
        raise HTTPException(status_code=404, detail=f"Cliente com ID {cliente_id} não encontrado.")
    except AssinaturaNaoEncontradaError:
        raise HTTPException(status_code=404, detail="Este cliente não possui assinatura.")
    except SemCompraPendenteError:
        raise HTTPException(status_code=409, detail="Não há compra aguardando pagamento.")


# Site do cliente (pasta frontend/ na raiz do projeto): HTML + CSS + JS simples,
# servido na mesma origem da API (sem CORS). Fica no fim para não esconder
# nenhuma rota da API.
PASTA_FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/site", StaticFiles(directory=PASTA_FRONTEND, html=True), name="site")
