# Simulador de Tráfego com Carros Autônomos

Simulação, em tempo discreto, de uma cidade quadrada cortada por ruas retas onde só circulam carros autônomos. Uma **central de controle** recebe os pedidos das pessoas, manda o carro livre mais próximo buscá-las, calcula a rota até o destino e controla a velocidade dos carros para que não colidam. Não há semáforos.

---

## Arquivos

| Arquivo | O que faz |
|---|---|
| `config.ini` | Todas as configurações: tipo de comunicação, broker, ruas, largura da faixa, velocidade, carros e pessoas iniciais. |
| `comunicacao.py` | Lê o `config.ini` e define a classe base `Comunicacao`, além de `ComunicacaoFuncao` e `ComunicacaoMQTT`. |
| `mapa.py` | Geometria da cidade (limites, largura da rua, distância segura), geração de `CRUZAMENTOS` e funções de posicionamento na faixa. |
| `central.py` | Classe `Central`: registra/descadastra carros, despacha pedidos, calcula rotas, evita colisões e guarda o histórico. |
| `carro.py` | Classe `Carro`: movimenta o veículo na grade, responde a comandos de rota/velocidade e envia `status` e `chegou`. |
| `pessoa.py` | Classe `Pessoa`: solicita transporte à central e acompanha os avisos da viagem. |
| `main.py` | Classes `Simulacao` e `Interface` (matplotlib). É o arquivo que se executa. |

---

## Como rodar

```bash
pip install matplotlib numpy paho-mqtt
python main.py
```

O `paho-mqtt` só é necessário no modo MQTT. Nesse modo também é preciso ter um broker rodando (por exemplo, o Mosquitto) no endereço configurado no `config.ini`.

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

1. move cada carro em direção ao próximo ponto da sua rota;
2. faz cada carro enviar sua posição e velocidade para a central;
3. faz a central despachar carros livres para os pedidos na fila;
4. faz a central recalcular a velocidade de cada carro para evitar colisões;
5. às vezes cria uma pessoa nova, conforme `prob_nova_pessoa`;
6. remove pessoas que já chegaram ao destino e redesenha a tela.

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

### Registro dos carros

O carro gera um nome temporário, se cadastra na comunicação com esse nome e envia `registrar` para a central, que é o endereço conhecido. A central responde com um **id único** e, a partir daí, o carro passa a ser endereçado por esse id.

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

Exemplo de cadastro e descadastro de um carro externo pelo terminal:

```bash
mosquitto_sub -t "trafego/carro/teste1" &
mosquitto_pub -t trafego/central -m '{"tipo":"registrar","dados":{"nome":"teste1","pos":[30,30]}}'
mosquitto_pub -t trafego/central -m '{"tipo":"descadastrar","dados":{"id":6}}'
```

Um carro registrado por fora aparece na tela e pode receber passageiros. Quem precisa movê-lo e mandar `status` e `chegou` é o programa externo.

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