// Site do cliente: cardápio da semana, carrinho e envio do pedido.
// As regras (ciclo, prazo, frete, desconto) ficam no backend; aqui só
// mostramos uma PRÉVIA. O total que vale é o devolvido pela API ao gravar.

const formatoReal = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const formatoPercentual = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
const DIAS_SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

// Dados do cliente lembrados NESTE aparelho (decidido em 03/12/2026).
const CHAVE_CLIENTE = "marmitasDoBen.cliente";
const CAMPOS_CLIENTE = ["nome", "whatsapp", "rua", "numero", "bairro"];

const estado = {
  cardapio: null,             // resposta do GET /marmitas-ativas
  produtosPorId: new Map(),   // id -> produto
  carrinho: new Map(),        // id -> quantidade
};

const elemento = (id) => document.getElementById(id);

// ---------- Formatação ----------

// Contas de dinheiro em centavos inteiros (evita erro de arredondamento do float).
function centavos(valor) {
  return Math.round(Number(valor) * 100);
}

function formatarCentavos(valorCentavos) {
  return formatoReal.format(valorCentavos / 100);
}

// "2026-12-07" -> "segunda 07/12". Monta a data pelas partes para não
// sofrer com fuso horário (new Date("2026-12-07") seria meia-noite UTC).
function formatarDia(dataIso) {
  const [ano, mes, dia] = dataIso.split("-").map(Number);
  const data = new Date(ano, mes - 1, dia);
  const diaMes = `${String(dia).padStart(2, "0")}/${String(mes).padStart(2, "0")}`;
  return `${DIAS_SEMANA[data.getDay()]} ${diaMes}`;
}

function plural(quantidade, singular, pluralTexto) {
  return `${quantidade} ${quantidade === 1 ? singular : pluralTexto}`;
}

// ---------- Carrinho (prévia) ----------

function calcularTotais() {
  let quantidade = 0;
  let subtotal = 0;
  let subtotalComDesconto = 0;

  for (const [id, qtd] of estado.carrinho) {
    const produto = estado.produtosPorId.get(id);
    quantidade += qtd;
    subtotal += centavos(produto.preco) * qtd;
    subtotalComDesconto += centavos(produto.preco_com_desconto) * qtd;
  }

  const minimo = estado.cardapio.desconto.quantidade_minima;
  const comDesconto = quantidade >= minimo;
  const desconto = comDesconto ? subtotal - subtotalComDesconto : 0;
  const frete = quantidade > 0 ? centavos(estado.cardapio.valor_frete) : 0;

  return {
    quantidade,
    subtotal,
    desconto,
    frete,
    total: subtotal - desconto + frete,
    comDesconto,
    faltamParaDesconto: Math.max(0, minimo - quantidade),
  };
}

function alterarQuantidade(produtoId, variacao) {
  const nova = Math.max(0, (estado.carrinho.get(produtoId) || 0) + variacao);
  if (nova === 0) {
    estado.carrinho.delete(produtoId);
  } else {
    estado.carrinho.set(produtoId, nova);
  }
  atualizarCardapio();
}

// ---------- Tela 1: cardápio ----------

function mostrarPrazo(dados) {
  // Cada parte fica inteira numa linha (no celular quebra entre as duas,
  // nunca no meio de "Entrega segunda 07/12").
  const prazo = elemento("prazo");
  prazo.replaceChildren();
  const partes = [
    `Pedidos até ${formatarDia(dados.pedidos_ate)}`,
    `Entrega ${formatarDia(dados.data_entrega)}`,
  ];
  partes.forEach((texto, indice) => {
    if (indice > 0) {
      prazo.appendChild(document.createTextNode(" · "));
    }
    const parte = document.createElement("span");
    parte.className = "prazo-parte";
    parte.textContent = texto;
    prazo.appendChild(parte);
  });
  prazo.hidden = false;
}

function mostrarAvisoDesconto(dados) {
  const minimo = dados.desconto.quantidade_minima;
  const precos = new Set(dados.produtos.map((p) => centavos(p.preco_com_desconto)));
  const aviso = elemento("aviso-desconto");

  // Todos com o mesmo preço: mostra o preço; senão, o percentual.
  aviso.textContent = precos.size === 1
    ? `A partir de ${minimo} marmitas, cada uma sai por ${formatarCentavos([...precos][0])}`
    : `A partir de ${minimo} marmitas, ${formatoPercentual.format(dados.desconto.percentual)}% de desconto em cada uma`;
  aviso.hidden = false;
}

// Cria os elementos com textContent (nunca innerHTML com dados da API).
function criarCartao(produto) {
  const item = document.createElement("li");
  item.className = "marmita";
  item.dataset.id = produto.id;

  const nome = document.createElement("h2");
  nome.className = "marmita-nome";
  nome.textContent = produto.nome;
  item.appendChild(nome);

  if (produto.descricao) {
    const descricao = document.createElement("p");
    descricao.className = "marmita-descricao";
    descricao.textContent = produto.descricao;
    item.appendChild(descricao);
  }

  const rodape = document.createElement("div");
  rodape.className = "marmita-rodape";

  // Preço: normal; com 5+ no carrinho, o normal riscado + o com desconto.
  const preco = document.createElement("p");
  preco.className = "marmita-preco";
  const precoNormal = document.createElement("span");
  precoNormal.className = "preco-normal";
  precoNormal.textContent = formatarCentavos(centavos(produto.preco));
  const precoDesconto = document.createElement("span");
  precoDesconto.className = "preco-desconto";
  precoDesconto.textContent = formatarCentavos(centavos(produto.preco_com_desconto));
  precoDesconto.hidden = true;
  preco.append(precoNormal, precoDesconto);

  const contador = document.createElement("div");
  contador.className = "contador";

  const menos = document.createElement("button");
  menos.type = "button";
  menos.className = "contador-botao";
  menos.textContent = "−";
  menos.setAttribute("aria-label", `Tirar uma ${produto.nome}`);
  menos.addEventListener("click", () => alterarQuantidade(produto.id, -1));

  const quantidade = document.createElement("span");
  quantidade.className = "contador-quantidade";
  quantidade.setAttribute("aria-live", "polite");
  quantidade.textContent = "0";

  const mais = document.createElement("button");
  mais.type = "button";
  mais.className = "contador-botao";
  mais.textContent = "+";
  mais.setAttribute("aria-label", `Adicionar uma ${produto.nome}`);
  mais.addEventListener("click", () => alterarQuantidade(produto.id, +1));

  contador.append(menos, quantidade, mais);
  rodape.append(preco, contador);
  item.appendChild(rodape);

  return item;
}

// Atualiza contadores, preços dos cartões e a barra do carrinho.
function atualizarCardapio() {
  const totais = calcularTotais();

  document.querySelectorAll(".marmita").forEach((cartao) => {
    const qtd = estado.carrinho.get(Number(cartao.dataset.id)) || 0;
    cartao.querySelector(".contador-quantidade").textContent = String(qtd);
    cartao.querySelector(".contador-botao").disabled = qtd === 0;
    cartao.classList.toggle("selecionada", qtd > 0);
    cartao.querySelector(".preco-normal").classList.toggle("preco-riscado", totais.comDesconto);
    cartao.querySelector(".preco-desconto").hidden = !totais.comDesconto;
  });

  const barra = elemento("barra-carrinho");
  const naTelaCardapio = !elemento("tela-cardapio").hidden;
  barra.hidden = !(naTelaCardapio && totais.quantidade > 0);
  document.body.classList.toggle("com-barra", !barra.hidden);

  if (totais.quantidade > 0) {
    elemento("barra-resumo").textContent =
      `${plural(totais.quantidade, "marmita", "marmitas")} · ${formatarCentavos(totais.total)}`;
    elemento("barra-desconto").textContent = totais.comDesconto
      ? "Desconto aplicado! (frete incluso)"
      : `Faltam ${totais.faltamParaDesconto} para o desconto (frete incluso)`;
  }
}

// ---------- Troca de telas ----------

function mostrarTela(nome) {
  elemento("tela-cardapio").hidden = nome !== "cardapio";
  elemento("tela-finalizar").hidden = nome !== "finalizar";
  elemento("tela-sucesso").hidden = nome !== "sucesso";
  atualizarCardapio();
  window.scrollTo(0, 0);
}

// ---------- Tela 2: finalizar ----------

function linhaValor(rotulo, texto, classe) {
  const linha = document.createElement("div");
  linha.className = `valor-linha ${classe || ""}`.trim();
  const nome = document.createElement("span");
  nome.textContent = rotulo;
  const valor = document.createElement("span");
  valor.textContent = texto;
  linha.append(nome, valor);
  return linha;
}

function montarResumo() {
  const totais = calcularTotais();

  const lista = elemento("resumo-itens");
  lista.replaceChildren();
  for (const [id, qtd] of estado.carrinho) {
    const produto = estado.produtosPorId.get(id);
    const unitario = centavos(totais.comDesconto ? produto.preco_com_desconto : produto.preco);
    const item = document.createElement("li");
    const nome = document.createElement("span");
    nome.textContent = `${qtd}x ${produto.nome}`;
    const valor = document.createElement("span");
    valor.textContent = formatarCentavos(unitario * qtd);
    item.append(nome, valor);
    lista.appendChild(item);
  }

  const valores = elemento("resumo-valores");
  valores.replaceChildren(linhaValor("Subtotal", formatarCentavos(totais.subtotal)));
  if (totais.desconto > 0) {
    valores.appendChild(
      linhaValor("Desconto (5+ marmitas)", `− ${formatarCentavos(totais.desconto)}`, "valor-desconto")
    );
  }
  valores.append(
    linhaValor("Frete", formatarCentavos(totais.frete)),
    linhaValor("Total", formatarCentavos(totais.total), "valor-total"),
  );
}

// localStorage pode falhar (aba anônima, bloqueio): o site funciona sem ele.
function lerClienteSalvo() {
  try {
    return JSON.parse(localStorage.getItem(CHAVE_CLIENTE)) || {};
  } catch {
    return {};
  }
}

function salvarCliente(dados) {
  try {
    localStorage.setItem(CHAVE_CLIENTE, JSON.stringify(dados));
  } catch {
    // Sem problema: só não vai lembrar na próxima vez.
  }
}

function abrirFinalizacao() {
  montarResumo();

  const form = elemento("form-pedido");
  const salvo = lerClienteSalvo();
  CAMPOS_CLIENTE.forEach((campo) => {
    if (!form.elements[campo].value && salvo[campo]) {
      form.elements[campo].value = salvo[campo];
    }
  });
  mostrarErroEnvio("");
  mostrarTela("finalizar");
}

function mostrarErroEnvio(texto) {
  const erro = elemento("erro-envio");
  erro.textContent = texto;
  erro.hidden = !texto;
}

// Traduz a resposta de erro da API numa mensagem para o cliente.
function mensagemDeErro(status, corpo) {
  const detalhe = corpo && corpo.detail;

  // 404/422 com texto = marmita que saiu do cardápio (ex.: virada de quinta).
  if ((status === 404 || status === 422) && typeof detalhe === "string") {
    return "Uma das marmitas não está mais disponível no cardápio. Recarregue a página e monte o pedido de novo.";
  }

  // 422 com lista = dados do formulário recusados pela validação.
  if (status === 422 && Array.isArray(detalhe)) {
    const campoWhatsapp = detalhe.some((erro) => (erro.loc || []).includes("whatsapp"));
    return campoWhatsapp
      ? "Confira o WhatsApp: use DDD + número, ex.: (51) 99999-0000."
      : "Confira os dados do formulário.";
  }

  return "Não foi possível enviar o pedido. Tente de novo em instantes.";
}

async function enviarPedido(evento) {
  evento.preventDefault();
  const form = elemento("form-pedido");

  const cliente = {};
  CAMPOS_CLIENTE.forEach((campo) => {
    cliente[campo] = form.elements[campo].value.trim();
  });

  // Mesma conferência do backend, só para avisar antes de enviar.
  const digitos = cliente.whatsapp.replace(/\D/g, "");
  if (digitos.length < 10 || digitos.length > 13) {
    mostrarErroEnvio("Confira o WhatsApp: use DDD + número, ex.: (51) 99999-0000.");
    form.elements.whatsapp.focus();
    return;
  }

  const itens = [...estado.carrinho].map(([produtoId, quantidade]) => ({
    produto_id: produtoId,
    quantidade,
  }));

  // Trava o botão: evita pedido duplicado por clique duplo.
  const botao = elemento("botao-enviar");
  botao.disabled = true;
  botao.textContent = "Enviando...";
  mostrarErroEnvio("");

  try {
    const resposta = await fetch("/pedidos", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cliente, itens }),
    });
    const corpo = await resposta.json().catch(() => null);

    if (!resposta.ok) {
      mostrarErroEnvio(mensagemDeErro(resposta.status, corpo));
      return;
    }

    // Guarda os itens antes de limpar o carrinho: vão na mensagem do WhatsApp.
    const itensEnviados = [...estado.carrinho].map(([produtoId, quantidade]) => ({
      nome: estado.produtosPorId.get(produtoId).nome,
      quantidade,
    }));

    salvarCliente(cliente);
    estado.carrinho.clear();
    mostrarSucesso(corpo, itensEnviados, cliente);
  } catch (erro) {
    console.error("Erro ao enviar o pedido:", erro);
    mostrarErroEnvio("Não foi possível enviar o pedido. Verifique sua internet e tente de novo.");
  } finally {
    botao.disabled = false;
    botao.textContent = "Enviar pedido";
  }
}

// ---------- Tela 3: sucesso ----------

// Mensagem pronta para o cliente mandar ao WhatsApp da loja.
function mensagemWhatsApp(pedido, itens, cliente) {
  return [
    `Olá! Fiz o pedido nº ${pedido.pedido_id} pelo site:`,
    ...itens.map((item) => `${item.quantidade}x ${item.nome}`),
    `Total: ${formatarCentavos(centavos(pedido.valor_total))}`,
    `Entrega: ${formatarDia(pedido.data_entrega_prevista)}`,
    `Nome: ${cliente.nome}`,
    `Endereço: ${cliente.rua}, ${cliente.numero} - ${cliente.bairro}`,
  ].join("\n");
}

function mostrarSucesso(pedido, itens, cliente) {
  // Total e data vêm da API (o que foi gravado), não da prévia.
  elemento("sucesso-texto").textContent =
    `Pedido nº ${pedido.pedido_id} · Total ${formatarCentavos(centavos(pedido.valor_total))} · ` +
    `Entrega ${formatarDia(pedido.data_entrega_prevista)}.`;

  // Botão do WhatsApp só se a loja configurou o número (WHATSAPP_LOJA no .env).
  const numeroLoja = estado.cardapio.whatsapp_loja;
  elemento("sucesso-whatsapp").hidden = !numeroLoja;
  if (numeroLoja) {
    const texto = encodeURIComponent(mensagemWhatsApp(pedido, itens, cliente));
    elemento("botao-whatsapp").href = `https://wa.me/${numeroLoja}?text=${texto}`;
  }

  mostrarTela("sucesso");
}

// ---------- Início ----------

async function carregarCardapio() {
  const mensagem = elemento("mensagem");
  const lista = elemento("cardapio");

  try {
    const resposta = await fetch("/marmitas-ativas");
    if (!resposta.ok) {
      throw new Error(`HTTP ${resposta.status}`);
    }
    const dados = await resposta.json();
    estado.cardapio = dados;
    estado.produtosPorId = new Map(dados.produtos.map((p) => [p.id, p]));

    mostrarPrazo(dados);

    if (dados.produtos.length === 0) {
      mensagem.textContent = "O cardápio desta semana ainda não foi publicado.";
      return;
    }

    mostrarAvisoDesconto(dados);
    dados.produtos.forEach((produto) => lista.appendChild(criarCartao(produto)));
    mensagem.hidden = true;
    atualizarCardapio();
  } catch (erro) {
    console.error("Erro ao carregar o cardápio:", erro);
    mensagem.textContent = "Não foi possível carregar o cardápio. Tente novamente em instantes.";
    mensagem.classList.add("erro");
  }
}

elemento("botao-fazer-pedido").addEventListener("click", abrirFinalizacao);
elemento("botao-voltar").addEventListener("click", () => mostrarTela("cardapio"));
elemento("botao-novo-pedido").addEventListener("click", () => mostrarTela("cardapio"));
elemento("form-pedido").addEventListener("submit", enviarPedido);

carregarCardapio();
