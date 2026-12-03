// Site do cliente: busca o cardápio da semana na API e monta a página.
// As regras (ciclo, prazo, entrega) ficam no backend; aqui só exibimos.

const formatoReal = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const DIAS_SEMANA = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];

// "2026-12-07" -> "segunda 07/12". Monta a data pelas partes para não
// sofrer com fuso horário (new Date("2026-12-07") seria meia-noite UTC).
function formatarDia(dataIso) {
  const [ano, mes, dia] = dataIso.split("-").map(Number);
  const data = new Date(ano, mes - 1, dia);
  const diaMes = `${String(dia).padStart(2, "0")}/${String(mes).padStart(2, "0")}`;
  return `${DIAS_SEMANA[data.getDay()]} ${diaMes}`;
}

// Cada parte fica inteira numa linha (no celular quebra entre as duas,
// nunca no meio de "Entrega segunda 07/12").
function mostrarPrazo(dados) {
  const prazo = document.getElementById("prazo");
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

// Cria os elementos com textContent (nunca innerHTML com dados da API).
function criarCartao(produto) {
  const item = document.createElement("li");
  item.className = "marmita";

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

  const preco = document.createElement("p");
  preco.className = "marmita-preco";
  preco.textContent = formatoReal.format(Number(produto.preco));
  item.appendChild(preco);

  return item;
}

async function carregarCardapio() {
  const mensagem = document.getElementById("mensagem");
  const cardapio = document.getElementById("cardapio");

  try {
    const resposta = await fetch("/marmitas-ativas");
    if (!resposta.ok) {
      throw new Error(`HTTP ${resposta.status}`);
    }
    const dados = await resposta.json();

    mostrarPrazo(dados);

    if (dados.produtos.length === 0) {
      mensagem.textContent = "O cardápio desta semana ainda não foi publicado.";
      return;
    }

    dados.produtos.forEach((produto) => cardapio.appendChild(criarCartao(produto)));
    mensagem.hidden = true;
  } catch (erro) {
    console.error("Erro ao carregar o cardápio:", erro);
    mensagem.textContent = "Não foi possível carregar o cardápio. Tente novamente em instantes.";
    mensagem.classList.add("erro");
  }
}

carregarCardapio();
