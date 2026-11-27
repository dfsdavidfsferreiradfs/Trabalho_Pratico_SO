import csv
import io
import os
import random
import tempfile
import threading
import time
import unittest
import contextlib

from simulador_escalonamento import (
    Processo,
    FilaAptos,
    carregar_processos_csv,
    clonar_fila,
    threadFCFS,
    threadSJF,
    threadPrioridades,
    gerar_grafico_gantt,
)
from jantar_canibais import JantarCanibais


def calcular_referencia(processos, algoritmo):
    restantes = [
        (idx, p.get_id(), p.get_chegada(), p.get_cpu(), p.get_prioridade())
        for idx, p in enumerate(processos)
    ]
    relogio = 0
    esperas = []
    ordem = []

    while restantes:
        disponiveis = [item for item in restantes if item[2] <= relogio]
        if not disponiveis:
            relogio = min(item[2] for item in restantes)
            disponiveis = [item for item in restantes if item[2] <= relogio]

        if algoritmo == "FCFS":
            escolhido = min(disponiveis, key=lambda x: (x[2], x[0]))
        elif algoritmo == "SJF":
            escolhido = min(disponiveis, key=lambda x: (x[3], x[2], x[0]))
        elif algoritmo == "Prioridades":
            escolhido = min(disponiveis, key=lambda x: (x[4], x[2], x[0]))
        else:
            raise ValueError(algoritmo)

        restantes.remove(escolhido)
        espera = relogio - escolhido[2]
        esperas.append(espera)
        ordem.append(escolhido[1])
        relogio += escolhido[3]

    return sum(esperas) / len(esperas), ordem


class TestSimuladorEscalonamento(unittest.TestCase):

    def executar_todas_threads(self, lista_processos):
        resultados = {}
        lock = threading.Lock()
        t1 = threadFCFS(clonar_fila(lista_processos), resultados, lock)
        t2 = threadSJF(clonar_fila(lista_processos), resultados, lock)
        t3 = threadPrioridades(clonar_fila(lista_processos), resultados, lock)

        with contextlib.redirect_stdout(io.StringIO()):
            t1.start()
            t2.start()
            t3.start()
            t1.join(timeout=5)
            t2.join(timeout=5)
            t3.join(timeout=5)

        self.assertFalse(t1.is_alive())
        self.assertFalse(t2.is_alive())
        self.assertFalse(t3.is_alive())
        return resultados

    def test_01_carga_padrao_csv(self):
        processos = [
            Processo("P1", 0, 10, 3),
            Processo("P2", 1, 3, 1),
            Processo("P3", 2, 5, 4),
            Processo("P4", 4, 2, 2),
            Processo("P5", 6, 6, 5),
            Processo("P6", 8, 4, 1),
        ]
        res = self.executar_todas_threads(processos)

        self.assertAlmostEqual(res["FCFS"]["media"], 11.00, places=2)
        self.assertAlmostEqual(res["SJF"]["media"], 9.83, places=2)
        self.assertAlmostEqual(res["Prioridades"]["media"], 10.33, places=2)

        self.assertEqual([x[0] for x in res["FCFS"]["historico"]], ["P1", "P2", "P3", "P4", "P5", "P6"])
        self.assertEqual([x[0] for x in res["SJF"]["historico"]], ["P1", "P4", "P2", "P6", "P3", "P5"])
        self.assertEqual([x[0] for x in res["Prioridades"]["historico"]], ["P1", "P2", "P6", "P4", "P3", "P5"])

    def test_02_exemplo_classico(self):
        processos = [
            Processo("P1", 0, 24, 2),
            Processo("P2", 0, 3, 1),
            Processo("P3", 0, 3, 3),
        ]
        res = self.executar_todas_threads(processos)
        self.assertAlmostEqual(res["FCFS"]["media"], 17.00, places=2)
        self.assertAlmostEqual(res["SJF"]["media"], 3.00, places=2)
        self.assertAlmostEqual(res["Prioridades"]["media"], 10.00, places=2)

    def test_03_cpu_ociosa(self):
        processos = [
            Processo("P1", 5, 3, 2),
            Processo("P2", 12, 4, 1),
            Processo("P3", 13, 2, 3),
        ]
        res = self.executar_todas_threads(processos)
        for alg in ("FCFS", "SJF", "Prioridades"):
            self.assertAlmostEqual(res[alg]["media"], 1.00, places=2)
            for _, ini, fim, esp in res[alg]["historico"]:
                self.assertGreaterEqual(esp, 0)
                self.assertGreater(fim, ini)

    def test_04_processo_unico(self):
        processos = [Processo("UNICO", 7, 15, 1)]
        res = self.executar_todas_threads(processos)
        for alg in ("FCFS", "SJF", "Prioridades"):
            self.assertEqual(res[alg]["media"], 0.0)

    def test_05_empates_e_csv(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="") as tmp:
            writer = csv.writer(tmp)
            writer.writerow(["identificacao", "chegada", "cpu", "prioridade"])
            writer.writerow(["P_TARDE", 4, 3, 1])
            writer.writerow(["P_CEDO_A", 0, 5, 2])
            writer.writerow(["P_CEDO_B", 0, 5, 2])
            caminho_tmp = tmp.name

        try:
            carregados = carregar_processos_csv(caminho_tmp)
            self.assertEqual(len(carregados), 3)
            res = self.executar_todas_threads(carregados)
            for alg in ("FCFS", "SJF", "Prioridades"):
                media_esp, ordem_esp = calcular_referencia(carregados, alg)
                self.assertAlmostEqual(res[alg]["media"], media_esp, places=5)
                self.assertEqual([x[0] for x in res[alg]["historico"]], ordem_esp)
        finally:
            os.remove(caminho_tmp)

    def test_06_cenarios_aleatorios(self):
        rng = random.Random(42)
        for cenario in range(30):
            qtd = rng.randint(2, 12)
            processos = [
                Processo(
                    f"P{i+1}",
                    rng.randint(0, 20),
                    rng.randint(1, 15),
                    rng.randint(-5, 10),
                )
                for i in range(qtd)
            ]
            res = self.executar_todas_threads(processos)
            for alg in ("FCFS", "SJF", "Prioridades"):
                media_ref, ordem_ref = calcular_referencia(processos, alg)
                self.assertAlmostEqual(
                    res[alg]["media"],
                    media_ref,
                    places=5,
                    msg=f"Divergencia no cenario {cenario} ({alg})",
                )
                self.assertEqual([x[0] for x in res[alg]["historico"]], ordem_ref)

                ultimo_fim = 0
                for (_, ini, fim, esp), (pid_g, ini_g, dur_g, fim_g) in zip(
                    res[alg]["historico"], res[alg]["cronograma"]
                ):
                    self.assertGreaterEqual(ini, ultimo_fim)
                    self.assertGreaterEqual(esp, 0)
                    self.assertEqual(ini, ini_g)
                    self.assertEqual(fim, fim_g)
                    self.assertEqual(dur_g, fim_g - ini_g)
                    ultimo_fim = fim

    def test_07_geracao_grafico_gantt(self):
        resultados_mock = {
            "FCFS": {
                "media": 11.0,
                "cronograma": [("P1", 0, 10, 10), ("P2", 10, 3, 13)],
            },
            "SJF": {
                "media": 9.83,
                "cronograma": [("P1", 0, 10, 10), ("P4", 10, 2, 12)],
            },
            "Prioridades": {
                "media": 10.33,
                "cronograma": [("P1", 0, 10, 10), ("P2", 10, 3, 13)],
            },
        }
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            caminho_png = tmp.name
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                gerar_grafico_gantt(resultados_mock, caminho_png)
            self.assertTrue(os.path.exists(caminho_png))
            self.assertGreater(os.path.getsize(caminho_png), 1000)
        finally:
            if os.path.exists(caminho_png):
                os.remove(caminho_png)


class TestJantarCanibais(unittest.TestCase):

    def executar_simulacao(self, n_canibais, m_porcoes, alvo_refeicoes):
        jantar = JantarCanibais(num_canibais=n_canibais, capacidade_travessa=m_porcoes)
        parar = threading.Event()
        audit_lock = threading.Lock()

        estado = {
            "porcoes_servidas": 0,
            "reabastecimentos": 0,
            "erros": [],
        }

        servir_original = jantar.servir_porcao

        def servir_auditado(id_canibal):
            servir_original(id_canibal)
            with audit_lock:
                atual = jantar.porcoes_disponiveis
                if atual < 0 or atual > m_porcoes:
                    estado["erros"].append(f"Valor invalido na travessa: {atual}")
                estado["porcoes_servidas"] += 1
                if estado["porcoes_servidas"] >= alvo_refeicoes:
                    parar.set()

        def canibal_rapido(id_canibal):
            while not parar.is_set():
                servir_auditado(id_canibal)
                time.sleep(0.001)

        def cozinheiro_auditado():
            while not parar.is_set():
                if not jantar.travessa_vazia.acquire(timeout=0.05):
                    continue
                with audit_lock:
                    if jantar.porcoes_disponiveis != 0:
                        estado["erros"].append(
                            f"Cozinheiro acordado com travessa nao vazia: {jantar.porcoes_disponiveis}"
                        )
                time.sleep(0.002)
                jantar.porcoes_disponiveis = jantar.capacidade_travessa
                with audit_lock:
                    estado["reabastecimentos"] += 1
                jantar.travessa_cheia.release()

        with contextlib.redirect_stdout(io.StringIO()):
            t_coz = threading.Thread(target=cozinheiro_auditado, daemon=True)
            t_coz.start()

            threads_can = [
                threading.Thread(target=canibal_rapido, args=(i,), daemon=True)
                for i in range(1, n_canibais + 1)
            ]
            for t in threads_can:
                t.start()

            concluiu = parar.wait(timeout=8.0)
            time.sleep(0.05)
        self.assertTrue(
            concluiu,
            f"Possivel deadlock ou travamento detectado (N={n_canibais}, M={m_porcoes}).",
        )

        time.sleep(0.05)
        self.assertEqual(estado["erros"], [])

        total_produzido = m_porcoes + estado["reabastecimentos"] * m_porcoes
        total_contabilizado = estado["porcoes_servidas"] + jantar.porcoes_disponiveis
        self.assertEqual(
            total_produzido,
            total_contabilizado,
            "Divergencia entre porcoes produzidas, servidas e restantes!",
        )
        self.assertGreater(estado["reabastecimentos"], 0)

    def test_01_capacidade_minima(self):
        self.executar_simulacao(n_canibais=1, m_porcoes=1, alvo_refeicoes=25)

    def test_02_configuracao_padrao(self):
        self.executar_simulacao(n_canibais=8, m_porcoes=4, alvo_refeicoes=80)

    def test_03_mais_porcoes_que_canibais(self):
        self.executar_simulacao(n_canibais=3, m_porcoes=10, alvo_refeicoes=60)

    def test_04_alta_concorrencia(self):
        self.executar_simulacao(n_canibais=25, m_porcoes=3, alvo_refeicoes=150)


if __name__ == "__main__":
    unittest.main(verbosity=2)
