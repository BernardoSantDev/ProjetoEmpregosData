let monitorPesquisa = null;
let pesquisaFoiExecutada = false;

function mostrarStatusPesquisa(estado) {
    const elemento = document.getElementById("statusNovaPesquisa");
    const botao = document.getElementById("iniciarNovaPesquisa");
    const area = document.getElementById("areaNovaPesquisa");
    const fontes = document.getElementById("fontesNovaPesquisa");
    const executando = estado.fase === "executando";

    if (elemento) {
        elemento.dataset.fase = estado.fase || "ocioso";
        elemento.textContent = estado.mensagem || "";
    }

    if (botao) {
        botao.disabled = executando;
        botao.textContent = executando ? "Pesquisando..." : "Pesquisar vagas";
    }

    if (area) area.disabled = executando;
    if (fontes) fontes.disabled = executando;
}

async function consultarPesquisa() {
    try {
        const resposta = await fetch("/api/pesquisa/status", {
            cache: "no-store",
            headers: { Accept: "application/json" }
        });

        if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);

        const estado = await resposta.json();
        mostrarStatusPesquisa(estado);

        if (estado.fase === "executando") {
            pesquisaFoiExecutada = true;
            monitorPesquisa = window.setTimeout(consultarPesquisa, 1500);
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
        mensagem: "Solicitando nova pesquisa..."
    });

    try {
        const resposta = await fetch("/api/pesquisa", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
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
