function corpo() {
  return {
    personagem: document.getElementById("personagem").value.trim(),
    idade: document.getElementById("idade").value.trim(),
    cenario: document.getElementById("cenario").value.trim(),
    instrucoes: document.getElementById("instrucoes").value.trim(),
    maxSilabas: Number(document.getElementById("maxSilabas").value),
    repeats: 1,
    voz: document.getElementById("voz").value,
    rate: document.getElementById("rate").value.trim(),
    pitch: document.getElementById("pitch").value.trim(),
    privacyStatus: document.getElementById("privacyStatus").value,
    madeForKids: document.getElementById("madeForKids").checked,
    texto: document.getElementById("lote").value,
  };
}

let fila = [];
let escolhido = "";

async function post(url, extra = {}) {
  const resposta = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...corpo(), ...extra }),
  });
  const tipo = resposta.headers.get("content-type") || "";
  if (tipo.includes("application/json")) {
    const dados = await resposta.json();
    if (!resposta.ok) {
      const erro = new Error(dados.msg || "Não deu certo.");
      erro.dados = dados;
      throw erro;
    }
    return dados;
  }
  if (!resposta.ok) throw new Error("Não deu certo.");
  return resposta.blob();
}

function itemAtual() {
  return fila.find((roteiro) => roteiro.id === escolhido) || fila[0];
}

function fraseAtual() {
  return itemAtual()?.lines?.[0]?.text || "Phipo acorda na fazenda.";
}

function cenaAtual() {
  return itemAtual()?.lines?.[0]?.cena || itemAtual()?.lines?.[0]?.pose || "manha";
}

function desenharFila(dados) {
  fila = dados.itens || fila;
  if (!escolhido && fila[0]) escolhido = fila[0].id;
  const resumo = document.getElementById("resumo");
  const caixa = document.getElementById("fila");
  resumo.replaceChildren();
  caixa.replaceChildren();
  if (dados.quantidade !== undefined) {
    const p = document.createElement("p");
    p.textContent = `${dados.quantidade} roteiros salvos na fila.`;
    resumo.appendChild(p);
  }
  for (const grupo of dados.parecidos || []) {
    const bloco = document.createElement("div");
    bloco.className = "grupo";
    const titulo = document.createElement("strong");
    titulo.textContent = `Parecidos em ${grupo.tema}`;
    const nomes = document.createElement("p");
    nomes.textContent = grupo.titulos.join(", ");
    bloco.append(titulo, nomes);
    resumo.appendChild(bloco);
  }
  for (const item of fila) {
    const card = document.createElement("article");
    card.className = "item";
    const topo = document.createElement("header");
    const titulo = document.createElement("h3");
    titulo.textContent = item.titulo;
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.textContent = `${item.tema} · ${item.status}`;
    topo.append(titulo, tag);
    const falas = document.createElement("p");
    if (item.seguir && item.cenas?.length) {
      const ditas = (item.lines || []).filter((linha) => linha.text).length;
      falas.textContent = `${item.duracaoTexto || ""} · ${item.cenas.length} cenas · ${ditas} falas, na ordem escrita. ${item.cenas.map((cena) => cena.titulo).join(" → ")}`;
    } else {
      falas.textContent = (item.lines || []).map((linha) => linha.text).join(" · ");
    }
    const ordens = document.createElement("p");
    ordens.textContent = `Voz: ${item.agentes.voz} Desenho: ${item.agentes.desenho}`;
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = "secundario";
    botao.textContent = item.videoUrl ? "Gerar de novo" : "Gerar este vídeo";
    botao.addEventListener("click", () => gerar(item.id));
    card.append(topo, falas, ordens);
    if (item.videoUrl) {
      const assistir = document.createElement("button");
      assistir.type = "button";
      assistir.className = "secundario";
      assistir.textContent = "Assistir";
      assistir.addEventListener("click", () => mostrarVideo(item));
      card.appendChild(assistir);
    }
    if (item.avisos?.length) {
      const aviso = document.createElement("p");
      aviso.textContent = item.avisos[0];
      card.appendChild(aviso);
    }
    card.appendChild(botao);
    caixa.appendChild(card);
  }
  abrirSalvo(fila);
  atualizarEnvio();
}

function atualizarEnvio() {
  const item = fila.find((roteiro) => roteiro.id === escolhido);
  const botao = document.getElementById("enviar");
  const destino = document.getElementById("link-youtube");
  if (botao.dataset.enviando) return;
  if (item?.youtubeUrl) {
    botao.disabled = true;
    botao.textContent = "Já enviado";
    destino.textContent = "";
    const link = document.createElement("a");
    link.href = item.youtubeUrl;
    link.textContent = item.youtubeUrl;
    link.target = "_blank";
    destino.appendChild(link);
    return;
  }
  botao.disabled = false;
  botao.textContent = "Enviar ao YouTube";
}

document.getElementById("salvar").addEventListener("click", async () => {
  await post("/api/regras");
  document.getElementById("andamento").textContent = "Regras salvas.";
});

document.getElementById("ler").addEventListener("click", async () => {
  const dados = await post("/api/roteiros/ler");
  desenharFila(dados);
});

document.getElementById("ver-desenho").addEventListener("click", async () => {
  const blob = await post("/api/desenho", { text: fraseAtual(), pose: cenaAtual() });
  const quadro = document.getElementById("quadro");
  quadro.src = URL.createObjectURL(blob);
  quadro.hidden = false;
});

document.getElementById("ouvir").addEventListener("click", async () => {
  const atual = corpo();
  const resposta = await fetch("/api/voz", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: fraseAtual(), voz: atual.voz, rate: atual.rate, pitch: atual.pitch }),
  });
  if (!resposta.ok) {
    const dados = await resposta.json();
    throw new Error(dados.msg || "A voz não saiu.");
  }
  const audio = document.getElementById("amostra");
  audio.src = URL.createObjectURL(await resposta.blob());
  audio.hidden = false;
  audio.play();
});

async function acompanhar(url, aplicar, tentativas = 120) {
  for (let i = 0; i < tentativas; i += 1) {
    const dados = await (await fetch(url)).json();
    aplicar(dados);
    if (dados.estado === "pronto" || dados.estado === "ok" || dados.estado === "erro") return dados;
    await new Promise((resolver) => setTimeout(resolver, 1500));
  }
  return null;
}

function mostrarVideo(item) {
  if (!item?.videoUrl) return;
  escolhido = item.id;
  const player = document.getElementById("player");
  player.src = `${item.videoUrl}?v=${item.videoAtualizado || Date.now()}`;
  player.hidden = false;
  document.getElementById("andamento").textContent = `${item.titulo} está salvo neste computador.`;
  atualizarEnvio();
}

function abrirSalvo(itens) {
  const salvos = (itens || []).filter((item) => item.videoUrl);
  if (!salvos.length) return;
  salvos.sort((a, b) => (b.videoAtualizado || 0) - (a.videoAtualizado || 0));
  const player = document.getElementById("player");
  if (player.hidden || !player.getAttribute("src")) mostrarVideo(salvos[0]);
}

async function gerar(roteiroId) {
  escolhido = roteiroId || escolhido;
  const botao = document.getElementById("gerar");
  const andamento = document.getElementById("andamento");
  botao.disabled = true;
  try {
    await post("/api/video", { roteiroId: escolhido });
    await acompanhar("/api/video/status", (dados) => {
      andamento.textContent = dados.msg;
      if (dados.estado === "pronto" && dados.url) {
        const player = document.getElementById("player");
        player.src = `${dados.url}?t=${Date.now()}`;
        player.hidden = false;
      }
    });
    const filaAtual = await (await fetch("/api/roteiros")).json();
    desenharFila(filaAtual);
    const pronto = (filaAtual.itens || []).find((item) => item.id === escolhido && item.videoUrl);
    if (pronto) mostrarVideo(pronto);
  } catch (erro) {
    andamento.textContent = erro.message;
  } finally {
    botao.disabled = false;
  }
}

document.getElementById("gerar").addEventListener("click", () => gerar(""));

async function fazerTudo() {
  const botao = document.getElementById("tudo");
  const andamento = document.getElementById("andamento");
  if (botao.disabled) return;
  botao.disabled = true;
  botao.textContent = "Postando os de hoje...";
  document.getElementById("gerar").disabled = true;
  document.getElementById("enviar").disabled = true;
  try {
    await post("/api/automatico");
    const dados = await acompanhar("/api/automatico/status", (estado) => {
      andamento.textContent = estado.msg;
    }, 20000);
    desenharFila(await (await fetch("/api/roteiros")).json());
    if (!dados) andamento.textContent = "A fila ainda está rodando. Atualize a página para acompanhar.";
  } catch (erro) {
    andamento.textContent = erro.message;
  } finally {
    const estado = await (await fetch("/api/automatico/status")).json();
    const seguindo = estado.estado === "rodando";
    botao.disabled = seguindo;
    botao.textContent = seguindo ? "Postando os de hoje..." : "Postar os de hoje";
    document.getElementById("gerar").disabled = seguindo;
    if (seguindo) document.getElementById("enviar").disabled = true;
    else atualizarEnvio();
  }
}

document.getElementById("tudo").addEventListener("click", () => fazerTudo());

async function retomarAutomatico() {
  const dados = await (await fetch("/api/automatico/status")).json();
  if (dados.estado !== "rodando") return;
  const botao = document.getElementById("tudo");
  botao.disabled = true;
  botao.textContent = "Postando os de hoje...";
  document.getElementById("andamento").textContent = dados.msg;
  await acompanhar("/api/automatico/status", (estado) => {
    document.getElementById("andamento").textContent = estado.msg;
  }, 20000);
  desenharFila(await (await fetch("/api/roteiros")).json());
  botao.disabled = false;
  botao.textContent = "Postar os de hoje";
  document.getElementById("gerar").disabled = false;
  atualizarEnvio();
}

document.getElementById("autorizar").addEventListener("click", async () => {
  const andamento = document.getElementById("andamento");
  await post("/api/youtube/auth");
  await acompanhar("/api/youtube/auth/status", (dados) => {
    andamento.textContent = dados.msg;
  });
  await atualizarCanal();
});

document.getElementById("enviar").addEventListener("click", async () => {
  const botao = document.getElementById("enviar");
  const destino = document.getElementById("link-youtube");
  if (botao.disabled) return;
  botao.disabled = true;
  botao.dataset.enviando = "1";
  botao.textContent = "Enviando...";
  destino.textContent = "Enviando uma vez. Espere o link.";
  try {
    const dados = await post("/api/youtube/enviar", { roteiroId: escolhido });
    delete botao.dataset.enviando;
    const filaAtual = await (await fetch("/api/roteiros")).json();
    desenharFila(filaAtual);
    destino.textContent = "";
    const link = document.createElement("a");
    link.href = dados.url;
    link.textContent = dados.url;
    link.target = "_blank";
    destino.appendChild(link);
    botao.disabled = true;
    botao.textContent = "Já enviado";
    if (dados.msg) document.getElementById("andamento").textContent = dados.msg;
  } catch (erro) {
    delete botao.dataset.enviando;
    botao.disabled = false;
    botao.textContent = "Enviar ao YouTube";
    destino.textContent = erro.message;
  }
});

async function atualizarCanal() {
  const dados = await (await fetch("/api/youtube")).json();
  document.getElementById("canal-status").textContent = dados.msg;
}

atualizarCanal();
fetch("/api/roteiros").then((resposta) => resposta.json()).then(desenharFila);
retomarAutomatico();
