import threading
import uuid

from comunicacao import C


class Carro:

    def __init__(self, com, posicao, id_existente=None):
        self.com = com
        self.lock = threading.RLock()

        self.nome = uuid.uuid4().hex[:6]
        self.id = id_existente
        self.pos = list(posicao)
        self.vel = 0
        self.dir = [0, 0]
        self.rota = []
        self.andando = False
        self.contador = 0

        if id_existente is None:
            com.cadastrar("carro/" + self.nome, self)
            com.registrar(self.nome, self.pos)
        else:
            com.cadastrar(f"carro/{self.id}", self)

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