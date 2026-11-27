import csv
import threading
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


class Processo:
    def __init__(self, pid, chegada, cpu, prioridade):
        self.id = pid
        self.chegada = int(chegada)
        self.cpu = int(cpu)
        self.prioridade = int(prioridade)

    def get_id(self):
        return self.id

    def get_chegada(self):
        return self.chegada

    def get_cpu(self):
        return self.cpu

    def get_prioridade(self):
        return self.prioridade


class FilaAptos:
    def __init__(self):
        self.listaProcessos = []

    def insere_processo(self, processo):
        self.listaProcessos.append(processo)

    def get_proximo_processo(self):
        if self.listaProcessos:
            return self.listaProcessos.pop(0)
        return None

    def remover_processo(self, processo):
        self.listaProcessos.remove(processo)

    def vazia(self):
        return len(self.listaProcessos) == 0

    def tamanho(self):
        return len(self.listaProcessos)

    def __len__(self):
        return len(self.listaProcessos)

    def __iter__(self):
        return iter(self.listaProcessos)

    def obter_disponiveis(self, tempo_relogio):
        return [p for p in self.listaProcessos if p.get_chegada() <= tempo_relogio]

    def proxima_chegada(self):
        return min(p.get_chegada() for p in self.listaProcessos)

    def ordenar_por_chegada(self):
        self.listaProcessos.sort(key=lambda p: p.get_chegada())

    def ordenar_por_cpu(self):
        self.listaProcessos.sort(key=lambda p: (p.get_cpu(), p.get_chegada()))

    def ordenar_por_prioridade(self):
        self.listaProcessos.sort(key=lambda p: (p.get_prioridade(), p.get_chegada()))


def clonar_fila(origem):
    nova_fila = FilaAptos()
    lista = origem.listaProcessos if isinstance(origem, FilaAptos) else origem
    for p in lista:
        nova_fila.insere_processo(
            Processo(p.get_id(), p.get_chegada(), p.get_cpu(), p.get_prioridade())
        )
    return nova_fila


def carregar_processos_csv(caminho_arquivo):
    fila = FilaAptos()
    with open(caminho_arquivo, mode="r", encoding="utf-8-sig") as arquivo:
        leitor = csv.DictReader(arquivo)
        for linha in leitor:
            pid = (linha.get("id") or linha.get("identificacao") or "").strip()
            processo = Processo(
                pid=pid,
                chegada=int(linha["chegada"]),
                cpu=int(linha["cpu"]),
                prioridade=int(linha["prioridade"]),
            )
            fila.insere_processo(processo)
    return fila


class EscalonadorBase(threading.Thread):
    def __init__(self, nome_algoritmo, fila_aptos, resultados, lock_saida):
        super().__init__(name=f"Thread-{nome_algoritmo}")
        self.nome_algoritmo = nome_algoritmo
        self.fila_aptos = fila_aptos
        self.resultados = resultados
        self.lock_saida = lock_saida
        self.tempo_relogio = 0

    def selecionar_proximo(self, disponiveis):
        raise NotImplementedError

    def run(self):
        qtd_processos = self.fila_aptos.tamanho()
        soma_espera = 0
        ordem_execucao = []
        esperas_individuais = []
        cronograma = []
        historico = []

        while not self.fila_aptos.vazia():
            disponiveis = self.fila_aptos.obter_disponiveis(self.tempo_relogio)
            if not disponiveis:
                self.tempo_relogio = self.fila_aptos.proxima_chegada()
                disponiveis = self.fila_aptos.obter_disponiveis(self.tempo_relogio)

            escolhido = self.selecionar_proximo(disponiveis)
            self.fila_aptos.remover_processo(escolhido)

            inicio = self.tempo_relogio
            duracao = escolhido.get_cpu()
            fim = inicio + duracao
            espera = inicio - escolhido.get_chegada()

            soma_espera += espera
            ordem_execucao.append(escolhido.get_id())
            esperas_individuais.append((escolhido.get_id(), espera))
            cronograma.append((escolhido.get_id(), inicio, duracao, fim))
            historico.append((escolhido.get_id(), inicio, fim, espera))

            self.tempo_relogio = fim

        media_espera = soma_espera / qtd_processos if qtd_processos > 0 else 0.0

        with self.lock_saida:
            self.resultados[self.nome_algoritmo] = {
                "ordem": ordem_execucao,
                "esperas": esperas_individuais,
                "media": media_espera,
                "cronograma": cronograma,
                "historico": historico,
            }
            print(f"=== {self.nome_algoritmo} ===")
            print("Ordem de execução:", " -> ".join(ordem_execucao))
            print(
                "Tempos de espera:",
                ", ".join(f"{pid}={esp}" for pid, esp in esperas_individuais),
            )
            print(f"Tempo médio de espera: {media_espera:.2f} u.t.\n")


class threadFCFS(EscalonadorBase):
    def __init__(self, fila_aptos, resultados, lock_saida):
        super().__init__("FCFS", fila_aptos, resultados, lock_saida)

    def selecionar_proximo(self, disponiveis):
        return min(disponiveis, key=lambda p: p.get_chegada())


class threadSJF(EscalonadorBase):
    def __init__(self, fila_aptos, resultados, lock_saida):
        super().__init__("SJF", fila_aptos, resultados, lock_saida)

    def selecionar_proximo(self, disponiveis):
        return min(disponiveis, key=lambda p: (p.get_cpu(), p.get_chegada()))


class threadPrioridades(EscalonadorBase):
    def __init__(self, fila_aptos, resultados, lock_saida):
        super().__init__("Prioridades", fila_aptos, resultados, lock_saida)

    def selecionar_proximo(self, disponiveis):
        return min(disponiveis, key=lambda p: (p.get_prioridade(), p.get_chegada()))


def gerar_grafico_gantt(resultados, nome_arquivo="gantt_escalonamento.png"):
    algoritmos = ["Prioridades", "SJF", "FCFS"]
    algoritmos = [alg for alg in algoritmos if alg in resultados]

    cores_processos = {
        "P1": "#4E79A7",
        "P2": "#F28E2B",
        "P3": "#E15759",
        "P4": "#76B7B2",
        "P5": "#59A14F",
        "P6": "#EDC948",
    }
    paleta_extra = ["#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC"]

    fig, ax = plt.subplots(figsize=(11, 4.8))

    tempo_maximo = 0
    processos_vistos = {}

    for idx_y, alg in enumerate(algoritmos):
        cronograma = resultados[alg]["cronograma"]
        for pid, inicio, duracao, fim in cronograma:
            if pid not in cores_processos:
                cores_processos[pid] = paleta_extra[len(processos_vistos) % len(paleta_extra)]
            cor = cores_processos[pid]
            processos_vistos[pid] = cor

            ax.barh(
                y=idx_y,
                width=duracao,
                left=inicio,
                height=0.52,
                color=cor,
                edgecolor="black",
                linewidth=1.1,
            )

            texto_bloco = f"{pid}\n({inicio}–{fim})" if duracao >= 3 else f"{pid}"
            ax.text(
                inicio + duracao / 2,
                idx_y,
                texto_bloco,
                ha="center",
                va="center",
                color="black",
                fontsize=9,
                fontweight="bold",
            )
            tempo_maximo = max(tempo_maximo, fim)

    labels_y = [
        f"{alg}\n(Média: {resultados[alg]['media']:.2f} u.t.)" for alg in algoritmos
    ]
    ax.set_yticks(range(len(algoritmos)))
    ax.set_yticklabels(labels_y, fontsize=10, fontweight="bold")
    ax.set_xlabel("Tempo de Execução na CPU (u.t.)", fontsize=11, fontweight="bold")
    ax.set_title(
        "Diagrama de Gantt – Escalonamento de Processos (Não Preemptivo)",
        fontsize=12.5,
        fontweight="bold",
        pad=14,
    )
    ax.set_xlim(0, tempo_maximo + 1)
    ax.set_xticks(range(0, tempo_maximo + 1, 2))
    ax.grid(axis="x", linestyle="--", alpha=0.5)
    ax.set_axisbelow(True)

    legendas = [
        mpatches.Patch(facecolor=cores_processos[pid], edgecolor="black", label=pid)
        for pid in sorted(processos_vistos.keys())
    ]
    ax.legend(
        handles=legendas,
        title="Processos",
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
        ncol=len(legendas),
        frameon=True,
    )

    plt.tight_layout()
    plt.savefig(nome_arquivo, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Gráfico de Gantt salvo em: {nome_arquivo}")


def main():
    fila_base = carregar_processos_csv("processos.csv")
    resultados = {}
    lock_saida = threading.Lock()

    t_fcfs = threadFCFS(clonar_fila(fila_base), resultados, lock_saida)
    t_sjf = threadSJF(clonar_fila(fila_base), resultados, lock_saida)
    t_prio = threadPrioridades(clonar_fila(fila_base), resultados, lock_saida)

    t_fcfs.start()
    t_sjf.start()
    t_prio.start()

    t_fcfs.join()
    t_sjf.join()
    t_prio.join()

    gerar_grafico_gantt(resultados, "gantt_escalonamento.png")


if __name__ == "__main__":
    main()
