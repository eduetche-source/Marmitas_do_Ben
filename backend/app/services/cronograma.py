from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import pytz

# Configura o fuso horário oficial para evitar problemas em servidores na nuvem
BR_TIMEZONE = pytz.timezone("America/Sao_Paulo")

def obter_data_atual_br() -> datetime:
    """Retorna o datetime atual com o fuso horário de Brasília."""
    return datetime.now(BR_TIMEZONE)

def obter_ciclo_cardapio_atual() -> int:
    """
    Descobre qual cardápio mostrar (1 ou 2):
    - Se hoje for Segunda, Terça, Quarta ou Quinta: mostra o ciclo da semana ATUAL.
    - Se hoje for Sexta, Sábado ou Domingo: já mostra o ciclo da PRÓXIMA semana.
    """
    agora = obter_data_atual_br()
    
    # weekday(): Segunda = 0, Terça = 1, Quarta = 2, Quinta = 3, Sexta = 4, Sábado = 5, Domingo = 6
    dia_da_semana = agora.weekday()
    
    # Pegamos o número da semana no ano (de 1 a 53) para alternar de forma contínua
    semana_do_ano = agora.isocalendar()[1]
    
    # REGRA DE OURO: Se passou de Quinta-feira (dia 3), avança mentalmente para a próxima semana
    if dia_da_semana > 3:
        semana_do_ano += 1
        
    # Se a semana calculada for ímpar, retorna Ciclo 1. Se for par, retorna Ciclo 2.
    return 1 if semana_do_ano % 2 != 0 else 2

def calcular_data_entrega(momento: datetime) -> date:
    """
    Segunda-feira de entrega de um pedido feito em `momento` (horario de Brasilia):
    - Pedidos de Segunda a Quinta -> Entrega na Segunda-feira da semana QUE VEM.
    - Pedidos de Sexta a Domingo -> Entrega na Segunda-feira da OUTRA semana.
    Serve para "agora" (POST /pedidos) e para pedidos ja gravados (data_pedido),
    assim os dois nunca discordam.
    """
    dia_da_semana = momento.weekday()

    if dia_da_semana <= 3:
        # Se for de Segunda a Quinta, entrega na segunda da proxima semana
        dias_ate_entrega = 7 - dia_da_semana
    else:
        # Se for de Sexta a Domingo, pula uma segunda e entrega na outra
        dias_ate_entrega = (7 - dia_da_semana) + 7

    return (momento + timedelta(days=dias_ate_entrega)).date()

def calcular_data_entrega_pedido() -> datetime:
    """Data da entrega de um pedido feito agora (meia-noite, fuso de Brasilia)."""
    data_entrega = calcular_data_entrega(obter_data_atual_br())
    return BR_TIMEZONE.localize(datetime.combine(data_entrega, time.min))


@dataclass(frozen=True)
class Lote:
    """
    Lote de producao: pedidos de sexta 00:00 ate quinta 23:59, entregues na
    segunda seguinte. Calculado pelas datas (nao e tabela no banco).
    inicio/fim sao sem fuso, no horario de Brasilia, como data_pedido no banco.
    """
    data_entrega: date
    inicio: datetime  # sexta 00:00 (entra no lote)
    fim: datetime     # sexta seguinte 00:00 (NAO entra: data_pedido < fim)

    @property
    def ultimo_dia(self) -> date:
        """Quinta-feira, ultimo dia de pedidos (para exibir)."""
        return (self.fim - timedelta(days=1)).date()

def lote_da_entrega(data_entrega: date) -> Lote:
    """Lote entregue na segunda `data_entrega`."""
    if data_entrega.weekday() != 0:
        raise ValueError(f"Entrega precisa ser segunda-feira: {data_entrega}")

    # Pedidos de sex a dom de 10 a 8 dias antes e de seg a qui de 7 a 4 dias
    # antes vao para esta segunda (ver calcular_data_entrega).
    inicio = datetime.combine(data_entrega - timedelta(days=10), time.min)
    fim = datetime.combine(data_entrega - timedelta(days=3), time.min)
    return Lote(data_entrega=data_entrega, inicio=inicio, fim=fim)

def lote_aberto_atual() -> Lote:
    """Lote que esta recebendo pedidos agora (fecha na proxima quinta 23:59)."""
    return lote_da_entrega(calcular_data_entrega(obter_data_atual_br()))
