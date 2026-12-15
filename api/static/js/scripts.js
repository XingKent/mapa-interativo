(() => {
  const svg = document.getElementById("mapa-svg");
  const caixa = document.getElementById("mapa-caixa");
  const paths = [...svg.querySelectorAll("path[data-uf]")];
  const porUf = Object.fromEntries(paths.map((p) => [p.dataset.uf, p]));
  const realceHover = document.getElementById("realce-hover");
  const realceSel = document.getElementById("realce-sel");
  const dica = document.getElementById("dica");
  const painel = document.getElementById("painel");
  const lista = document.getElementById("lista");
  const aviso = document.getElementById("aviso");
  const tituloRanking = document.getElementById("ranking-titulo");

  const PALETA = [
    [0, [246, 239, 196]],
    [0.5, [89, 169, 165]],
    [1, [28, 42, 107]],
  ];

  const INDICADORES = {
    desemprego: {
      nome: "Desemprego",
      casas: 1,
      legenda: (d) => `Taxa de desocupação, ${d.rotulo ? "trimestre " + d.rotulo : "período indisponível"}`,
      nota: (d) => (d.rotulo ? `Trimestre ${d.rotulo}` : ""),
    },
    inflacao: {
      nome: "Inflação",
      casas: 2,
      legenda: (d) => `Variação do IPCA no mês${d.periodo ? ", " + d.periodo : ""}`,
      nota: (d) => (d.periodo ? `Variação em ${d.periodo}` : ""),
    },
  };

  const formatos = {
    1: new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
    2: new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  };

  const estado = { dados: null, indicador: "desemprego", uf: null, hover: null, escala: {} };

  // ---------- utilitários ----------

  const el = (tag, classe, texto) => {
    const n = document.createElement(tag);
    if (classe) n.className = classe;
    if (texto !== undefined) n.textContent = texto;
    return n;
  };

  const num = (ind, v) => formatos[INDICADORES[ind].casas].format(v);
  const pct = (ind, v) => (v == null ? "sem dado" : num(ind, v) + "%");

  const cor = (t) => {
    t = Math.min(1, Math.max(0, t));
    for (let i = 1; i < PALETA.length; i++) {
      const [t1, c1] = PALETA[i];
      const [t0, c0] = PALETA[i - 1];
      if (t <= t1) {
        const k = (t - t0) / (t1 - t0);
        return `rgb(${c0.map((c, j) => Math.round(c + (c1[j] - c) * k)).join(",")})`;
      }
    }
    return "rgb(28,42,107)";
  };

  const posicao = (ind, v) => {
    const { min, max } = estado.escala[ind];
    return max === min ? 0.5 : (v - min) / (max - min);
  };

  const calcularEscalas = () => {
    for (const ind of Object.keys(INDICADORES)) {
      const valores = Object.values(estado.dados[ind].valores).filter((v) => v != null);
      estado.escala[ind] = valores.length
        ? { min: Math.min(...valores), max: Math.max(...valores) }
        : { min: 0, max: 0 };
    }
  };

  const nomeUf = (uf) => estado.dados.estados[uf];

  const comparacao = (ind, v, brasil) => {
    if (v == null || brasil == null) return "";
    const casas = INDICADORES[ind].casas;
    const dif = Math.round((v - brasil) * 10 ** casas) / 10 ** casas;
    if (dif === 0) return "Igual à média do Brasil";
    const abs = Math.abs(dif);
    const unidade = abs <= 1 ? "ponto percentual" : "pontos percentuais";
    return `${num(ind, abs)} ${unidade} ${dif > 0 ? "acima" : "abaixo"} do Brasil`;
  };

  // ---------- mapa ----------

  const pintarMapa = () => {
    const ind = estado.indicador;
    const { valores } = estado.dados[ind];
    svg.classList.remove("sem-dados");
    for (const [uf, path] of Object.entries(porUf)) {
      const v = valores[uf];
      if (v == null) path.style.removeProperty("--cor");
      else path.style.setProperty("--cor", cor(posicao(ind, v)));
      path.setAttribute("aria-label", `${nomeUf(uf)}, ${INDICADORES[ind].nome.toLowerCase()} ${pct(ind, v)}`);
    }
    if (Object.values(valores).every((v) => v == null)) svg.classList.add("sem-dados");
  };

  const mostrarRealce = (realce, uf) => {
    if (!uf) {
      realce.classList.remove("ativo");
      return;
    }
    realce.setAttribute("href", `#uf-${uf}`);
    realce.classList.add("ativo");
  };

  // ---------- legenda ----------

  const pintarLegenda = () => {
    const ind = estado.indicador;
    const d = estado.dados[ind];
    const { min, max } = estado.escala[ind];
    document.getElementById("legenda-titulo").textContent = INDICADORES[ind].legenda(d);
    const temDados = Object.values(d.valores).some((v) => v != null);
    document.getElementById("legenda-min").textContent = temDados ? pct(ind, min) : "";
    document.getElementById("legenda-max").textContent = temDados ? pct(ind, max) : "";

    const marca = document.getElementById("marca-brasil");
    if (temDados && d.brasil != null) {
      marca.hidden = false;
      marca.style.setProperty("--pos", `${Math.min(1, Math.max(0, posicao(ind, d.brasil))) * 100}%`);
      document.getElementById("marca-brasil-texto").textContent = `Brasil ${pct(ind, d.brasil)}`;
    } else {
      marca.hidden = true;
    }
  };

  // ---------- ranking ----------

  const montarRanking = () => {
    const ind = estado.indicador;
    const { valores } = estado.dados[ind];
    tituloRanking.textContent = `Ranking por ${INDICADORES[ind].nome.toLowerCase()}`;

    const ufs = Object.keys(valores).sort((a, b) => {
      const va = valores[a], vb = valores[b];
      if (va == null && vb == null) return nomeUf(a).localeCompare(nomeUf(b), "pt-BR");
      if (va == null) return 1;
      if (vb == null) return -1;
      return vb - va || nomeUf(a).localeCompare(nomeUf(b), "pt-BR");
    });

    const todos = Object.values(valores).filter((v) => v != null);
    lista.replaceChildren(
      ...ufs.map((uf) => {
        const v = valores[uf];
        const li = el("li");
        const b = el("button", "linha");
        b.type = "button";
        b.dataset.uf = uf;
        if (uf === estado.uf) b.classList.add("sel");
        b.setAttribute("aria-pressed", uf === estado.uf ? "true" : "false");

        const pos = el("span", "pos", v == null ? "" : String(1 + todos.filter((x) => x > v).length));
        const nome = el("span", "nome", nomeUf(uf));
        const trilho = el("span", "trilho");
        if (v != null) {
          const barra = el("i");
          barra.style.width = `${Math.max(4, posicao(ind, v) * 100)}%`;
          barra.style.setProperty("--cor", cor(posicao(ind, v)));
          trilho.append(barra);
        }
        const val = el("span", v == null ? "val vazio" : "val", pct(ind, v));
        b.append(pos, nome, trilho, val);
        li.append(b);
        return li;
      })
    );
  };

  const marcarLinhas = () => {
    for (const b of lista.querySelectorAll(".linha")) {
      const uf = b.dataset.uf;
      b.classList.toggle("sel", uf === estado.uf);
      b.classList.toggle("hover", uf === estado.hover && uf !== estado.uf);
      b.setAttribute("aria-pressed", uf === estado.uf ? "true" : "false");
    }
  };

  const rolarListaAte = (uf) => {
    const b = lista.querySelector(`.linha[data-uf="${uf}"]`);
    if (!b) return;
    const rb = b.getBoundingClientRect();
    const rl = lista.getBoundingClientRect();
    if (rb.top < rl.top || rb.bottom > rl.bottom) {
      lista.scrollTop += rb.top - rl.top - (rl.height - rb.height) / 2;
    }
  };

  // ---------- painel ----------

  const bloco = (ind, titulo, valor, brasil, extra) => {
    const d = estado.dados[ind];
    const grupo = el("div", "num" + (ind === estado.indicador ? " ativo" : ""));
    grupo.append(el("dt", "", titulo));
    const dd = el("dd", valor == null ? "valor vazio" : "valor");
    if (valor == null) {
      dd.textContent = "Sem dado";
    } else {
      dd.append(num(ind, valor));
      dd.append(el("small", "", "%"));
    }
    grupo.append(dd);
    const cmp = estado.uf ? comparacao(ind, valor, brasil) : "";
    if (cmp) grupo.append(el("dd", "cmp", cmp));
    const nota = [extra, INDICADORES[ind].nota(d)].filter(Boolean).join(". ");
    if (nota) grupo.append(el("dd", "nota", nota));
    return grupo;
  };

  const montarPainel = () => {
    const { desemprego, inflacao } = estado.dados;
    const uf = estado.uf;
    painel.replaceChildren();

    const titulo = el("h2", "painel-nome", uf ? nomeUf(uf) : "Brasil");
    if (uf) titulo.append(el("span", "painel-sigla", uf));

    const dl = el("dl", "numeros");
    const vD = uf ? desemprego.valores[uf] : desemprego.brasil;
    const vI = uf ? inflacao.valores[uf] : inflacao.brasil;

    let notaInflacao = "";
    if (uf && inflacao.referencias[uf]) notaInflacao = `Medida em ${inflacao.referencias[uf]}, a área do IBGE mais próxima`;
    if (uf && inflacao.amostra.includes(uf)) {
      notaInflacao = [notaInflacao, `Valor de amostra de ${inflacao.periodo_amostra}`].filter(Boolean).join(". ");
    }

    dl.append(
      bloco("desemprego", "Desemprego", vD, desemprego.brasil, ""),
      bloco("inflacao", "Inflação no mês", vI, inflacao.brasil, notaInflacao)
    );
    painel.append(titulo, dl);

    if (uf) {
      const voltar = el("button", "painel-voltar", "Ver o Brasil");
      voltar.type = "button";
      voltar.addEventListener("click", () => selecionar(null));
      painel.append(voltar);
    } else {
      painel.append(el("p", "painel-ajuda", "Clique em um estado no mapa ou na lista para ver como ele se compara com o país."));
    }
  };

  // ---------- avisos ----------

  const montarAviso = (erro) => {
    aviso.replaceChildren();
    const partes = [];
    if (erro) {
      partes.push("Não foi possível carregar os dados. Confira se o servidor está no ar.");
    } else {
      const { desemprego, inflacao } = estado.dados;
      if (!desemprego.disponivel) partes.push("O IBGE não respondeu e o desemprego está indisponível.");
      if (inflacao.amostra.length) {
        const todos = inflacao.amostra.length === Object.keys(estado.dados.estados).length;
        partes.push(
          todos
            ? `A inflação mostra uma amostra de ${inflacao.periodo_amostra}, porque o IBGE não respondeu.`
            : `A inflação de ${inflacao.amostra.length} estados vem de uma amostra de ${inflacao.periodo_amostra}.`
        );
      }
    }
    if (!partes.length) {
      aviso.hidden = true;
      return;
    }
    aviso.append(partes.join(" "));
    const b = el("button", "", "Tentar de novo");
    b.type = "button";
    b.addEventListener("click", carregar);
    aviso.append(b);
    aviso.hidden = false;
  };

  // ---------- seleção ----------

  const selecionar = (uf) => {
    estado.uf = uf && uf === estado.uf ? null : uf;
    if (!estado.dados) return;
    mostrarRealce(realceSel, estado.uf);
    montarPainel();
    marcarLinhas();
    if (estado.uf) rolarListaAte(estado.uf);
    try {
      history.replaceState(null, "", estado.uf ? `#${estado.uf}` : location.pathname + location.search);
    } catch (_) { /* endereço não editável: ignora */ }
  };

  const passarMouse = (uf) => {
    estado.hover = uf;
    mostrarRealce(realceHover, uf);
    marcarLinhas();
  };

  const mostrarDica = (uf, evento) => {
    if (!estado.dados || evento.pointerType === "touch") return;
    const ind = estado.indicador;
    dica.replaceChildren(el("strong", "", nomeUf(uf)), document.createTextNode(`  ${pct(ind, estado.dados[ind].valores[uf])}`));
    dica.hidden = false;
    const caixaRect = caixa.getBoundingClientRect();
    let x = evento.clientX - caixaRect.left + 14;
    const y = evento.clientY - caixaRect.top + 14;
    if (x + dica.offsetWidth > caixaRect.width) x = evento.clientX - caixaRect.left - dica.offsetWidth - 14;
    dica.style.left = `${Math.max(0, x)}px`;
    dica.style.top = `${y}px`;
  };

  // ---------- eventos ----------

  paths.forEach((path) => {
    const uf = path.dataset.uf;
    path.addEventListener("click", () => estado.dados && selecionar(uf));
    path.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        if (estado.dados) selecionar(uf);
      }
    });
    path.addEventListener("pointerenter", (e) => { passarMouse(uf); mostrarDica(uf, e); });
    path.addEventListener("pointermove", (e) => mostrarDica(uf, e));
    path.addEventListener("pointerleave", () => { passarMouse(null); dica.hidden = true; });
    path.addEventListener("focus", () => passarMouse(uf));
    path.addEventListener("blur", () => passarMouse(null));
  });

  svg.addEventListener("click", (e) => {
    if (!e.target.closest("path[data-uf]") && estado.uf) selecionar(null);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && estado.uf) selecionar(null);
  });

  lista.addEventListener("click", (e) => {
    const b = e.target.closest(".linha");
    if (b) selecionar(b.dataset.uf);
  });
  lista.addEventListener("pointerover", (e) => {
    const b = e.target.closest(".linha");
    if (b && b.dataset.uf !== estado.hover) passarMouse(b.dataset.uf);
  });
  lista.addEventListener("pointerleave", () => passarMouse(null));

  document.querySelectorAll('input[name="indicador"]').forEach((r) =>
    r.addEventListener("change", () => {
      estado.indicador = r.value;
      if (!estado.dados) return;
      pintarMapa();
      pintarLegenda();
      montarRanking();
      montarPainel();
      marcarLinhas();
    })
  );

  // ---------- carga ----------

  async function carregar() {
    aviso.hidden = true;
    try {
      const resposta = await fetch("/api/indicadores/");
      if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
      estado.dados = await resposta.json();
    } catch (erro) {
      console.error(erro);
      painel.replaceChildren(el("p", "carregando", "Os dados não chegaram."));
      montarAviso(true);
      return;
    }
    calcularEscalas();
    pintarMapa();
    pintarLegenda();
    montarRanking();
    montarAviso(false);

    const daUrl = location.hash.slice(1).toUpperCase();
    estado.uf = estado.dados.estados[daUrl] ? daUrl : null;
    mostrarRealce(realceSel, estado.uf);
    montarPainel();
    marcarLinhas();
    if (estado.uf) rolarListaAte(estado.uf);
  }

  carregar();
})();
