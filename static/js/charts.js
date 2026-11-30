
const CORES_GRAFICOS = [
    "#46c7b7",
    "#529adb",
    "#e4b96a",
    "#7bc9e1",
    "#80b895",
    "#d38e9d",
    "#8c9bcc",
    "#c8a3da"
];

const COR_TEXTO = "#99abc0";
const COR_GRADE = "rgba(153, 171, 192, 0.12)";

function formatarNumero(valor) {
    return Number(valor || 0).toLocaleString("pt-BR");
}

function encurtar(texto, limite = 24) {
    const valor = String(texto || "Não informado");
    return valor.length > limite
        ? `${valor.slice(0, limite - 1)}…`
        : valor;
}

function adicionarCartao(secao, titulo, descricao, id) {
    const elemento = document.querySelector(secao);

    if (!elemento) {
        return null;
    }

    const cartao = document.createElement("article");
    cartao.className = "panel chart-card";

    const cabecalho = document.createElement("div");
    cabecalho.className = "chart-card-header";

    const tituloElemento = document.createElement("h3");
    tituloElemento.textContent = titulo;

    const descricaoElemento = document.createElement("p");
    descricaoElemento.textContent = descricao;

    const areaGrafico = document.createElement("div");
    areaGrafico.className = "chart-canvas-wrap";

    const canvas = document.createElement("canvas");
    canvas.id = id;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", titulo);

    cabecalho.append(tituloElemento, descricaoElemento);
    areaGrafico.append(canvas);
    cartao.append(cabecalho, areaGrafico);

    if (secao === "#visao-geral") {
        const indicadores = elemento.querySelector(".metrics-grid");
        indicadores?.insertAdjacentElement("afterend", cartao);

        if (!indicadores) {
            elemento.append(cartao);
        }
    } else if (secao === "#distribuicao") {
        let grade = elemento.querySelector(".charts-grid");

        if (!grade) {
            grade = document.createElement("div");
            grade.className = "charts-grid";
            elemento.append(grade);
        }

        grade.append(cartao);
    } else {
        elemento.append(cartao);
    }

    return canvas;
}

function opcoesComuns() {
    return {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 550 },
        plugins: {
            legend: {
                labels: {
                    color: COR_TEXTO,
                    boxWidth: 12,
                    boxHeight: 12,
                    padding: 16,
                    font: {
                        family: "Inter, sans-serif",
                        size: 11
                    }
                }
            },
            tooltip: {
                backgroundColor: "#18283b",
                titleColor: "#edf3fa",
                bodyColor: "#edf3fa",
                padding: 12,
                borderWidth: 1,
                borderColor: "#354c65",
                callbacks: {
                    label(contexto) {
                        const valor =
                            contexto.parsed?.y ??
                            contexto.parsed?.x ??
                            contexto.parsed;

                        return ` ${contexto.dataset.label || "Vagas"}: ${formatarNumero(valor)}`;
                    }
                }
            }
        }
    };
}

function opcoesRosca() {
    const opcoes = opcoesComuns();

    opcoes.cutout = "67%";
    opcoes.plugins.legend.position = "bottom";

    opcoes.plugins.tooltip.callbacks.label = function (contexto) {
        const total = contexto.dataset.data.reduce(
            (soma, valor) => soma + valor, 0
        );

        const percentual = total
            ? (contexto.parsed / total * 100).toFixed(1)
            : "0,0";

        return ` ${contexto.label}: ${formatarNumero(contexto.parsed)} (${percentual.replace(".", ",")}%)`;
    };

    return opcoes;
}

function opcoesBarras(horizontal = false) {
    const opcoes = opcoesComuns();

    opcoes.indexAxis = horizontal ? "y" : "x";
    opcoes.plugins.legend.display = false;

    opcoes.scales = {
        x: {
            beginAtZero: true,
            grid: {
                color: horizontal ? COR_GRADE : "transparent"
            },
            border: { display: false },
            ticks: {
                color: COR_TEXTO,
                precision: 0,
                font: { size: 11 },
                ...(horizontal
                    ? {}
                    : { maxRotation: 35, minRotation: 0 })
            }
        },
        y: {
            beginAtZero: !horizontal,
            grid: {
                color: horizontal ? "transparent" : COR_GRADE
            },
            border: { display: false },
            ticks: {
                color: COR_TEXTO,
                precision: horizontal ? undefined : 0,
                font: { size: 11 },
                callback: horizontal
                    ? function (valor) {
                        return encurtar(
                            this.getLabelForValue(valor), 29
                        );
                    }
                    : undefined
            }
        }
    };

    opcoes.plugins.tooltip.callbacks.title = function (itens) {
        return itens.length ? itens[0].label : "";
    };

    return opcoes;
}

function criarRosca(
    secao, titulo, descricao,
    id, labels, quantidades
) {
    const canvas = adicionarCartao(
        secao, titulo, descricao, id
    );

    if (!canvas) {
        return;
    }

    if (
        !labels.length ||
        quantidades.every(quantidade => quantidade === 0)
    ) {
        canvas.closest(".chart-card").remove();
        return;
    }

    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels,
            datasets: [{
                label: "Oportunidades",
                data: quantidades,
                backgroundColor: labels.map(
                    (_, i) => CORES_GRAFICOS[
                        i % CORES_GRAFICOS.length
                    ]
                ),
                borderColor: "#121f31",
                borderWidth: 3,
                hoverOffset: 8
            }]
        },
        options: opcoesRosca()
    });
}

function criarBarras(
    secao, titulo, descricao,
    id, labels, quantidades,
    horizontal = false
) {
    const canvas = adicionarCartao(
        secao, titulo, descricao, id
    );

    if (!canvas) {
        return;
    }

    if (!labels.length) {
        canvas.closest(".chart-card").remove();
        return;
    }

    new Chart(canvas, {
        type: "bar",
        data: {
            labels,
            datasets: [{
                label: "Oportunidades",
                data: quantidades,
                backgroundColor: labels.map(
                    (_, i) => CORES_GRAFICOS[
                        i % CORES_GRAFICOS.length
                    ]
                ),
                borderRadius: 7,
                borderSkipped: false,
                maxBarThickness: 35
            }]
        },
        options: opcoesBarras(horizontal)
    });
}

async function inicializarGraficos() {
    if (typeof Chart === "undefined") {
        console.error("Chart.js não foi carregado.");
        return;
    }

    try {
        const resposta = await fetch("/api/indicadores", {
            headers: {
                Accept: "application/json"
            },
            cache: "no-store"
        });

        if (!resposta.ok) {
            throw new Error(
                `Falha na API: ${resposta.status}`
            );
        }

        const dados = await resposta.json();

        const porFonte = Object.entries(
            dados.resumo?.por_fonte || {}
        );

        criarRosca(
            "#visao-geral",
            "Participação das plataformas",
            "Uma oportunidade pode aparecer em mais de uma plataforma.",
            "grafico-plataformas",
            porFonte.map(([fonte]) => fonte),
            porFonte.map(
                ([, quantidade]) => Number(quantidade) || 0
            )
        );

        const estados = (
            dados.localidades?.estados || []
        ).slice(0, 8);

        criarBarras(
            "#distribuicao",
            "Estados com mais oportunidades",
            "Oito estados com mais registros na pesquisa.",
            "grafico-estados",
            estados.map(item => item.estado),
            estados.map(
                item => Number(item.quantidade) || 0
            ),
            true
        );

        const modalidades = dados.modalidades || [];

        criarRosca(
            "#distribuicao",
            "Distribuição por modalidade",
            "Registros sem modalidade continuam classificados como não informados.",
            "grafico-modalidades",
            modalidades.map(item => item.modalidade),
            modalidades.map(
                item => Number(item.quantidade) || 0
            )
        );

        const empresas = (
            dados.empresas?.ranking || []
        ).slice(0, 8);

        criarBarras(
            "#empresas",
            "Principais empresas anunciantes",
            "Empresas com nome identificado na coleta.",
            "grafico-empresas",
            empresas.map(item => item.empresa),
            empresas.map(
                item => Number(item.quantidade) || 0
            ),
            true
        );

        const bolsas = (
            dados.bolsas?.distribuicao || []
        );

        criarBarras(
            "#bolsas",
            "Distribuição das bolsas por faixa",
            "Faixas calculadas apenas para vagas com valores numéricos; intervalos usam o ponto médio.",
            "grafico-bolsas",
            bolsas.map(item => item.faixa),
            bolsas.map(
                item => Number(item.quantidade) || 0
            )
        );

    } catch (erro) {
        console.error(
            "Erro ao carregar os gráficos:", erro
        );
    }
}

document.addEventListener(
    "DOMContentLoaded",
    inicializarGraficos
);
