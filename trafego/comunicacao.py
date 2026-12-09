"""
comunicacao.py

Este arquivo faz duas coisas:
  1. Le o config.ini e guarda os valores na classe C (ex: C.VEL_MAX).
  2. Define a classe de comunicacao usada por central, carros e pessoas.

Toda mensagem tem um ENDERECO de destino:
  "central"         -> a central de controle
  "carro/<id>"      -> um carro ja registrado
  "carro/<nome>"    -> um carro que ainda esta se registrando
  "pessoa/<id>"     -> uma pessoa

Existem duas implementacoes:
  ComunicacaoFuncao -> chama direto o metodo receber() do destino
  ComunicacaoMQTT   -> publica no topico "trafego/<endereco>" de um broker
"""

import configparser
import json
import os

#  Leitura do config.ini
class C:
    """Guarda as configuracoes. Cada chave do .ini vira um atributo em maiusculo."""
    pass


def ler_config(nome_arquivo="config.ini"):
    pasta = os.path.dirname(os.path.abspath(__file__))
    ini = configparser.ConfigParser(inline_comment_prefixes=(";",))
    ini.read(os.path.join(pasta, nome_arquivo), encoding="utf-8")

    for secao in ini.sections():
        for chave, valor in ini[secao].items():
            try:
                valor = json.loads(valor)   # converte numeros e listas
            except ValueError:
                pass                        # o que nao e numero/lista fica como texto
            setattr(C, chave.upper(), valor)


ler_config()


#  Classe base de comunicacao
class Comunicacao:

    def __init__(self):
        # endereco -> objeto que recebe as mensagens daquele endereco
        self.objetos = {}

    def cadastrar(self, endereco, objeto):
        """Central, carros e pessoas se cadastram aqui para receber mensagens."""
        self.objetos[endereco] = objeto

    def descadastrar_endereco(self, endereco):
        self.objetos.pop(endereco, None)

    def enviar(self, endereco, tipo, dados):
        """Cada classe filha implementa o envio do seu jeito."""
        raise NotImplementedError

    # mensagens enviadas PARA A CENTRAL
    def registrar(self, nome, posicao):
        """Carro pede para ser registrado. A resposta (id) vai para carro/<nome>."""
        self.enviar("central", "registrar", {"nome": nome, "pos": posicao})

    def descadastrar(self, id_carro):
        self.enviar("central", "descadastrar", {"id": id_carro})

    def pedir_carro(self, id_pessoa, posicao, destino):
        self.enviar("central", "pedido", {"pessoa": id_pessoa, "pos": posicao, "destino": destino})

    def chegou(self, id_carro):
        """Carro avisa que chegou ao fim da rota (na pessoa ou no destino)."""
        self.enviar("central", "chegou", {"id": id_carro})

    def status(self, id_carro, posicao, velocidade, direcao):
        dados = {"id": id_carro, "pos": posicao, "vel": velocidade, "dir": direcao}
        self.enviar("central", "status", dados)

    # mensagens enviadas PARA OS CARROS
    def enviar_id(self, nome_carro, id_carro):
        self.enviar("carro/" + nome_carro, "id", {"id": id_carro})

    def enviar_rota(self, id_carro, rota):
        self.enviar(f"carro/{id_carro}", "rota", {"rota": rota})

    def mudar_velocidade(self, id_carro, velocidade):
        self.enviar(f"carro/{id_carro}", "vel", {"vel": velocidade})

    # mensagens enviadas PARA AS PESSOAS

    def avisar_pessoa(self, id_pessoa, mensagem, id_carro):
        self.enviar(f"pessoa/{id_pessoa}", "aviso", {"msg": mensagem, "carro": id_carro})

#  Comunicacao por chamada de funcao
class ComunicacaoFuncao(Comunicacao):

    def enviar(self, endereco, tipo, dados):
        destino = self.objetos.get(endereco)
        if destino is not None:
            destino.receber(tipo, dados)

#  Comunicacao por MQTT
class ComunicacaoMQTT(Comunicacao):

    PREFIXO = "trafego/"

    def __init__(self, broker, porta):
        super().__init__()
        import threading
        import paho.mqtt.client as mqtt

        self._conectado = threading.Event()

        try:
            self.cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)   # paho-mqtt 2.x
        except AttributeError:
            self.cliente = mqtt.Client()                                   # paho-mqtt 1.x

        self.cliente.on_connect = self.ao_conectar
        self.cliente.on_message = self.ao_receber
        self.cliente.connect(broker, porta)
        self.cliente.loop_start()   # roda numa thread separada

        if not self._conectado.wait(timeout=5.0):
            raise ConnectionError(f"Nao foi possivel conectar ao broker MQTT em {broker}:{porta}")

    def ao_conectar(self, cliente, userdata, flags, reason_code, properties=None):
        print(f"[MQTT] Conectado ao broker (codigo={reason_code})")
        for endereco in list(self.objetos.keys()):
            self.cliente.subscribe(self.PREFIXO + endereco)
        self._conectado.set()

    def cadastrar(self, endereco, objeto):
        super().cadastrar(endereco, objeto)
        if self._conectado.is_set():
            self.cliente.subscribe(self.PREFIXO + endereco)

    def descadastrar_endereco(self, endereco):
        super().descadastrar_endereco(endereco)
        self.cliente.unsubscribe(self.PREFIXO + endereco)

    def enviar(self, endereco, tipo, dados):
        mensagem = json.dumps({"tipo": tipo, "dados": dados})
        self.cliente.publish(self.PREFIXO + endereco, mensagem)

    def ao_receber(self, cliente, userdata, msg):
        endereco = msg.topic[len(self.PREFIXO):]
        try:
            conteudo = json.loads(msg.payload.decode("utf-8"))
            destino = self.objetos.get(endereco)
            if destino is not None:
                destino.receber(conteudo["tipo"], conteudo["dados"])
        except Exception as erro:
            print("mensagem invalida em", msg.topic, "->", erro)

#  Escolhe a comunicacao pelo config.ini
def criar_comunicacao():
    if C.COMUNICACAO == "mqtt":
        print(f"Usando MQTT ({C.BROKER}:{C.PORTA})")
        return ComunicacaoMQTT(C.BROKER, C.PORTA)
    print("Usando chamada de funcao")
    return ComunicacaoFuncao()
