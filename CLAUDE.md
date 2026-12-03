# Marmitas do Ben (MVP) — instruções para o Claude

## Papel
Atue como Software Architect + Technical Mentor. Estou aprendendo arquitetura enquanto construo. Arquitetura simples, coerente e evolutiva, sem remendos que só funcionem para o teste atual.

## Início de cada sessão
1. A FONTE DA VERDADE É O CÓDIGO, não este arquivo. Antes de propor código, leia os arquivos relevantes e rode `git --no-pager log -8 --oneline` e `git --no-pager status -sb`.
2. Compare com a seção "Onde paramos" abaixo e me diga em 2-3 linhas o estado real e qual é o próximo passo. Não escreva código ainda.
3. Ao fim de cada passo concluído, atualize a seção "Onde paramos" (e regras/fluxo na hora em que mudarem), SEM commitar.
4. No fim da sessão: um único commit `docs: atualiza CLAUDE.md (...)` e, se eu quiser, o push.

## Como trabalhar comigo
- Um passo por vez. Mande SÓ o próximo passo e espere eu confirmar antes do seguinte. Nunca encadeie passos.
- Comandos exatos para Windows PowerShell (bloco copiável). Git sempre com `git --no-pager ...`.
- Fluxo (decidido em 18/11/2026): o Claude edita os arquivos, roda os comandos e faz os commits; eu supervisiono e dou OK em cada passo.
  - Cada passo: explicar o que vai fazer e por quê -> editar -> mostrar o diff -> eu testo/confiro e dou OK -> commit.
  - Comandos que exigem um terminal ocupado (Uvicorn) ou ferramentas fora do PATH (Beekeeper/SQL) continuam comigo: me passe o comando/SQL exato.
  - Push só quando eu pedir.
  - `main.py` tem acentos (UTF-8): salvar como UTF-8, não mexer nas linhas antigas.
  - `services/assinatura.py`: escrever SEM acentos (comentários e textos).
- Explique brevemente o POR QUÊ e onde fica cada responsabilidade, sem aula teórica. Se eu perguntar "qual comando eu rodo?", responda direto.
- Mudanças pequenas e incrementais. Preservar o que funciona. Testar cada etapa antes de avançar.
- Não invente campos que não existem no banco. Regra de negócio não definida: pergunte antes.
- Quando eu mandar um erro: (1) interprete, (2) causa provável, (3) o que verificar, (4) só então proponha alteração.
- Depois de editar, conferir com `git --no-pager diff` antes do commit (acréscimo = só linhas "+").
- Commits pequenos, arquivo por arquivo (nunca `git add .`), um commit por mudança independente. Mensagens no padrão `feat: ...` / `docs: ...` em português. Commit só depois do meu OK; push só quando eu pedir.
- Não recomece o projeto nem troque a arquitetura.

## Ambiente
- Windows, PowerShell, Python 3.14. Raiz: `C:\Users\eduet\OneDrive\Documentos\Marmitas_do_Ben`
- Venv: `backend\venv`. GitHub: eduetche-source/Marmitas_do_Ben (branch main).
- Dependências (`backend/requirements.txt`): fastapi 0.110.0, uvicorn 0.28.0, SQLAlchemy 2.1.1, psycopg2-binary 2.9.13, python-dotenv 1.2.4, pydantic 2.13.5 (Pydantic v2: `ConfigDict(from_attributes=True)` nos schemas de saída).
- Subir o servidor (a partir de `backend`, NÃO de `app`):
  ```powershell
  cd C:\Users\eduet\OneDrive\Documentos\Marmitas_do_Ben\backend
  venv\Scripts\activate
  uvicorn app.main:app --reload --reload-dir app
  ```
- O Uvicorn ocupa o terminal; uso um segundo terminal para Git etc. Nele é preciso ativar o venv antes de `python -c ...` (senão "No module named 'fastapi'"). `python -c` só funciona de dentro de `backend`.
- Swagger: http://127.0.0.1:8000/docs (F5 após mudanças; abrir o bloco certo da rota).
- Banco: PostgreSQL `marmitas_db`, conexão via `DATABASE_URL`.
- `.env` fica na RAIZ do projeto (NÃO em backend/; corrigido em 03/12/2026), no .gitignore. Variáveis: `DATABASE_URL`, `WHATSAPP_LOJA` (só dígitos, 55 + DDD + número; vazio = site sem botão do WhatsApp). Mudou o .env -> reiniciar o servidor. Ao inspecionar, listar só os NOMES das variáveis, nunca os valores.
- Uso o Beekeeper Studio; `psql` NÃO está no PATH. Passe SQL para eu colar (o Run só mostra o resultado da ÚLTIMA consulta; para ver várias, uma por vez).
- O `--reload` do Uvicorn às vezes TRAVA no Windows quando vários arquivos mudam em sequência (log mostra "Reloading..." sem "Started server process" depois) e o processo antigo segue servindo código velho. Antes de pedir teste, conferir no log que o reload terminou; se travou, reiniciar o servidor. Causa provável: conexão aberta do Swagger no navegador. Prática adotada: deixar o servidor DESLIGADO durante as edições e subir um novo só na hora dos testes.
- Ignorar avisos "LF will be replaced by CRLF". BOM na linha 1 de .py aparecendo como "-/+" no diff é inofensivo.

## Estrutura
```
database/   init.sql, seeds.sql, 002_compras_assinatura.sql, 003_status_pagamento_compras.sql, 004_preco_itens_pedido.sql
backend/app/
  database.py   engine, SessionLocal, Base, get_db
  config.py     configurações lidas do .env (WHATSAPP_LOJA); lugar da futura chave de desligar assinaturas
  main.py       rotas
  models/       produto.py (Produto, PedidoAvulso, ItemPedidoAvulso), cliente.py, assinatura.py (Assinatura, EscolhaAssinante, CompraAssinatura)
  schemas/      pedido.py, assinatura.py
  services/     cronograma.py, assinatura.py, pedido.py, cliente.py (identificar_cliente pelo WhatsApp)
```
- Não existe `__init__.py` (pacotes de namespace): não criar.
- Imports RELATIVOS sempre (`from .models.cliente import Cliente` no main; `from ..database import Base` em models/schemas/services; `from .cronograma import ...` entre services). Nunca `from app...`.

## Arquitetura
routes (main.py) -> schemas -> services -> models/database
- routes: HTTP, status codes, Depends, HTTPException. Rotas finas.
- schemas: validação de entrada/saída (Pydantic).
- models: mapeamento do banco e relacionamentos.
- services: regras de negócio. Não conhecem HTTP: levantam exceções de domínio e o main.py traduz em HTTPException.
- NÃO usar `Base.metadata.create_all()`. O banco já existe; SQLAlchemy é só ORM. Alembic fica para o futuro.
- Mudança de banco: primeiro o SQL (arquivo novo em `database/`, padrão `00N_*.sql`, re-executável com IF NOT EXISTS), depois o model espelhando o SQL.

## Banco
Tabelas: produtos, clientes, pedidos_avulsos, itens_pedido_avulso, assinaturas, escolhas_assinante, compras_assinatura.
- **assinaturas**: id, cliente_id (INT NOT NULL UNIQUE, FK clientes ON DELETE CASCADE), plano_marmitas INT NOT NULL, saldo_restante INT NOT NULL, status VARCHAR(20) NOT NULL DEFAULT 'Pendente', data_inicio TIMESTAMP. Um cliente tem no máximo UMA assinatura; renovar NÃO cria outra: gera uma compra, e o saldo é creditado na mesma linha quando o pagamento é confirmado.
- **escolhas_assinante**: id, cliente_id (FK clientes ON DELETE CASCADE), produto_id (FK produtos, sem ondelete), quantidade INT NOT NULL DEFAULT 1, data_escolha. NÃO tem assinatura_id/status/ciclo/data de entrega. Relação com assinatura é indireta via cliente_id: NÃO criar relacionamento direto Assinatura -> EscolhaAssinante.
- **compras_assinatura**: id, cliente_id (FK ON DELETE CASCADE), plano_marmitas, data_compra, status_pagamento ('Pendente' | 'Paga' | 'Cancelada', adicionada em `003_status_pagamento_compras.sql`). Uma linha por compra de plano (inicial e cada renovação). No máximo UMA compra Pendente por cliente (índice único parcial). Pagamento continua manual: eu confirmo pela API.
- **pedidos_avulsos.entregue_em** (TIMESTAMP NULL, `005_entrega_pedidos.sql`, 03/12/2026): NULL = não entregue; preenchido = quando foi entregue. Entrega é separada do pagamento.
- Fuso do banco: `SHOW timezone` = America/Sao_Paulo (conferido em 03/12/2026): `data_pedido` já está no horário de Brasília.
- Produtos (todos ativos): ids 1-4 = ciclo 1, ids 5-8 = ciclo 2.

## Regras de negócio
1. Planos: 12, 16, 20 ou 24 marmitas (validados no schema).
2. Status da assinatura: Pendente (1ª compra ainda não paga), Ativa, Encerrada. Muda pelas rotas de confirmar pagamento / cancelar compra (regra 7), não mais à mão no banco. Só Ativa escolhe marmitas.
3. Saldo descontado na escolha; recusar se quantidade > saldo. Saldo 0 não encerra sozinho.
4. Escolhas sem limite semanal, só o saldo manda. Produto precisa estar ativo e no ciclo atual.
5. Pedido avulso segue o MESMO cardápio: só aceita produto ativo e do ciclo atual (confirmado em 18/11/2026).
6. Ciclo (services/cronograma.py): semana ISO, paridade, fuso America/Sao_Paulo; seg-qui = ciclo da semana atual, sex-dom = da seguinte.
7. SALDO SÓ ENTRA QUANDO O PAGAMENTO É CONFIRMADO (decidido em 18/11/2026; substitui a regra antiga em que a renovação somava o saldo e voltava para Pendente). Motivo: cliente que renova e não paga não pode ganhar marmitas, nem perder as sobras já pagas.
   | Ação | Compra | Saldo | Status da assinatura |
   |---|---|---|---|
   | Contratar (1ª vez) | nova, Pendente | 0 | Pendente |
   | Renovar | nova, Pendente | não muda | não muda (Ativa continua escolhendo) |
   | Confirmar pagamento | Pendente -> Paga | + plano | -> Ativa; plano_marmitas = plano pago |
   | Cancelar compra | Pendente -> Cancelada | não muda | não muda; se a assinatura era Pendente (1ª compra) -> Encerrada |
   - Renovar com compra Pendente em aberto -> 409. Cliente inexistente ou sem assinatura -> 404.
   - Confirmar/cancelar sem compra Pendente -> 409.
   - Compras anteriores a esta regra foram marcadas como Paga (o saldo delas já tinha sido somado).
8. Mapeamento de erros: 404 cliente/assinatura/produto inexistente; 409 conflito de estado (assinatura não Ativa ao escolher; já existe compra Pendente ao renovar; não há compra Pendente ao confirmar/cancelar; cliente já tem assinatura); 422 produto inativo/fora do ciclo; 422 quantidade > saldo; 422 dados inválidos (Pydantic).
9. TODA AÇÃO DE ADMIN PRECISA TER COMO DESFAZER (decidido em 03/12/2026): "cliquei errado" não pode ser definitivo. Pedido avulso: confirmar-pagamento <-> desfazer-pagamento; cancelar <-> reabrir; marcar-entregue <-> desfazer-entrega. Exceção consciente: ações da assinatura (confirmar/cancelar compra) não têm desfazer.
10. Lotes de produção do pedido avulso (decidido em 03/12/2026):
   - Lote = pedidos de sexta 00:00 até quinta 23:59 (fuso SP), entregues na segunda seguinte (entrega - 10 dias até entrega - 4 dias). Mesmo ciclo de cardápio. Calculado pelas datas, NÃO é tabela.
   - Sempre existe um lote ABERTO (recebendo pedidos); quinta 23:59 ele FECHA e vai para produção.
   - Lote fechado fica "concluído" quando todos os pedidos não cancelados estão Pagos E entregues (calculado).
   - Entrega: pode marcar entregue pedido Pendente (paga depois); Cancelado não pode ser entregue nem conta para concluir; pedido entregue NÃO pode ser cancelado (desfazer a entrega antes).
   - Produção conta Pagos e Pendentes separados por produto; Cancelados não entram.
11. Desconto por quantidade (decidido em 03/12/2026): pedido com 5 marmitas ou mais (SOMANDO todos os sabores) -> marmita de 23,90 sai por 21,90 (8,37%; produto com outro preço recebe o mesmo percentual, arredondado em centavos). Frete sem desconto. Calculado SÓ no backend (constantes no topo de `services/pedido.py`); o site só exibe.

## O que já funciona (testado no Swagger) — NÃO quebrar
- `GET /` -> Online
- `GET /marmitas-ativas` -> produtos ativos do ciclo atual + `pedidos_ate` (quinta) e `data_entrega` (segunda) do lote aberto
- Site do cliente: http://127.0.0.1:8000/site/ (cardápio da semana, carrinho com prévia do desconto, formulário que lembra os dados no aparelho, envio do pedido; celular e computador)
- `POST /pedidos` -> 201, Pendente, frete fixo 10.00, previsão de entrega, `valor_total` (preço gravado no item na hora da venda). Corpo (20A, 03/12/2026): `{"cliente": {"nome": "Ana", "whatsapp": "(51) 99999-0000", "rua": "Rua X", "numero": "10", "bairro": "Centro"}, "itens": [{"produto_id": N, "quantidade": 2}]}` com N do ciclo ATUAL (ver GET /marmitas-ativas). Cliente identificado pelo WhatsApp (guardado só com dígitos): não existe -> cadastra (cidade padrão Porto Alegre); existe -> atualiza nome e endereço (vale o último informado, decidido em 03/12/2026). Erros: 404 produto; 422 produto inativo/fora do ciclo; 422 sem itens, quantidade < 1, campo vazio, WhatsApp fora de 10-13 dígitos. Item inválido recusa o pedido inteiro (nem o cliente é gravado). Lógica em `services/pedido.py` + `services/cliente.py`.
- `POST /assinaturas` -> `{"cliente_id": N, "plano_marmitas": 12}`. 201 Pendente com saldo 0 + compra Pendente; 409 já tem; 404 cliente; 422 plano.
- `POST /assinaturas/{cliente_id}/escolhas` -> `{"produto_id": N, "quantidade": N}`. 201 com `{"escolha": {...}, "saldo_restante": N}`. Funciona também com renovação Pendente em aberto (usa as sobras). Erros conforme regra 8; nenhum erro desconta saldo.
- `POST /assinaturas/{cliente_id}/renovacoes` -> `{"plano_marmitas": 12}`. 201 com a COMPRA Pendente (saldo/status não mudam); 409 se já há compra Pendente; 404 cliente/assinatura; 422 plano.
- `POST /assinaturas/{cliente_id}/confirmar-pagamento` (sem corpo) -> 200 com a assinatura: compra Paga, saldo += plano, plano atualizado, Ativa (também reativa Encerrada). 409 sem compra Pendente; 404.
- `POST /assinaturas/{cliente_id}/cancelar-compra` (sem corpo) -> 200 com a assinatura: compra Cancelada, saldo intacto; 1ª compra (Pendente) -> Encerrada. 409 sem compra Pendente; 404.
- `GET /assinaturas/{cliente_id}` -> 200 `{"assinatura": {...}, "compra_pendente": {...} | null}`; 404 cliente/assinatura.
- `GET /assinaturas/{cliente_id}/compras` -> 200 lista de compras, mais recente primeiro; 404 cliente/assinatura.
- `GET /pedidos-pendentes` (admin) -> 200 lista de pedidos avulsos Pendentes, mais antigo primeiro, com cliente, itens, status e valor_total; `[]` se não houver.
- `POST /pedidos/{pedido_id}/confirmar-pagamento` e `POST /pedidos/{pedido_id}/cancelar` (admin, sem corpo) -> 200 com o pedido (Pago / Cancelado); 404 pedido; 409 se não está Pendente; cancelar pedido entregue -> 409.
- `POST /pedidos/{pedido_id}/marcar-entregue` e `POST /pedidos/{pedido_id}/desfazer-entrega` (admin, sem corpo) -> 200 com o pedido (`entregue_em` preenchido / vazio); 404 pedido; 409 Cancelado, já entregue (marcar) ou não entregue (desfazer).
- `POST /pedidos/{pedido_id}/desfazer-pagamento` (Pago -> Pendente) e `POST /pedidos/{pedido_id}/reabrir` (Cancelado -> Pendente) (admin, sem corpo) -> 200 com o pedido; 404 pedido; 409 com o status atual.
- `GET /producao-da-semana` (admin) -> 200 lista de lotes (regra 10), mais antigo primeiro: lote aberto + fechados não concluídos. Cada lote: data_entrega, pedidos_de, pedidos_ate (quinta), situacao (Aberto/Fechado), resumo (contagem de PEDIDOS: pedidos/pagos/pendentes/entregues), produtos (MARMITAS: pagas/pendentes/total) e pedidos (pedido_id, cliente_nome, status_pagamento, entregue_em). Cancelados não entram.
- Rotas de confirmar/cancelar são de ADMIN e ainda não têm login (ver pendência de segurança).

## Onde paramos (atualizado em 03/12/2026)
RESUMO: blocos 14 a 17 CONCLUÍDOS e testados; 18a e 18b feitos. Foco mudou para a venda avulsa: 19A, 19B, 19C, bloco 19 CONCLUÍDO (19D = entrega + produção por lote; 19E = desfazer pagamento / reabrir). O site deve ir ao ar SEM assinatura no início (03/12/2026). Bloco 20 (frontend do cliente) EM ANDAMENTO: bloco 20 CONCLUÍDO (site do cliente: cardápio, carrinho com desconto da regra 11, envio do pedido e botão do WhatsApp da loja). Próximo: item 5 do roteiro (login + painel de admin), decidir comigo antes; pendências de publicação logo abaixo. Regras dos lotes na regra 10. Detalhes de cada passo antigo estão no `git log`.

Histórico curto:
- Bloco 14 (renovação) e 15 (push): 18/11.
- Bloco 16 (POST /pedidos): lógica movida para `services/pedido.py`; valida cardápio atual (422). (A validação de cliente 404 saiu no 20A: cliente agora vem no corpo.)
- Bloco 17 (pagamento das compras, regra 7): coluna `status_pagamento` (SQL 003), contratar com saldo 0, renovar só cria compra Pendente, rotas confirmar-pagamento e cancelar-compra (compartilham `_buscar_compra_pendente`). Testes finais 17g OK em 19/11: Encerrada renova e volta Ativa ao confirmar; escolha funciona com renovação em aberto; POST /pedidos 201. Clientes 2 e 3 (sobra do modelo antigo) marcados como Ativa no banco em 19/11.

Roteiro combinado (18/11/2026), nesta ordem:
1. ~~Terminar o bloco 17.~~ (feito em 19/11)
2. **Bloco 18 (EM ANDAMENTO): rotas GET** (as 4 aprovadas em 19/11):
   - **18a (feito, 394ada8 + 14441d0, testado):** `GET /assinaturas/{cliente_id}` -> `{"assinatura": {...}, "compra_pendente": {...} | null}`. Service `consultar_assinatura` (só leitura). Extraído `_consultar_compra_pendente`, usado também por renovar e `_buscar_compra_pendente` (renovar/confirmar retestados).
   - **18b (feito, e500aa5, testado):** `GET /assinaturas/{cliente_id}/compras` -> lista de compras (mais recente primeiro; desempate por id). Service `listar_compras` (só leitura). 404 cliente/assinatura.
   - **MUDANÇA DE FOCO (19/11/2026):** a assinatura não vendeu nenhuma na prática; o foco agora é a VENDA AVULSA. O código de assinatura fica como está (funciona, testado), sem investir mais. 18c (`GET /compras-pendentes`) e 18d saíram da fila e viraram o bloco 19.
3. **Bloco 19 (CONCLUÍDO em 03/12/2026): pedido avulso completo**, nesta ordem:
   - **19A (feito, b283a43 + 5e1c9f1 + ec54786, testado):** SQL 004 executado (coluna `preco_unitario` NOT NULL em itens_pedido_avulso; itens antigos, todos de teste, receberam o preço atual). Service copia `produto.preco` para o item e soma o total em Decimal (frete virou `Decimal("10.00")`: dinheiro nunca em float). `POST /pedidos` devolve `"valor_total"` (string, ex.: "57.80").
   - **19B (feito, ab48bae + 41afa10, testado):** `GET /pedidos-pendentes` (admin, sem login) -> lista do mais antigo para o mais novo, com cliente (id, nome, whatsapp), itens (produto_nome, quantidade, preco_unitario), valor_frete e valor_total (calculado pelo preço gravado no item). Service `listar_pedidos_pendentes` com `selectinload` (evita uma consulta por pedido); devolve dataclasses `PedidoPendente`/`ItemPendente`.
   - **19C (feito, bad324d + 2c24a22, testado):** `POST /pedidos/{pedido_id}/confirmar-pagamento` (Pendente -> Pago) e `POST /pedidos/{pedido_id}/cancelar` (Pendente -> Cancelado), admin, sem corpo, 200 com o pedido. 404 pedido inexistente; 409 se não está Pendente (mensagem mostra o status atual). Decidido em 19/11: status no masculino ("Pago"/"Cancelado", é o pedido); pedido Pago NÃO pode ser cancelado (devolução seria outro fluxo, futuro). Schema renomeado para `PedidoDetalheSchema` (+ `status_pagamento`); service com `_montar_detalhe` (total pelo preço do item) e `_buscar_pedido_pendente` (trava com with_for_update).
   - **19D (EM ANDAMENTO): entrega + produção por lote** (regras 9 e 10, decididas em 03/12/2026):
     - **19D-1 (feito, 75ce539 + 2cb14d5, testado):** SQL 005 executado (coluna `entregue_em`) e model `PedidoAvulso.entregue_em`. GET /pedidos-pendentes segue 200.
     - **19D-2 (feito, b508e2a + c9c076d + 9da3b42, testado):** `POST /pedidos/{pedido_id}/marcar-entregue` e `POST /pedidos/{pedido_id}/desfazer-entrega` (admin). 404 pedido; 409 Cancelado / já entregue / não entregue. Cancelar pedido entregue -> 409. Service com `_buscar_pedido_travado` (usado pelas 4 ações). `entregue_em` na resposta de todas as rotas de admin de pedido.
     - **19D-3 (feito, 2678807, testado com datas fixas):** `cronograma.py` ganhou `calcular_data_entrega(momento)` (regra antiga para qualquer data; `calcular_data_entrega_pedido()` passou a chamá-la), `Lote` (data_entrega, inicio = sexta 00:00, fim = sexta seguinte 00:00 EXCLUSIVO, `ultimo_dia` = quinta), `lote_da_entrega(data)` (só segunda) e `lote_aberto_atual()`. Consulta: `data_pedido >= inicio AND data_pedido < fim`.
     - **19D-4 (feito, f49e381 + b579be0 + 4f3534f, testado):** `GET /producao-da-semana` -> lote aberto + lotes fechados ainda não concluídos. Service `listar_producao` (2 consultas; cada pedido vai para o lote de `calcular_data_entrega(data_pedido)`). NÃO testado ainda: lote sumir ao ser concluído (exige pagar/cancelar, sem volta até o 19E) -> testar no 19E.
   - **19E (feito, 8f38e29 + 31d8090, testado):** `POST /pedidos/{pedido_id}/desfazer-pagamento` (Pago -> Pendente; entrega não muda) e `POST /pedidos/{pedido_id}/reabrir` (Cancelado -> Pendente; volta à produção no lote da sua data). 404; 409 com status atual. Teste pendente do 19D-4 feito: lote pago E entregue some da produção e volta ao desfazer. Assinatura ficou FORA do desfazer (decidido em 03/12/2026: saldo creditado pode já ter sido usado).
   - **Bloco 19 CONCLUÍDO em 03/12/2026.**
   - (Assinatura, se voltar a importar: `GET /compras-pendentes` com nome/WhatsApp, aprovado em 19/11.)
4. **Bloco 20 (EM ANDAMENTO): frontend do CLIENTE** (cardápio da semana + fazer pedido), sem login. Decidido em 03/12/2026: HTML + CSS + JS simples (sem React, sem Node/build), servido pelo próprio FastAPI (mesma origem: sem CORS); site SEM assinatura; no fim, a página abre o WhatsApp do cliente (link wa.me) com a mensagem do pedido pronta para o WhatsApp DA LOJA (número fica numa configuração; ainda preciso informar).
   - **20A (feito, 3312597 + c2aedd9 + 000292a + 8b358e5, testado):** `POST /pedidos` recebe `cliente` (nome, whatsapp, rua, numero, bairro) em vez de `cliente_id`; `services/cliente.py` com `identificar_cliente` (não faz commit); service de pedido valida TODOS os itens antes de mexer no cliente e grava tudo num commit. Schema: WhatsApp só dígitos (10-13), campos sem espaços nas pontas e não vazios, >= 1 item, quantidade >= 1. Saiu `PedidoClienteNaoEncontradoError`.
   - **20B (feito, 1f5f24d + 56603e0, testado em 375px e 1280px):** pasta `frontend/` (index.html, estilo.css com cores em variáveis no `:root`, app.js) servida em http://127.0.0.1:8000/site/ via `app.mount("/site", StaticFiles(...))` no FIM do main.py (raiz `/` continua "Online"; decidir na publicação se o site vai para a raiz). `GET /marmitas-ativas` ganhou `pedidos_ate` e `data_entrega` (de `lote_aberto_atual()`; o JS não faz conta de calendário). JS monta o DOM só com `textContent` (nunca innerHTML com dados da API). Frontend não precisa reiniciar o Uvicorn (arquivos lidos do disco a cada pedido; F5 no navegador).
   - Visual (cores, textos do topo) fica para DEPOIS, combinado em 03/12/2026: trocar as variáveis do `:root` em `frontend/estilo.css`.
   - **20C-1 (feito, ce2e97e + 4ae028d, testado):** desconto por quantidade (regra 11) no `criar_pedido_avulso`: grava o preço COBRADO em `preco_unitario` (sem SQL novo; totais de produção/pendentes/confirmar continuam certos). `GET /marmitas-ativas` ganhou `valor_frete`, `desconto` {quantidade_minima, percentual} e `preco_com_desconto` em cada produto (lista montada explicitamente no main.py).
   - **20C-2 (feito, 7954994, testado no navegador em 375px + pedido real nº 22, cancelado):** carrinho (contador − 0 + em cada cartão, barra fixa no rodapé com total e prévia do desconto) + aviso "A partir de 5 marmitas, cada uma sai por R$ 21,90" + formulário (nome, WhatsApp, rua, número, bairro) + enviar pedido. Decidido em 03/12/2026: SEM pedido mínimo; LEMBRAR os dados do cliente no aparelho (localStorage); botão travado durante o envio; erros em português claro; sucesso mostra nº do pedido e total DEVOLVIDO pela API. Três "telas" na mesma página (tela-cardapio / tela-finalizar / tela-sucesso, trocadas por `mostrarTela`); valores da prévia em centavos inteiros; localStorage com chave `marmitasDoBen.cliente` (try/catch: funciona sem). Não testados (difíceis de provocar): erro "marmita saiu do cardápio" na virada de quinta e erro de rede.
   - Como testar telas no navegador sem clicar: página temporária `frontend/_teste.html` com iframe do /site/ que clica sozinha + prints do Edge headless (`msedge --headless=new --screenshot`); APAGAR depois, nunca commitar. Headless não abre janela com menos de ~500px: usar iframe de 375px.
   - **20D (feito, 5573b8b + fcad41d + addf1a0, testado):** `backend/app/config.py` lê `WHATSAPP_LOJA` do .env; `GET /marmitas-ativas` devolve `whatsapp_loja` (null se vazio). Tela de sucesso: botão verde "Enviar pedido pelo WhatsApp" -> `https://wa.me/<numero>?text=...` com nº do pedido, itens, total (da API), entrega, nome e endereço. Sem número -> sem botão.
   - **Bloco 20 CONCLUÍDO em 03/12/2026** (o cliente já faz o pedido inteiro pelo site). Visual (cores) fica para depois.
5. Painel de admin junto com o login.
- Antes de publicar (decidido em 03/12/2026): o site vai ao ar SEM assinatura no início. Desligar as rotas `/assinaturas` na API publicada (religáveis por configuração), não apagar o código. Decidir o "como" na hora de publicar.
- Pendência de segurança (OBRIGATÓRIA antes de publicar na internet): rotas de admin (confirmar/cancelar de assinatura e de pedido, desfazer pagamento/reabrir, marcar/desfazer entrega, GET /pedidos-pendentes com WhatsApp dos clientes, GET /producao-da-semana com nomes) não têm login.
- Talvez: rota para encerrar assinatura Ativa (Ativa -> Encerrada), se eu quiser.
- (Resolvido no 20A: o cliente é cadastrado pelo próprio POST /pedidos.)
- Limitação conhecida (20A): dois PRIMEIROS pedidos simultâneos com o mesmo WhatsApp novo -> o segundo dá 500 (violação do UNIQUE). Raro; tratar se acontecer.
- Limpeza opcional: import `calcular_data_entrega_pedido` sem uso no main.py.

Dados de teste em 19/11/2026 (conferir no banco): todas as assinaturas Ativa — cliente 1 = plano 20, saldo 52; cliente 2 = plano 12, saldo 24 (renovou e pagou no teste do 18a); cliente 3 = plano 20, saldo 32; cliente 4 ("Cliente Teste 4", criado direto no banco) = plano 12, saldo 12. compras_assinatura: 11 linhas, nenhuma Pendente. Pedidos avulsos (19/11, fim da sessão): pedido 1 = Pago, pedido 2 = Cancelado, os demais (3 em diante, 14 pedidos) Pendentes; todos de teste. Em 03/12/2026 (teste do 20A): cliente 5 "Cliente Teste Site" (51900000005, Rua B 22, Bom Fim) e pedidos 17 e 18 dele, ambos Cancelados; pedidos 19, 20 e 21 (teste do desconto, 20C-1), 22 (teste do site, 20C-2), 23 (teste do Eduardo pelo site, cliente "Eduardo Etchepare") e 24 (teste do 20D) também Cancelados.

## Pendências conhecidas (NÃO mexer sem eu pedir)
1. `database/init.sql` desatualizado: falta coluna `ciclo_cardapio` em produtos; `produtos.ativo` DEFAULT FALSE no SQL vs default=True no modelo. Resolver com SQL complementar (padrão 00N_*.sql).
2. (Resolvida em 18/11/2026: POST /pedidos valida cliente -> 404.)
3. `PedidoAvulso.cliente_id` sem ondelete e `Cliente.pedidos_avulsos` sem cascade (SQL tem ON DELETE CASCADE). Sem efeito hoje.
4. Estética: arquivos sem newline no fim. (Os espaços sobrando após `db.add(nova)` saíram no 17c.)
5. Pagamento no site: estender compras_assinatura quando existir.
6. Dados de teste inconsistentes (cliente 2 plano 16 saldo 12). Sem efeito.
7. Exceções comuns repetidas entre services (cliente/produto não encontrado). Hoje as de pedido levam prefixo `Pedido` para não colidir com as de assinatura. Futuro: juntar num `services/erros.py`.
8. Ideia (não pedida ainda): "modo cardápio completo" para liberar os dois ciclos numa semana especial, via configuração, sem mexer em `ciclo_cardapio`.
