const estadoTabela = {
    pagina: 1,
    porPagina: 10,
    ordenarPor: "titulo",
    ordem: "asc"
};

function escaparHTML(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function formatarBolsa(vaga) {
    if (vaga.salario_texto && String(vaga.salario_texto).trim()) {
        return escaparHTML(vaga.salario_texto);
    }

    if (vaga.bolsa_valor !== null && vaga.bolsa_valor !== undefined && vaga.bolsa_valor !== "") {
        const valor = Number(vaga.bolsa_valor);

        if (!Number.isNaN(valor)) {
            return valor.toLocaleString("pt-BR", {
                style: "currency",
                currency: "BRL"
            });
        }
    }

    return "Não informado";
}

function montarURLTabela() {
    const params = new URLSearchParams({
        pagina: String(estadoTabela.pagina),
        por_pagina: String(estadoTabela.porPagina),
        ordenar_por: estadoTabela.ordenarPor,
        ordem: estadoTabela.ordem
    });

    return `/api/vagas?${params.toString()}`;
}

function atualizarIndicadorOrdenacao() {
    document.querySelectorAll(".sort-button").forEach((botao) => {
        const campo = botao.dataset.sort;
        botao.classList.remove("active", "desc");

        if (campo === estadoTabela.ordenarPor) {
            botao.classList.add("active");

            if (estadoTabela.ordem === "desc") {
                botao.classList.add("desc");
            }
        }
    });
}

function renderizarTabela(vagas) {
    const tbody = document.getElementById("tabelaOportunidadesBody");

    if (!tbody) {
        return;
    }

    if (!Array.isArray(vagas) || vagas.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="table-empty">Nenhuma oportunidade encontrada.</td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = vagas.map((vaga) => {
        const titulo = vaga.titulo || "Título não informado";
        const empresa = vaga.empresa || "Não informada";
        const cidade = vaga.cidade || "Não informada";
        const estado = vaga.estado || "—";
        const modalidade = vaga.modalidade || "Não informada";
        const fonte = vaga.fonte || "Não informada";
        const bolsa = formatarBolsa(vaga);

        let acesso = "<span>Sem link</span>";

        if (vaga.url && (String(vaga.url).startsWith("http://") || String(vaga.url).startsWith("https://"))) {
            acesso = `
                <a href="${escaparHTML(vaga.url)}" target="_blank" rel="noopener noreferrer">
                    Ver vaga
                </a>
            `;
        }

        return `
            <tr>
                <td>${escaparHTML(titulo)}</td>
                <td>${escaparHTML(empresa)}</td>
                <td>${escaparHTML(cidade)}/${escaparHTML(estado)}</td>
                <td>${escaparHTML(modalidade)}</td>
                <td>${escaparHTML(fonte)}</td>
                <td>${bolsa}</td>
                <td>${acesso}</td>
            </tr>
        `;
    }).join("");
}

function renderizarResumo(total, pagina, porPagina, quantidadeAtual) {
    const resumo = document.getElementById("resumoTabela");
    const contador = document.getElementById("contadorOportunidades");

    const inicio = total === 0 ? 0 : ((pagina - 1) * porPagina) + 1;
    const fim = total === 0 ? 0 : inicio + quantidadeAtual - 1;

    if (resumo) {
        resumo.textContent = `Mostrando ${inicio}-${fim} de ${total} oportunidades`;
    }

    if (contador) {
        contador.textContent = `${total} registros`;
    }
}

function criarBotaoPagina(texto, pagina, desabilitado = false, ativo = false) {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = "page-button";

    if (ativo) {
        botao.classList.add("active");
    }

    botao.textContent = texto;
    botao.disabled = desabilitado;

    botao.addEventListener("click", () => {
        if (pagina === estadoTabela.pagina || desabilitado) {
            return;
        }

        estadoTabela.pagina = pagina;
        carregarTabela();
    });

    return botao;
}

function renderizarPaginacao(totalPaginas, paginaAtual) {
    const paginacao = document.getElementById("paginacaoTabela");

    if (!paginacao) {
        return;
    }

    paginacao.innerHTML = "";

    const anterior = criarBotaoPagina("Anterior", paginaAtual - 1, paginaAtual <= 1);
    paginacao.appendChild(anterior);

    let inicio = Math.max(1, paginaAtual - 2);
    let fim = Math.min(totalPaginas, paginaAtual + 2);

    if (paginaAtual <= 3) {
        fim = Math.min(totalPaginas, 5);
    }

    if (paginaAtual >= totalPaginas - 2) {
        inicio = Math.max(1, totalPaginas - 4);
    }

    for (let pagina = inicio; pagina <= fim; pagina += 1) {
        paginacao.appendChild(
            criarBotaoPagina(String(pagina), pagina, false, pagina === paginaAtual)
        );
    }

    const proximo = criarBotaoPagina("Próxima", paginaAtual + 1, paginaAtual >= totalPaginas);
    paginacao.appendChild(proximo);
}

async function carregarTabela() {
    const tbody = document.getElementById("tabelaOportunidadesBody");

    if (tbody) {
        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="table-empty">Carregando oportunidades...</td>
            </tr>
        `;
    }

    try {
        const resposta = await fetch(montarURLTabela(), {
            headers: { Accept: "application/json" },
            cache: "no-store"
        });

        if (!resposta.ok) {
            throw new Error(`Erro ${resposta.status}`);
        }

        const dados = await resposta.json();

        renderizarTabela(dados.vagas || []);
        renderizarResumo(
            Number(dados.total) || 0,
            Number(dados.pagina) || 1,
            Number(dados.por_pagina) || estadoTabela.porPagina,
            Array.isArray(dados.vagas) ? dados.vagas.length : 0
        );
        renderizarPaginacao(
            Number(dados.total_paginas) || 1,
            Number(dados.pagina) || 1
        );
        atualizarIndicadorOrdenacao();
    } catch (erro) {
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="table-empty">Não foi possível carregar a tabela.</td>
                </tr>
            `;
        }

        const resumo = document.getElementById("resumoTabela");

        if (resumo) {
            resumo.textContent = "Erro ao carregar oportunidades";
        }

        console.error("Erro ao carregar tabela:", erro);
    }
}

function configurarControlesTabela() {
    const ordenarPor = document.getElementById("ordenarPor");
    const ordemTabela = document.getElementById("ordemTabela");
    const porPaginaTabela = document.getElementById("porPaginaTabela");

    if (ordenarPor) {
        ordenarPor.value = estadoTabela.ordenarPor;
        ordenarPor.addEventListener("change", (evento) => {
            estadoTabela.ordenarPor = evento.target.value;
            estadoTabela.pagina = 1;
            carregarTabela();
        });
    }

    if (ordemTabela) {
        ordemTabela.value = estadoTabela.ordem;
        ordemTabela.addEventListener("change", (evento) => {
            estadoTabela.ordem = evento.target.value;
            estadoTabela.pagina = 1;
            carregarTabela();
        });
    }

    if (porPaginaTabela) {
        porPaginaTabela.value = String(estadoTabela.porPagina);
        porPaginaTabela.addEventListener("change", (evento) => {
            estadoTabela.porPagina = Number(evento.target.value) || 10;
            estadoTabela.pagina = 1;
            carregarTabela();
        });
    }

    document.querySelectorAll(".sort-button").forEach((botao) => {
        botao.addEventListener("click", () => {
            const campo = botao.dataset.sort;

            if (!campo) {
                return;
            }

            if (estadoTabela.ordenarPor === campo) {
                estadoTabela.ordem = estadoTabela.ordem === "asc" ? "desc" : "asc";
            } else {
                estadoTabela.ordenarPor = campo;
                estadoTabela.ordem = "asc";
            }

            if (ordemTabela) {
                ordemTabela.value = estadoTabela.ordem;
            }

            if (ordenarPor) {
                ordenarPor.value = estadoTabela.ordenarPor;
            }

            estadoTabela.pagina = 1;
            carregarTabela();
        });
    });
}

document.addEventListener("DOMContentLoaded", () => {
    configurarControlesTabela();
    carregarTabela();
});