import math
import threading

from comunicacao import C
from mapa import (
    CRUZAMENTOS,
    DISTANCIA_SEGURA,
    cruzamento_mais_proximo,
    posicao_na_faixa,
)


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

    # mensagens recebidas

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

    # logica da central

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