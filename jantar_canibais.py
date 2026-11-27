import random
import threading
import time


class JantarCanibais:
    def __init__(self, num_canibais=8, capacidade_travessa=4):
        self.num_canibais = num_canibais
        self.capacidade_travessa = capacidade_travessa
        self.porcoes_disponiveis = capacidade_travessa

        self.mutex = threading.Lock()
        self.travessa_vazia = threading.Semaphore(0)
        self.travessa_cheia = threading.Semaphore(0)

    def servir_porcao(self, id_canibal):
        self.mutex.acquire()
        try:
            if self.porcoes_disponiveis == 0:
                print(f"[Canibal {id_canibal:02d}] Travessa vazia! Acordando o cozinheiro...")
                self.travessa_vazia.release()
                self.travessa_cheia.acquire()

            self.porcoes_disponiveis -= 1
            print(
                f"[Canibal {id_canibal:02d}] Serviu-se de 1 porção. "
                f"Restam {self.porcoes_disponiveis}/{self.capacidade_travessa}."
            )
        finally:
            self.mutex.release()

    def rotina_canibal(self, id_canibal):
        while True:
            self.servir_porcao(id_canibal)
            time.sleep(random.uniform(0.8, 2.0))

    def rotina_cozinheiro(self):
        while True:
            self.travessa_vazia.acquire()
            print("[Cozinheiro] Acordou e está preparando novas porções...")
            time.sleep(random.uniform(1.0, 1.8))
            self.porcoes_disponiveis = self.capacidade_travessa
            print(f"[Cozinheiro] Reabasteceu a travessa com {self.capacidade_travessa} porções!")
            self.travessa_cheia.release()

    def iniciar(self):
        t_coz = threading.Thread(
            target=self.rotina_cozinheiro, name="Thread-Cozinheiro", daemon=True
        )
        t_coz.start()

        for i in range(1, self.num_canibais + 1):
            t_can = threading.Thread(
                target=self.rotina_canibal,
                args=(i,),
                name=f"Thread-Canibal-{i}",
                daemon=True,
            )
            t_can.start()

        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\nEncerrando o jantar dos canibais...")


if __name__ == "__main__":
    jantar = JantarCanibais(num_canibais=8, capacidade_travessa=4)
    jantar.iniciar()
