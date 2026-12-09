# Simulador de Tráfego com Carros Autônomos

Simulação, em tempo discreto, de uma cidade quadrada cortada por ruas retas onde só circulam carros autônomos. Uma **central de controle** recebe os pedidos das pessoas, manda o carro livre mais próximo buscá-las, calcula a rota até o destino e controla a velocidade dos carros para que não colidam. Não há semáforos.

---

## Bibliotecas necessárias e instalação

### Dependências do projeto

| Dependência | Uso no projeto | Obrigatória? |
|---|---|---|
| **Python 3.10+** | Execução do simulador (módulos padrão: `csv`, `itertools`, `random`, `threading`, `uuid`, `configparser`, `json`) | Sim |
| `matplotlib` | Interface gráfica da cidade e animação em tempo real (`FuncAnimation`) | Sim |
| `numpy` | Manipulação de arrays de coordenadas para renderização dos pontos no mapa | Sim |
| `paho-mqtt` | Cliente MQTT para troca de mensagens no modo `mqtt` | Apenas no modo MQTT |
| **Eclipse Mosquitto** | Broker MQTT local (`localhost:1883`) | Apenas no modo MQTT |
| **MQTTX** *(opcional)* | Cliente gráfico para enviar e inspecionar mensagens JSON nos tópicos | Opcional (testes manuais) |

---

### Instalação no Windows

1. **Instale o Python 3** (se ainda não tiver):
   - Baixe em [python.org/downloads](https://www.python.org/downloads/) e marque a opção **"Add Python to PATH"** durante a instalação, ou execute no PowerShell:
     ```powershell
     winget install Python.Python.3.12
     ```

2. **Crie um ambiente virtual (opcional, recomendado) e instale as bibliotecas Python:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install matplotlib numpy paho-mqtt
   ```

3. **Instale e inicie o broker MQTT (Mosquitto)** *(necessário apenas para o modo `mqtt`)*:
   - Via `winget` (ou pelo instalador em [mosquitto.org/download](https://mosquitto.org/download/)):
     ```powershell
     winget install EclipseFoundation.Mosquitto
     ```
   - Para iniciar o serviço (PowerShell como Administrador):
     ```powershell
     net start mosquitto
     ```
   - Alternativamente, execute manualmente no terminal:
     ```powershell
     "C:\Program Files\mosquitto\mosquitto.exe" -v
     ```

4. *(Opcional)* **Instale o MQTTX** para testar mensagens JSON visualmente:
   ```powershell
   winget install EMQ.MQTTX
   ```

---

### Instalação no Linux (Ubuntu / Debian)

1. **Instale o Python 3, `pip`, `venv` e o `python3-tk`** *(necessário para a janela gráfica do `matplotlib`)*:
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-pip python3-venv python3-tk
   ```

2. **Crie um ambiente virtual (recomendado) e instale as bibliotecas Python:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install matplotlib numpy paho-mqtt
   ```

3. **Instale e inicie o broker MQTT (Mosquitto)** *(necessário apenas para o modo `mqtt`)*:
   ```bash
   sudo apt install -y mosquitto mosquitto-clients
   sudo systemctl enable --now mosquitto
   ```
   - Verifique se o broker está ativo na porta `1883`:
     ```bash
     sudo systemctl status mosquitto
     ```

> **Outras distribuições Linux:**
> - **Fedora:** `sudo dnf install python3 python3-pip python3-tkinter mosquitto` e `sudo systemctl enable --now mosquitto`
> - **Arch Linux:** `sudo pacman -S python python-pip tk mosquitto` e `sudo systemctl enable --now mosquitto`

---

## Arquivos

| Arquivo | O que faz |
|---|---|
| `config.ini` | Todas as configurações: tipo de comunicação, broker, ruas, largura da faixa, velocidade, carros e pessoas iniciais. |
| `comunicacao.py` | Lê o `config.ini` e define a classe base `Comunicacao`, além de `ComunicacaoFuncao` e `ComunicacaoMQTT`. |
| `mapa.py` | Geometria da cidade (limites, largura da rua, distância segura), geração de `CRUZAMENTOS` e funções de posicionamento na faixa. |
| `central.py` | Classe `Central`: registra/descadastra carros, despacha pedidos, calcula rotas, evita colisões e guarda o histórico. |
| `carro.py` | Classe `Carro`: movimenta o veículo na grade, responde a comandos de rota/velocidade, envia `status`/`chegou` e suporta adoção de carros externos via `id_existente`. |
| `pessoa.py` | Classe `Pessoa`: solicita transporte à central e acompanha os avisos da viagem. |
| `main.py` | Classes `Simulacao` (incluindo sincronização dinâmica de veículos registrados/descadastrados via MQTT) e `Interface` (matplotlib). É o arquivo que se executa. |

---

## Como rodar

Com as dependências instaladas e o ambiente virtual ativado (caso utilize), execute:

```bash
python main.py
```

No Linux, caso o comando `python` não esteja mapeado, utilize `python3 main.py`. No modo MQTT, certifique-se de que o broker (Mosquitto) esteja em execução no endereço e porta configurados no `config.ini` (padrão: `localhost:1883`).

Na janela da simulação:

| Tecla | Ação |
|---|---|
| `1` | Cadastra um carro novo num cruzamento aleatório |
| `2` | Cria uma pessoa nova pedindo carro |
| `3` | Descadastra um carro que esteja livre |

Ao iniciar, o arquivo `historico.csv` é limpo para um novo registro. Ao fechar a janela, o histórico guardado pela central é salvo em `historico.csv`, com tempo, id, posição e velocidade de todos os carros.

**Legenda:** azul é carro livre (estacionado), laranja é carro indo buscar uma pessoa, vermelho é carro levando passageiro, triângulo verde é pessoa esperando e o X vermelho é o destino de uma pessoa.

---

## A cidade

- Cada rua tem **duas mãos com uma faixa cada**, então a largura de uma rua é `2 × faixa`.
- **Ruas horizontais** são definidas pelo `y` do canto inferior. Os cantos superiores são calculados somando a largura da rua.
- **Ruas verticais** são definidas pelo `x` do canto esquerdo. Os cantos direitos são calculados somando a largura da rua.
- A cidade é o **quadrado fechado** formado pelas ruas: a primeira e a última rua de cada direção são a borda. Assim, todas as ruas horizontais têm comprimento igual à largura da cidade, todas as verticais têm comprimento igual à altura, e nenhuma rua fica sem saída.
- Os endereços (posição da pessoa, destino, posição inicial do carro) são **cruzamentos**. Uma posição recebida que não seja um cruzamento é ajustada para o cruzamento mais próximo.
- O trânsito é **mão direita**: indo para leste o carro usa a faixa de baixo, para oeste a de cima, para norte a da direita e para sul a da esquerda.

---

## Como a simulação funciona

A cada passo de tempo (`dt`), o programa:

1. sincroniza os controladores locais (`Simulacao.carros`) com a `Central`: adota automaticamente carros registrados externamente via MQTT e remove os controladores de carros descadastrados;
2. move cada carro em direção ao próximo ponto da sua rota;
3. faz cada carro enviar sua posição e velocidade para a central;
4. faz a central despachar carros livres para os pedidos na fila;
5. faz a central recalcular a velocidade de cada carro para evitar colisões;
6. às vezes cria uma pessoa nova, conforme `prob_nova_pessoa`;
7. remove pessoas que já chegaram ao destino e redesenha a tela.

### Ciclo de uma viagem

```
Pessoa ──pedido──────────────▶ Central
Central ──rota até a pessoa──▶ Carro        (estado: buscando)
Central ──"carro a caminho"──▶ Pessoa
Carro ──chegou───────────────▶ Central
Central ──rota até o destino─▶ Carro        (estado: levando)
Central ──"carro chegou"─────▶ Pessoa
Carro ──chegou───────────────▶ Central
Central ──"chegou ao destino"▶ Pessoa       (carro volta a ficar livre/estacionado)
```

A rota é em **L**: o carro anda primeiro pela rua horizontal em que está até a coluna do destino e depois pela rua vertical.

### Registro e adoção automática de carros

- **Carros locais:** o carro gera um nome temporário, se cadastra na comunicação com esse nome e envia `registrar` para a central. A central responde com um **id único** e, a partir daí, o carro passa a ser endereçado por esse id.
- **Carros registrados externamente (MQTT / MQTTX):** ao detectar um novo `id` presente em `central.carros` sem controlador local correspondente, a `Simulacao` instancia automaticamente `Carro(com, pos, id_existente=id)` — cadastrando-o diretamente em `carro/<id>` sem reenviar `registrar`. Dessa forma, o veículo passa a andar sozinho, atender passageiros, publicar `status`/`chegou` e respeitar o controle de colisão, evitando veículos imóveis bloqueando cruzamentos. Quando um `descadastrar` é enviado via MQTT, o controlador local correspondente também é encerrado e removido.

### Controle de colisão

A central conhece a posição e a direção de todos os carros. Para cada carro em movimento, ela verifica se há outro carro **à frente e mais perto que a distância segura**:

- se o outro está na **mesma mão**, o carro de trás para;
- num **cruzamento**, quando os dois se veem na frente um do outro, passa o de **menor id** e o outro espera;
- carros na **contramão** estão em outra faixa e são ignorados;
- carros **estacionados** (livres) não obstruem a faixa e também são ignorados.

A central só manda o comando de velocidade quando ela muda, e o carro troca de velocidade na hora. Os carros andam em velocidade constante entre um comando e outro.

### Concorrência

No modo MQTT as mensagens chegam numa thread separada, ao mesmo tempo em que a simulação atualiza os objetos. Por isso a `Central` e cada `Carro` têm um `RLock` protegendo seus dados. É usado `RLock` e não `Lock` porque, no modo função, a central chama o carro, que chama a central de volta, tudo na mesma thread.

---

## Classe de comunicação

A classe base `Comunicacao` (`comunicacao.py`) tem:

- `cadastrar(endereco, objeto)`, para central, carros e pessoas se cadastrarem;
- `descadastrar_endereco(endereco)`, para remover endereços que saíram da simulação;
- **um método para cada mensagem**.

| Método | Destino | Mensagem |
|---|---|---|
| `registrar(nome, pos)` | central | carro pede registro |
| `descadastrar(id)` | central | carro sai do sistema |
| `pedir_carro(pessoa, pos, destino)` | central | pessoa pede transporte |
| `chegou(id)` | central | carro chegou ao fim da rota |
| `status(id, pos, vel, dir)` | central | posição e velocidade do carro |
| `enviar_id(nome, id)` | carro | resposta do registro |
| `enviar_rota(id, rota)` | carro | rota a seguir |
| `mudar_velocidade(id, vel)` | carro | nova velocidade |
| `avisar_pessoa(pessoa, msg, id)` | pessoa | avisos para a pessoa |

As duas classes filhas só implementam a entrega das mensagens:

- `ComunicacaoFuncao` chama `objeto.receber(tipo, dados)` diretamente;
- `ComunicacaoMQTT` publica um JSON no tópico `trafego/<endereço>`.

---

## Tópicos MQTT

Todas as mensagens têm o formato:

```json
{"tipo": "<tipo>", "dados": { ... }}
```

| Tópico | Tipo | Dados |
|---|---|---|
| `trafego/central` | `registrar` | `{"nome": "abc", "pos": [x, y]}` |
| `trafego/central` | `descadastrar` | `{"id": 3}` |
| `trafego/central` | `pedido` | `{"pessoa": "p1", "pos": [x, y], "destino": [x, y]}` |
| `trafego/central` | `status` | `{"id": 3, "pos": [x, y], "vel": 8, "dir": [1, 0]}` |
| `trafego/central` | `chegou` | `{"id": 3}` |
| `trafego/carro/<nome>` | `id` | `{"id": 3}` |
| `trafego/carro/<id>` | `rota` | `{"rota": [[x, y], [x, y]]}` |
| `trafego/carro/<id>` | `vel` | `{"vel": 8}` |
| `trafego/pessoa/<id>` | `aviso` | `{"msg": "carro chegou", "carro": 3}` |

### Testando com MQTTX ou terminal

No **MQTTX**, crie uma conexão apontando para o mesmo broker do `config.ini` (**Host:** `localhost`, **Port:** `1883`, protocolo `mqtt://`), inscreva-se em `trafego/#` para acompanhar o tráfego e publique mensagens no formato **JSON** no tópico `trafego/central`:

**Registrar um carro (passa a andar sozinho automaticamente):**
```json
{
  "tipo": "registrar",
  "dados": {
    "nome": "c_auto",
    "pos": [62, 62]
  }
}
```

**Criar um pedido de pessoa:**
```json
{
  "tipo": "pedido",
  "dados": {
    "pessoa": "p_externa",
    "pos": [62, 62],
    "destino": [122, 92]
  }
}
```

**Descadastrar um carro pelo ID:**
```json
{
  "tipo": "descadastrar",
  "dados": {
    "id": 11
  }
}
```

Exemplo equivalente via terminal com `mosquitto_pub`:

```bash
mosquitto_sub -t "trafego/carro/teste1" &
mosquitto_pub -t trafego/central -m '{"tipo":"registrar","dados":{"nome":"teste1","pos":[62,62]}}'
mosquitto_pub -t trafego/central -m '{"tipo":"descadastrar","dados":{"id":11}}'
```

> **Nota:** Um carro registrado externamente via MQTT é adotado automaticamente pelo simulador no passo seguinte (`dt`), assumindo movimentação autônoma, envio periódico de `status` e atendimento de passageiros sem necessidade de atualização manual. Caso deseje testar um carro novo junto com um pedido externo, envie o `registrar` antes do `pedido` para garantir que o controlador já esteja escutando `trafego/carro/<id>`.

---

## Configuração (`config.ini`)

| Chave | Significado |
|---|---|
| `comunicacao` | `funcao` ou `mqtt` |
| `broker`, `porta` | endereço do broker MQTT |
| `faixa` | largura de uma faixa |
| `ruas_h` | `y` do canto inferior de cada rua horizontal |
| `ruas_v` | `x` do canto esquerdo de cada rua vertical |
| `vel_max` | velocidade máxima |
| `dt` | passo de tempo da simulação |
| `periodo_status` | de quantos em quantos passos o carro envia o status |
| `carros` | posições iniciais como `[rua horizontal, rua vertical]` |
| `pessoas` | pessoas iniciais como `[[origem], [destino]]` |
| `prob_nova_pessoa` | chance, por passo, de surgir uma pessoa nova |

---

## Onde cada requisito está

| Requisito | Onde |
|---|---|
| Geometria da cidade, cruzamentos e faixas | `mapa.py` |
| Registro com id único | `central.py` (`Central.registrar_carro`), `carro.py` (`Carro.__init__`) |
| Adoção e remoção automática de carros externos (MQTT) | `carro.py` (`Carro.__init__` com `id_existente`), `main.py` (`Simulacao.passo`) |
| Pedido da pessoa | `pessoa.py` (`Pessoa.__init__`), `central.py` (`Central.receber_pedido`) |
| Escolha do carro livre | `central.py` (`Central.despachar_carros`) |
| Rota e aviso de chegada | `central.py` (`Central.carro_chegou`, `Central.calcular_rota`) |
| Carro estacionado não obstrui | `central.py` (`Central.carro_bloqueado` ignora carros livres) |
| Velocidade máxima e mudança instantânea | `carro.py` (`Carro.receber`, tipo `vel`) |
| Controle de colisão / distância segura | `mapa.py` (`DISTANCIA_SEGURA`), `central.py` (`Central.carro_bloqueado`, `Central.controlar_velocidades`) |
| Status periódico e ao entrar numa rua | `carro.py` (`Carro.passo`, `Carro.enviar_status`) |
| Histórico de todos os veículos | `central.py` (`Central.historico`), `main.py` (`Simulacao.salvar_historico`, `Simulacao.limpar_historico`) |
| Classe de comunicação com cadastro e um método por mensagem | `comunicacao.py` (`Comunicacao`) |
| Comunicação por função e por MQTT | `comunicacao.py` (`ComunicacaoFuncao`, `ComunicacaoMQTT`) |
| Escolha da comunicação pelo arquivo de configuração | `comunicacao.py` (`criar_comunicacao`), `config.ini` |
| Cadastro e descadastro durante a execução | `main.py` (teclas 1/2/3), mensagens MQTT |
| Ruas, faixa e quantidades configuráveis | `config.ini` |
| Lock nos objetos | `RLock` em `central.py` (`Central`) e `carro.py` (`Carro`) |

---

## Simplificações

- Os endereços são sempre cruzamentos.
- A rota é sempre em L (horizontal e depois vertical).
- Os carros são tratados como pontos. A distância segura é medida entre os centros e inclui uma folga para o tamanho do carro.
- Se um carro que está levando alguém for descadastrado, a viagem dessa pessoa é perdida. Se ele estava indo buscar alguém, o pedido volta para a fila.
