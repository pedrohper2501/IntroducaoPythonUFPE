import csv
import itertools
import random

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation

from carro import Carro
from central import Central
from comunicacao import C, criar_comunicacao
from mapa import (
    CIDADE_X_MAX,
    CIDADE_X_MIN,
    CIDADE_Y_MAX,
    CIDADE_Y_MIN,
    CRUZAMENTOS,
    LARGURA_RUA,
    cruzamento,
    posicao_na_faixa,
)
from pessoa import Pessoa


class Simulacao:

    def __init__(self):
        self.com = criar_comunicacao()
        self.central = Central(self.com)
        self.carros = [Carro(self.com, cruzamento(i, j)) for i, j in C.CARROS]
        self.pessoas = []
        self.contador_pessoas = itertools.count(1)

        for origem, destino in C.PESSOAS:
            self.nova_pessoa(cruzamento(*origem), cruzamento(*destino))

    def nova_pessoa(self, origem=None, destino=None):
        if origem is None:
            origem = random.choice(CRUZAMENTOS)
        if destino is None:
            destino = random.choice([c for c in CRUZAMENTOS if c != origem])
        id_pessoa = f"p{next(self.contador_pessoas)}"
        self.pessoas.append(Pessoa(self.com, id_pessoa, origem, destino))

    def novo_carro(self):
        self.carros.append(Carro(self.com, random.choice(CRUZAMENTOS)))

    def remover_carro_livre(self):
        for carro in self.carros:
            dados = self.central.carros.get(carro.id)
            if dados and dados["estado"] == "livre":
                carro.sair()
                self.carros.remove(carro)
                return

    def passo(self):
            with self.central.lock:
                carros_central = {
                    id_c: list(dados["pos"])
                    for id_c, dados in self.central.carros.items()
                }
    
            # Se nenhum carro local esta aguardando ID, adota carros criados via MQTTX
            if all(c.id is not None for c in self.carros):
                ids_locais = {c.id for c in self.carros}
                for id_c, pos in carros_central.items():
                    if id_c not in ids_locais:
                        self.carros.append(Carro(self.com, pos, id_existente=id_c))
    
            # Remove da simulacao carros que foram descadastrados via MQTTX
            for carro in [c for c in self.carros if c.id is not None and c.id not in carros_central]:
                self.carros.remove(carro)
                self.com.descadastrar_endereco(f"carro/{carro.id}")
    
            for carro in self.carros:
                carro.passo()
            self.central.passo()
    
            if random.random() < C.PROB_NOVA_PESSOA:
                self.nova_pessoa()
    
            # quem ja chegou sai da simulacao
            for pessoa in [p for p in self.pessoas if p.estado == "chegou"]:
                self.pessoas.remove(pessoa)
                self.com.descadastrar_endereco(f"pessoa/{pessoa.id}")

    def salvar_historico(self, arquivo="historico.csv"):
        with open(arquivo, "w", newline="") as f:
            escritor = csv.writer(f)
            escritor.writerow(["tempo", "carro", "x", "y", "velocidade"])
            escritor.writerows(self.central.historico)
        print("historico salvo em", arquivo)

    def limpar_historico(self, arquivo="historico.csv"):
        with open(arquivo, "w", newline="") as f:
            escritor = csv.writer(f)
            escritor.writerow(["tempo", "carro", "x", "y", "velocidade"])
        self.central.historico.clear()
        print("histórico limpo, pronto para novo registro")


# Interface (matplotlib)
CORES = {"livre": "tab:blue", "buscando": "tab:orange", "levando": "tab:red"}


def lista_de_pontos(pontos):
    """Converte para o formato que o scatter aceita, mesmo se a lista for vazia."""
    return np.array(pontos, dtype=float).reshape(-1, 2)


class Interface:

    def __init__(self, sim):
        self.sim = sim
        self.fig, self.ax = plt.subplots(figsize=(7, 7))
        self.desenhar_cidade()

        self.desenho_carros = self.ax.scatter([], [], s=50, zorder=3)
        self.desenho_pessoas = self.ax.scatter([], [], marker="^", c="green", s=60, zorder=4)
        self.desenho_destinos = self.ax.scatter([], [], marker="x", c="red", zorder=4)

        self.fig.canvas.mpl_connect("key_press_event", self.tecla)

    def desenhar_cidade(self):
        largura = CIDADE_X_MAX - CIDADE_X_MIN
        altura = CIDADE_Y_MAX - CIDADE_Y_MIN

        for y in C.RUAS_H:
            self.ax.add_patch(plt.Rectangle((CIDADE_X_MIN, y), largura, LARGURA_RUA, color="0.75"))
        for x in C.RUAS_V:
            self.ax.add_patch(plt.Rectangle((x, CIDADE_Y_MIN), LARGURA_RUA, altura, color="0.75"))

        margem = 3
        self.ax.set_xlim(CIDADE_X_MIN - margem, CIDADE_X_MAX + margem)
        self.ax.set_ylim(CIDADE_Y_MIN - margem, CIDADE_Y_MAX + margem)
        self.ax.set_aspect("equal")
        self.ax.set_xlabel("1 = novo carro | 2 = nova pessoa | 3 = remove carro livre")

        # legenda
        for estado, cor in CORES.items():
            self.ax.scatter([], [], c=cor, label=f"carro {estado}")
        self.ax.scatter([], [], marker="^", c="green", label="pessoa esperando")
        self.ax.scatter([], [], marker="x", c="red", label="destino")
        self.ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, fontsize=8)
        self.fig.subplots_adjust(bottom=0.2)

    def atualizar(self, _quadro):
        self.sim.passo()

        with self.sim.central.lock:
            carros = list(self.sim.central.carros.values())
            fila = list(self.sim.central.fila)

        self.desenho_carros.set_offsets(
            lista_de_pontos([posicao_na_faixa(c["pos"], c["dir"]) for c in carros])
        )
        self.desenho_carros.set_color([CORES[c["estado"]] for c in carros])

        esperando = [p["pos"] for p in fila] + [
            c["pessoa"]["pos"]
            for c in carros
            if c["estado"] == "buscando" and c["pessoa"] is not None
        ]

        destinos = [p["destino"] for p in fila] + [
            c["pessoa"]["destino"]
            for c in carros
            if c["pessoa"] is not None
        ]

        self.desenho_pessoas.set_offsets(lista_de_pontos(esperando))
        self.desenho_destinos.set_offsets(lista_de_pontos(destinos))

        total_pessoas = len(esperando) + sum(
            1 for c in carros if c["estado"] == "levando"
        )
        self.ax.set_title(
            f"t={self.sim.central.tempo:.1f}s   carros={len(carros)}   "
            f"pessoas={total_pessoas}   fila={len(fila)}"
        )

    def tecla(self, evento):
        if evento.key == "1":
            self.sim.novo_carro()
        elif evento.key == "2":
            self.sim.nova_pessoa()
        elif evento.key == "3":
            self.sim.remover_carro_livre()

    def rodar(self):
        self.animacao = FuncAnimation(
            self.fig,
            self.atualizar,
            interval=int(C.DT * 1000),
            cache_frame_data=False,
        )
        plt.show()


if __name__ == "__main__":
    simulacao = Simulacao()
    simulacao.limpar_historico()
    Interface(simulacao).rodar()
    simulacao.salvar_historico()