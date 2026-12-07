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
