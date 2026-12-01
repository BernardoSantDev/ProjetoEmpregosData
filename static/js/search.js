let tokenPesquisaPublica = null;
let monitorPesquisa = null;
let pesquisaFoiExecutada = false;

function mostrarStatusPesquisa(estado) {
    const executando = estado.fase === "executando";
    const status = document.getElementById("statusNovaPesquisa");
    const botao = document.getElementById("iniciarNovaPesquisa");
    const campoArea = document.getElementById("areaNovaPesquisa");
    const campoFontes = document.getElementById("fontesNovaPesquisa");
    const carregamento = document.getElementById("loadingNovaPesquisa");
    const etapa = document.getElementById("etapaNovaPesquisa");
    const detalhes = document.getElementById("detalhesNovaPesquisa");
    const barra = document.getElementById("barraNovaPesquisa");
    const preenchimento = document.getElementById("preenchimentoNovaPesquisa");

    if (status) {
        status.dataset.fase = estado.fase || "ocioso";
        status.textContent = estado.mensagem || "";
    }

    if (botao) {
        botao.disabled = executando;
        botao.dataset.loading = String(executando);
        botao.textContent = executando ? "Pesquisando..." : "Pesquisar vagas";
    }

    if (campoArea) campoArea.disabled = executando;
    if (campoFontes) campoFontes.disabled = executando;
    if (carregamento) carregamento.hidden = !executando;
    if (!executando) return;

    if (etapa) {
        etapa.textContent = estado.etapa || "Preparando pesquisa...";
    }

    const atual = Number(estado.progresso_atual) || 0;
    const total = Number(estado.progresso_total) || 0;
    const salvas = Number(estado.vagas_salvas) || 0;

    if (barra && preenchimento) {
        const determinado = total > 0;
        barra.classList.toggle("indeterminado", !determinado);

        if (determinado) {
            const porcentagem = Math.min(100, Math.round(atual / total * 100));
            preenchimento.style.width = `${porcentagem}%`;
            barra.setAttribute("aria-valuenow", String(atual));
            barra.setAttribute("aria-valuemin", "0");
            barra.setAttribute("aria-valuemax", String(total));
        } else {
            preenchimento.style.width = "35%";
            barra.removeAttribute("aria-valuenow");
            barra.removeAttribute("aria-valuemax");
        }
    }

    if (detalhes) {
        if (total > 0) {
            const porcentagem = Math.min(100, Math.round(atual / total * 100));
            detalhes.textContent = `${atual}/${total} anúncios verificados (${porcentagem}%) · ${salvas} vagas salvas`;
        } else if (estado.fonte && salvas > 0) {
            detalhes.textContent = `${salvas} vagas encontradas até agora`;
        } else {
            detalhes.textContent = "Coletando dados. O progresso aparece conforme a plataforma responde.";
        }
    }
}

async function consultarPesquisa() {
    try {
        const resposta = await fetch("/api/pesquisa/status", {
            cache: "no-store",
            headers: { Accept: "application/json" }
        });

        if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);

        const estado = await resposta.json();
        tokenPesquisaPublica = estado.csrf_token || tokenPesquisaPublica;
        mostrarStatusPesquisa(estado);

        if (estado.fase === "executando") {
            pesquisaFoiExecutada = true;
            monitorPesquisa = window.setTimeout(consultarPesquisa, 1200);
        } else if (estado.fase === "concluido" && pesquisaFoiExecutada) {
            window.location.reload();
        }
    } catch (erro) {
        mostrarStatusPesquisa({
            fase: "erro",
            mensagem: "Não foi possível consultar o andamento da coleta."
        });
        console.error("Erro ao acompanhar pesquisa:", erro);
        monitorPesquisa = window.setTimeout(consultarPesquisa, 4000);
    }
}

async function iniciarPesquisaPeloNavegador(evento) {
    evento.preventDefault();

    const area = document.getElementById("areaNovaPesquisa").value.trim();
    const opcao = document.getElementById("fontesNovaPesquisa").value;

    if (area.length < 2 || area.length > 80) {
        mostrarStatusPesquisa({
            fase: "erro",
            mensagem: "Digite uma área com 2 a 80 caracteres."
        });
        return;
    }

    mostrarStatusPesquisa({
        fase: "executando",
        etapa: "Iniciando pesquisa",
        mensagem: "Solicitando nova pesquisa..."
    });

    try {
        if (!tokenPesquisaPublica) {
            const statusInicial = await fetch("/api/pesquisa/status", { cache: "no-store" });
            if (statusInicial.ok) {
                const dados = await statusInicial.json();
                tokenPesquisaPublica = dados.csrf_token || null;
            }
        }
        const resposta = await fetch("/api/pesquisa", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": tokenPesquisaPublica || "",
                Accept: "application/json"
            },
            body: JSON.stringify({ area, opcao })
        });

        const resultado = await resposta.json();

        if (!resposta.ok) {
            throw new Error(resultado.erro || `HTTP ${resposta.status}`);
        }

        pesquisaFoiExecutada = true;
        window.clearTimeout(monitorPesquisa);
        consultarPesquisa();
    } catch (erro) {
        mostrarStatusPesquisa({
            fase: "erro",
            mensagem: erro.message || "Não foi possível iniciar a pesquisa."
        });
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("formNovaPesquisa")
        ?.addEventListener("submit", iniciarPesquisaPeloNavegador);
    consultarPesquisa();
});
