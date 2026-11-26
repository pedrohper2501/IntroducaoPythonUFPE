"""
main.py - Simulador de trafego com carros autonomos

Contem:
  - funcoes de geometria da cidade
  - Central  : controla os carros, atende pedidos e evita colisoes
  - Carro    : anda pela rota recebida e informa sua posicao
  - Pessoa   : pede carro e recebe avisos
  - Simulacao: junta tudo e avanca o tempo em passos discretos
  - Interface: desenha a cidade com matplotlib

Rodar:  python main.py
"""

import csv
import itertools
import math
import random
import threading
import uuid

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation

from comunicacao import C, criar_comunicacao


#  Geometria da cidade

FAIXA = C.FAIXA
LARGURA_RUA = 2 * FAIXA                  # duas maos, uma faixa cada

# A cidade comeca na primeira rua e termina na ultima (grade fechada).
CIDADE_X_MIN = C.RUAS_V[0]
CIDADE_X_MAX = C.RUAS_V[-1] + LARGURA_RUA
CIDADE_Y_MIN = C.RUAS_H[0]
CIDADE_Y_MAX = C.RUAS_H[-1] + LARGURA_RUA

# distancia entre os centros de dois carros abaixo da qual a central freia
DISTANCIA_SEGURA = 2.5 * FAIXA


def cruzamento(i, j):
    """Centro do cruzamento entre a rua horizontal i e a rua vertical j."""
    x = C.RUAS_V[j] + FAIXA
    y = C.RUAS_H[i] + FAIXA
    return [x, y]


CRUZAMENTOS = [cruzamento(i, j)
               for i in range(len(C.RUAS_H))
               for j in range(len(C.RUAS_V))]


def cruzamento_mais_proximo(ponto):
    return min(CRUZAMENTOS, key=lambda c: math.dist(c, ponto))


def posicao_na_faixa(posicao, direcao):
    """
    O carro anda pelo meio da rua. Para desenhar e checar colisao,
    deslocamos meia faixa para a mao correta (mao direita):
      indo para leste  -> faixa de baixo
      indo para oeste  -> faixa de cima
      indo para norte  -> faixa da direita
      indo para sul    -> faixa da esquerda
    """
    dx, dy = direcao
    return (posicao[0] + dy * FAIXA / 2,
            posicao[1] - dx * FAIXA / 2)

#  Central de controle

class Central:

    def __init__(self, com):
        self.com = com
        self.lock = threading.RLock()

        self.carros = {}        # id -> dados do carro (posicao, estado, ...)
        self.fila = []          # pedidos esperando um carro livre
        self.historico = []     # (tempo, id, x, y, velocidade)
        self.proximo_id = 1
        self.tempo = 0.0

        com.cadastrar("central", self)

    #mensagens recebidas

    def receber(self, tipo, dados):
        with self.lock:
            if tipo == "registrar":
                self.registrar_carro(dados)
            elif tipo == "descadastrar":
                self.descadastrar_carro(dados)
            elif tipo == "pedido":
                self.receber_pedido(dados)
            elif tipo == "status":
                self.receber_status(dados)
            elif tipo == "chegou":
                self.carro_chegou(dados)

    def registrar_carro(self, dados):
        id_carro = self.proximo_id
        self.proximo_id += 1

        self.carros[id_carro] = {
            "pos": cruzamento_mais_proximo(dados.get("pos", CRUZAMENTOS[0])),
            "vel": 0,
            "dir": [0, 0],
            "estado": "livre",        # livre / buscando / levando
            "pessoa": None,           # pedido que o carro esta atendendo
            "vel_comandada": None,    # ultima velocidade enviada ao carro
        }
        self.com.enviar_id(dados["nome"], id_carro)
        print(f"[central] carro {id_carro} registrado")

    def descadastrar_carro(self, dados):
        carro = self.carros.pop(dados.get("id"), None)
        if carro is None:
            return
        print(f"[central] carro {dados['id']} descadastrado")
        # se ia buscar alguem, o pedido volta para o inicio da fila
        if carro["estado"] == "buscando":
            self.fila.insert(0, carro["pessoa"])

    def receber_pedido(self, dados):
        dados["pos"] = cruzamento_mais_proximo(dados["pos"])
        dados["destino"] = cruzamento_mais_proximo(dados["destino"])
        self.fila.append(dados)

    def receber_status(self, dados):
        carro = self.carros.get(dados.get("id"))
        if carro is None:
            return
        carro["pos"] = dados["pos"]
        carro["vel"] = dados["vel"]
        carro["dir"] = dados["dir"]
        x, y = dados["pos"]
        self.historico.append((round(self.tempo, 1), dados["id"], x, y, dados["vel"]))

    def carro_chegou(self, dados):
        id_carro = dados.get("id")
        carro = self.carros.get(id_carro)
        if carro is None or carro["pessoa"] is None:
            return
        pedido = carro["pessoa"]

        if carro["estado"] == "buscando":
            # chegou onde a pessoa esta: agora leva ate o destino
            carro["estado"] = "levando"
            rota = self.calcular_rota(pedido["pos"], pedido["destino"])
            self.com.enviar_rota(id_carro, rota)
            self.com.avisar_pessoa(pedido["pessoa"], "carro chegou", id_carro)

        elif carro["estado"] == "levando":
            # chegou ao destino: carro fica estacionado e livre
            carro["estado"] = "livre"
            carro["pessoa"] = None
            carro["vel_comandada"] = None
            self.com.avisar_pessoa(pedido["pessoa"], "chegou ao destino", id_carro)

    #  logica da central 

    def calcular_rota(self, origem, destino):
        """Rota em L: primeiro anda na rua horizontal, depois na vertical."""
        canto = [destino[0], origem[1]]
        return [canto, list(destino)]

    def despachar_carros(self):
        """Para cada pedido na fila, manda o carro livre mais proximo."""
        livres = [i for i, c in self.carros.items() if c["estado"] == "livre"]

        while self.fila and livres:
            pedido = self.fila.pop(0)
            id_carro = min(livres, key=lambda i: math.dist(self.carros[i]["pos"], pedido["pos"]))
            livres.remove(id_carro)

            carro = self.carros[id_carro]
            carro["estado"] = "buscando"
            carro["pessoa"] = pedido

            self.com.enviar_rota(id_carro, self.calcular_rota(carro["pos"], pedido["pos"]))
            self.com.avisar_pessoa(pedido["pessoa"], "carro a caminho", id_carro)

    def carro_bloqueado(self, id_carro):
        """True se existe outro carro perto demais na frente deste."""
        carro = self.carros[id_carro]
        dir_a = carro["dir"]
        pos_a = posicao_na_faixa(carro["pos"], dir_a)

        for id_outro, outro in self.carros.items():
            if id_outro == id_carro or outro["estado"] == "livre":
                continue    # carro estacionado nao atrapalha

            dir_b = outro["dir"]
            pos_b = posicao_na_faixa(outro["pos"], dir_b)
            vx, vy = pos_b[0] - pos_a[0], pos_b[1] - pos_a[1]   # vetor de A ate B

            longe = math.hypot(vx, vy) > DISTANCIA_SEGURA
            b_esta_na_frente = vx * dir_a[0] + vy * dir_a[1] > 0
            contramao = dir_b == [-dir_a[0], -dir_a[1]]

            if longe or not b_esta_na_frente or contramao:
                continue

            # cruzamento: os dois se veem na frente -> o de menor id passa
            a_esta_na_frente_de_b = -(vx * dir_b[0] + vy * dir_b[1]) > 0
            if dir_b != dir_a and a_esta_na_frente_de_b and id_carro < id_outro:
                continue

            return True
        return False

    def controlar_velocidades(self):
        """Para quem esta bloqueado, segue quem esta livre."""
        for id_carro, carro in self.carros.items():
            if carro["estado"] == "livre":
                continue
            nova_vel = 0 if self.carro_bloqueado(id_carro) else C.VEL_MAX
            if nova_vel != carro["vel_comandada"]:      # so manda se mudou
                carro["vel_comandada"] = nova_vel
                self.com.mudar_velocidade(id_carro, nova_vel)

    def passo(self):
        with self.lock:
            self.tempo += C.DT
            self.despachar_carros()
            self.controlar_velocidades()


#  Carro

class Carro:

    def __init__(self, com, posicao):
        self.com = com
        self.lock = threading.RLock()

        self.nome = uuid.uuid4().hex[:6]    # nome temporario ate receber o id
        self.id = None
        self.pos = list(posicao)
        self.vel = 0
        self.dir = [0, 0]
        self.rota = []                      # lista de pontos a percorrer
        self.andando = False
        self.contador = 0

        com.cadastrar("carro/" + self.nome, self)
        com.registrar(self.nome, self.pos)

    def receber(self, tipo, dados):
        with self.lock:
            if tipo == "id":
                self.id = dados["id"]
                self.com.cadastrar(f"carro/{self.id}", self)
            elif tipo == "rota":
                self.rota = dados["rota"]
                self.andando = True
            elif tipo == "vel":
                self.vel = min(dados["vel"], C.VEL_MAX)   # muda na hora

    def andar(self):
        """Anda em direcao ao proximo ponto da rota. Retorna True se trocou de rua."""
        if not self.andando or not self.rota:
            return False

        alvo = self.rota[0]
        dx = alvo[0] - self.pos[0]
        dy = alvo[1] - self.pos[1]
        distancia = abs(dx) + abs(dy)
        deslocamento = self.vel * C.DT

        if distancia > 0:
            self.dir = [(dx > 0) - (dx < 0), (dy > 0) - (dy < 0)]   # -1, 0 ou 1

        if distancia <= deslocamento:
            self.pos = list(alvo)       # chegou no ponto (cruzamento)
            self.rota.pop(0)
            return True

        self.pos[0] += self.dir[0] * deslocamento
        self.pos[1] += self.dir[1] * deslocamento
        return False

    def enviar_status(self):
        posicao = [round(self.pos[0], 2), round(self.pos[1], 2)]
        velocidade = self.vel if self.andando else 0
        self.com.status(self.id, posicao, velocidade, self.dir)

    def passo(self):
        with self.lock:
            if self.id is None:         # ainda nao foi registrado
                return
            self.contador += 1

            trocou_de_rua = self.andar()
            if trocou_de_rua or self.contador % C.PERIODO_STATUS == 0:
                self.enviar_status()

            if self.andando and not self.rota:
                self.andando = False
                self.com.chegou(self.id)

    def sair(self):
        self.com.descadastrar(self.id)
        self.com.descadastrar_endereco(f"carro/{self.id}")


#  Pessoa
class Pessoa:

    def __init__(self, com, id_pessoa, posicao, destino):
        self.id = id_pessoa
        self.pos = posicao
        self.destino = destino
        self.estado = "esperando"       # esperando / no carro / chegou

        com.cadastrar(f"pessoa/{id_pessoa}", self)
        com.pedir_carro(id_pessoa, posicao, destino)

    def receber(self, tipo, dados):
        print(f"[pessoa {self.id}] {dados['msg']} (carro {dados['carro']})")
        if dados["msg"] == "carro chegou":
            self.estado = "no carro"
        elif dados["msg"] == "chegou ao destino":
            self.estado = "chegou"


#  Simulacao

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


#  Interface (matplotlib)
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

        self.desenho_carros.set_offsets(
            lista_de_pontos([posicao_na_faixa(c["pos"], c["dir"]) for c in carros]))
        self.desenho_carros.set_color([CORES[c["estado"]] for c in carros])

        pessoas = self.sim.pessoas
        self.desenho_pessoas.set_offsets(
            lista_de_pontos([p.pos for p in pessoas if p.estado == "esperando"]))
        self.desenho_destinos.set_offsets(lista_de_pontos([p.destino for p in pessoas]))

        self.ax.set_title(f"t={self.sim.central.tempo:.1f}s   carros={len(carros)}   "
                          f"pessoas={len(pessoas)}   fila={len(self.sim.central.fila)}")

    def tecla(self, evento):
        if evento.key == "1":
            self.sim.novo_carro()
        elif evento.key == "2":
            self.sim.nova_pessoa()
        elif evento.key == "3":
            self.sim.remover_carro_livre()

    def rodar(self):
        self.animacao = FuncAnimation(self.fig, self.atualizar,
                                      interval=int(C.DT * 1000), cache_frame_data=False)
        plt.show()


#  Programa principal
if __name__ == "__main__":
    simulacao = Simulacao()
    simulacao.limpar_historico
    Interface(simulacao).rodar()
    simulacao.salvar_historico()
