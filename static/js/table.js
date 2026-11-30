const estadoTabela = {
    pagina: 1,
    porPagina: 10,
    ordenarPor: "titulo",
    ordem: "asc",
    q: "",
    estado: "",
    cidade: "",
    modalidade: "",
    fonte: ""
};

let opcoesFiltros = { estados: [], cidades: [], modalidades: [], fontes: [] };
let requisicaoTabela = null;
let temporizadorBusca = null;

function escaparHTML(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function urlSegura(valor) {
    try {
        const url = new URL(String(valor));
        return ["http:", "https:"].includes(url.protocol) ? url.href : null;
    } catch {
        return null;
    }
}

function formatarBolsa(vaga) {
    if (vaga.salario_texto && String(vaga.salario_texto).trim()) {
        return escaparHTML(vaga.salario_texto);
    }

    if (vaga.bolsa_valor !== null && vaga.bolsa_valor !== undefined && vaga.bolsa_valor !== "") {
        const valor = Number(vaga.bolsa_valor);
        if (Number.isFinite(valor)) {
            return valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
        }
    }

    return "Não informado";
}

function montarURLTabela() {
    const parametros = new URLSearchParams({
        pagina: String(estadoTabela.pagina),
        por_pagina: String(estadoTabela.porPagina),
        ordenar_por: estadoTabela.ordenarPor,
        ordem: estadoTabela.ordem
    });

    for (const campo of ["q", "estado", "cidade", "modalidade", "fonte"]) {
        if (estadoTabela[campo]) {
            parametros.set(campo, estadoTabela[campo]);
        }
    }

    return `/api/vagas?${parametros.toString()}`;
}

function atualizarIndicadorOrdenacao() {
    document.querySelectorAll(".sort-button").forEach(botao => {
        const ativo = botao.dataset.sort === estadoTabela.ordenarPor;
        botao.classList.toggle("active", ativo);
        botao.classList.toggle("desc", ativo && estadoTabela.ordem === "desc");
    });
}

function renderizarTabela(vagas) {
    const tbody = document.getElementById("tabelaOportunidadesBody");
    if (!tbody) return;

    if (!Array.isArray(vagas) || vagas.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="table-empty">Nenhuma oportunidade encontrada para os filtros selecionados.</td></tr>';
        return;
    }

    tbody.innerHTML = vagas.map(vaga => {
        const urls = Array.isArray(vaga.urls_origem) && vaga.urls_origem.length
            ? vaga.urls_origem : [vaga.url];
        const links = [...new Set(urls.map(urlSegura).filter(Boolean))];
        const acesso = links.length
            ? links.map((url, i) => `<a href="${escaparHTML(url)}" target="_blank" rel="noopener noreferrer">${links.length > 1 ? `Link ${i + 1}` : "Ver vaga"}</a>`).join(" ")
            : "<span>Sem link</span>";

        return `<tr>
            <td>${escaparHTML(vaga.titulo || "Título não informado")}</td>
            <td>${escaparHTML(vaga.empresa || "Não informada")}</td>
            <td>${escaparHTML(vaga.cidade || "Não informada")}/${escaparHTML(vaga.estado || "—")}</td>
            <td>${escaparHTML(vaga.modalidade || "Não informada")}</td>
            <td>${escaparHTML((vaga.fontes_origem || []).join(", ") || vaga.fonte || "Não informada")}</td>
            <td>${formatarBolsa(vaga)}</td>
            <td class="table-links">${acesso}</td>
        </tr>`;
    }).join("");
}

function renderizarResumo(dados) {
    const resumo = document.getElementById("resumoTabela");
    const contador = document.getElementById("contadorOportunidades");
    const total = Number(dados.total) || 0;
    const pagina = Number(dados.pagina) || 1;
    const porPagina = Number(dados.por_pagina) || estadoTabela.porPagina;
    const inicio = total ? (pagina - 1) * porPagina + 1 : 0;
    const fim = total ? inicio + dados.vagas.length - 1 : 0;

    if (resumo) resumo.textContent = `Mostrando ${inicio}–${fim} de ${total} oportunidades`;
    if (contador) contador.textContent = `${total} resultados na tabela`;
}

function criarBotaoPagina(texto, pagina, desabilitado = false, ativo = false) {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = `page-button${ativo ? " active" : ""}`;
    botao.textContent = texto;
    botao.disabled = desabilitado;
    if (ativo) botao.setAttribute("aria-current", "page");
    botao.addEventListener("click", () => {
        if (!desabilitado && pagina !== estadoTabela.pagina) {
            estadoTabela.pagina = pagina;
            carregarTabela();
        }
    });
    return botao;
}

function renderizarPaginacao(totalPaginas, paginaAtual) {
    const paginacao = document.getElementById("paginacaoTabela");
    if (!paginacao) return;
    paginacao.replaceChildren();
    paginacao.append(criarBotaoPagina("Anterior", paginaAtual - 1, paginaAtual <= 1));
    const inicio = Math.max(1, Math.min(paginaAtual - 2, totalPaginas - 4));
    const fim = Math.min(totalPaginas, inicio + 4);
    for (let pagina = inicio; pagina <= fim; pagina++) {
        paginacao.append(criarBotaoPagina(String(pagina), pagina, false, pagina === paginaAtual));
    }
    paginacao.append(criarBotaoPagina("Próxima", paginaAtual + 1, paginaAtual >= totalPaginas));
}

async function carregarTabela() {
    if (requisicaoTabela) requisicaoTabela.abort();
    requisicaoTabela = new AbortController();
    const sinal = requisicaoTabela.signal;
    const tbody = document.getElementById("tabelaOportunidadesBody");
    if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="table-empty">Carregando oportunidades...</td></tr>';

    try {
        const resposta = await fetch(montarURLTabela(), {
            headers: { Accept: "application/json" },
            cache: "no-store",
            signal: sinal
        });
        if (!resposta.ok) throw new Error(`Erro ${resposta.status}`);
        const dados = await resposta.json();
        if (sinal.aborted) return;
        estadoTabela.pagina = Number(dados.pagina) || 1;
        renderizarTabela(dados.vagas || []);
        renderizarResumo(dados);
        renderizarPaginacao(Number(dados.total_paginas) || 1, estadoTabela.pagina);
        atualizarIndicadorOrdenacao();
    } catch (erro) {
        if (erro.name === "AbortError") return;
        if (tbody) tbody.innerHTML = '<tr><td colspan="7" class="table-empty">Não foi possível carregar as oportunidades.</td></tr>';
        const resumo = document.getElementById("resumoTabela");
        if (resumo) resumo.textContent = "Erro ao carregar oportunidades";
        console.error("Erro ao carregar tabela:", erro);
    }
}

function preencherSelect(id, valores, textoPadrao, selecionado = "") {
    const seletor = document.getElementById(id);
    if (!seletor) return;
    seletor.replaceChildren(new Option(textoPadrao, ""));
    for (const valor of valores) seletor.add(new Option(valor, valor));
    seletor.value = selecionado;
}

function atualizarCidades() {
    const seletor = document.getElementById("filtroCidade");
    if (!seletor) return;
    seletor.replaceChildren(new Option("Todas as cidades", ""));
    const estado = estadoTabela.estado;
    const cidades = opcoesFiltros.cidades.filter(item => !estado || item.estado === estado);
    for (const item of cidades) {
        const rotulo = estado ? item.cidade : `${item.cidade} / ${item.estado}`;
        const opcao = new Option(rotulo, item.cidade);
        opcao.dataset.estado = item.estado;
        seletor.add(opcao);
    }
    seletor.value = estadoTabela.cidade;
    if (seletor.value !== estadoTabela.cidade) {
        estadoTabela.cidade = "";
        seletor.value = "";
    }
}

async function carregarOpcoesFiltros() {
    try {
        const resposta = await fetch("/api/filtros", { cache: "no-store" });
        if (!resposta.ok) throw new Error(`Erro ${resposta.status}`);
        opcoesFiltros = await resposta.json();
        preencherSelect("filtroEstado", opcoesFiltros.estados, "Todos os estados", estadoTabela.estado);
        preencherSelect("filtroModalidade", opcoesFiltros.modalidades, "Todas as modalidades", estadoTabela.modalidade);
        preencherSelect("filtroFonte", opcoesFiltros.fontes, "Todas as plataformas", estadoTabela.fonte);
        atualizarCidades();
    } catch (erro) {
        console.error("Erro ao carregar opções de filtros:", erro);
    }
}

function filtrosAlterados() {
    estadoTabela.pagina = 1;
    carregarTabela();
}

function configurarFiltros() {
    document.getElementById("filtroBusca")?.addEventListener("input", evento => {
        clearTimeout(temporizadorBusca);
        temporizadorBusca = setTimeout(() => {
            estadoTabela.q = evento.target.value.trim();
            filtrosAlterados();
        }, 300);
    });

    document.getElementById("filtroEstado")?.addEventListener("change", evento => {
        estadoTabela.estado = evento.target.value;
        estadoTabela.cidade = "";
        atualizarCidades();
        filtrosAlterados();
    });

    document.getElementById("filtroCidade")?.addEventListener("change", evento => {
        estadoTabela.cidade = evento.target.value;
        const opcao = evento.target.selectedOptions[0];
        if (estadoTabela.cidade && !estadoTabela.estado && opcao?.dataset.estado) {
            estadoTabela.estado = opcao.dataset.estado;
            document.getElementById("filtroEstado").value = estadoTabela.estado;
            atualizarCidades();
        }
        filtrosAlterados();
    });

    for (const [id, campo] of [["filtroModalidade", "modalidade"], ["filtroFonte", "fonte"]]) {
        document.getElementById(id)?.addEventListener("change", evento => {
            estadoTabela[campo] = evento.target.value;
            filtrosAlterados();
        });
    }

    document.getElementById("limparFiltros")?.addEventListener("click", () => {
        clearTimeout(temporizadorBusca);
        for (const campo of ["q", "estado", "cidade", "modalidade", "fonte"]) estadoTabela[campo] = "";
        for (const id of ["filtroBusca", "filtroEstado", "filtroCidade", "filtroModalidade", "filtroFonte"]) {
            const elemento = document.getElementById(id);
            if (elemento) elemento.value = "";
        }
        atualizarCidades();
        filtrosAlterados();
    });
}

function configurarOrdenacao() {
    const ordenarPor = document.getElementById("ordenarPor");
    const ordemTabela = document.getElementById("ordemTabela");
    const porPaginaTabela = document.getElementById("porPaginaTabela");

    ordenarPor?.addEventListener("change", evento => {
        estadoTabela.ordenarPor = evento.target.value;
        filtrosAlterados();
    });
    ordemTabela?.addEventListener("change", evento => {
        estadoTabela.ordem = evento.target.value;
        filtrosAlterados();
    });
    porPaginaTabela?.addEventListener("change", evento => {
        estadoTabela.porPagina = Number(evento.target.value) || 10;
        filtrosAlterados();
    });

    document.querySelectorAll(".sort-button").forEach(botao => {
        botao.addEventListener("click", () => {
            const campo = botao.dataset.sort;
            if (!campo) return;
            estadoTabela.ordem = campo === estadoTabela.ordenarPor && estadoTabela.ordem === "asc" ? "desc" : "asc";
            estadoTabela.ordenarPor = campo;
            if (ordenarPor) ordenarPor.value = campo;
            if (ordemTabela) ordemTabela.value = estadoTabela.ordem;
            filtrosAlterados();
        });
    });
}

document.addEventListener("DOMContentLoaded", () => {
    configurarFiltros();
    configurarOrdenacao();
    carregarOpcoesFiltros();
    carregarTabela();
});
