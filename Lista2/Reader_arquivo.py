import os
import json
import struct
import serial
import numpy as np
import matplotlib.pyplot as plt

class LeitorArquivo:
    def __init__(self, caminho, tamanho, mul_tempo, mul_tensao):
        self.caminho = caminho
        self.tamanho = tamanho
        self.mul_tempo = mul_tempo
        self.mul_tensao = mul_tensao

    def ler_dados(self):
        tempo = []
        tensao = []
        # 2 bytes (tempo) + 2 bytes (tensão) = 4 bytes por amostra
        bytes_esperados = self.tamanho * 4 

        try:
            with open(self.caminho, 'rb') as arquivo:
                data = arquivo.read(bytes_esperados)
        except FileNotFoundError:
            print(f"Erro: O arquivo '{self.caminho}' não foi encontrado.")
            return [], []

        amostras = len(data) // 4

        if amostras != self.tamanho:
            print(f"Erro no Arquivo: Tamanho lido ({amostras}) difere do esperado ({self.tamanho}).")
        
        if amostras == 0:
            return [], []

        # 'h' representa um inteiro curto (2 bytes). Multiplicamos por 2 para extrair os pares.
        formato = f'<{amostras*2}h' 
        valores = struct.unpack(formato, data[:amostras*4])

        for i in range(0, len(valores), 2):
            tempo.append(valores[i] * self.mul_tempo)
            tensao.append(valores[i + 1] * self.mul_tensao)
            
        return tempo, tensao


class LeitorSerial:
    def __init__(self, porta, baudrate, tamanho, mul_tempo, mul_tensao):
        self.porta = porta
        self.baudrate = baudrate
        self.tamanho = tamanho
        self.mul_tempo = mul_tempo
        self.mul_tensao = mul_tensao

    def ler_dados(self):
        tempo = []
        tensao = []
        bytes_esperados = self.tamanho * 4

        try:
            # O timeout de 1 segundo ajudará a detetar o silêncio entre transmissões
            with serial.Serial(self.porta, self.baudrate, timeout=1.0) as ser:
                print("Sincronizando com a porta serial (aguardando intervalo de 1s)...")
                
                # Esvazia o buffer inicial e aguarda o silêncio (timeout)
                while True:
                    lixo = ser.read(1)
                    if not lixo: 
                        break # Se não leu nada em 1s, encontrou o intervalo entre sequências
                
                print("Sincronizado! Lendo a próxima sequência completa...")
                # Restaura um timeout um pouco maior para garantir a leitura do bloco inteiro
                ser.timeout = 2.0 
                data = ser.read(bytes_esperados)

        except serial.SerialException as e:
            print(f"Erro na Serial: Não foi possível abrir ou ler da porta {self.porta}.\nDetalhes: {e}")
            return [], []

        amostras = len(data) // 4

        if amostras != self.tamanho:
            print(f"Erro na Serial: Tamanho recebido ({amostras}) difere do esperado ({self.tamanho}).")

        if amostras == 0:
            return [], []

        formato = f'<{amostras*2}h' 
        valores = struct.unpack(formato, data[:amostras*4])

        for i in range(0, len(valores), 2):
            tempo.append(valores[i] * self.mul_tempo)
            tensao.append(valores[i + 1] * self.mul_tensao)

        return tempo, tensao


def calcular_fft(tempo, tensao):
    tempo_arr = np.array(tempo)
    tensao_arr = np.array(tensao)
    N = len(tensao_arr)
    
    if N < 2:
        print("Erro: Número insuficiente de amostras para calcular a FFT.")
        return [], []

    dt = np.mean(np.diff(tempo_arr))
    if dt == 0:
        print("Erro: Intervalo de tempo entre amostras é zero.")
        return [], []   

    freqs = np.fft.rfftfreq(N, d=dt)
    fft_vals = np.fft.rfft(tensao_arr)

    magnitude = np.abs(fft_vals) * (2.0 / N)
    magnitude[0] /= 2.0 

    return freqs, magnitude


def plotar_graficos(tempos, tensoes, frequencias, magnitudes, titulo_fonte=""):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle(f"Análise de Dados - {titulo_fonte}", fontsize=14)

    # Gráfico 1: Domínio do Tempo
    ax1.plot(tempos, tensoes, color='blue', linewidth=1.5)
    ax1.set_title('Sinal no Domínio do Tempo')
    ax1.set_xlabel('Tempo (s)')
    ax1.set_ylabel('Tensão (V)')
    ax1.grid(True, linestyle='--', alpha=0.7)

    # Gráfico 2: Domínio da Frequência (FFT)
    if len(frequencias) > 1:
        ax2.plot(frequencias[1:], magnitudes[1:], color='red', linewidth=1.5)
    else:
        ax2.plot(frequencias, magnitudes, color='red', linewidth=1.5)    
        
    ax2.set_title('Espectro de Frequência (FFT)')
    ax2.set_xlabel('Frequência (Hz)')
    ax2.set_ylabel('Magnitude')
    ax2.grid(True, linestyle='--', alpha=0.7)
    
    plt.tight_layout()
    plt.show()
    

def main():
    pasta_do_script = os.path.dirname(os.path.abspath(__file__))
    caminho_config = os.path.join(pasta_do_script, 'config.json')

    try:
        with open(caminho_config, 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        print("Erro: Arquivo 'config.json' não encontrado. Crie o arquivo e tente novamente.")
        return
    except json.JSONDecodeError:
        print("Erro: Arquivo 'config.json' inválido.")
        return

    CAMINHO_ARQUIVO = os.path.join(pasta_do_script, config.get('caminho_arquivo', 'dados.bin'))
    TAMANHO = config['tamanho']
    MUL_TEMPO = config['mul_tempo']
    MUL_TENSAO = config['mul_tensao']
    PORTA_SERIAL = config['porta_serial']
    BAUDRATE = config['baudrate']

    leitor_arq = LeitorArquivo(CAMINHO_ARQUIVO, TAMANHO, MUL_TEMPO, MUL_TENSAO)
    leitor_ser = LeitorSerial(PORTA_SERIAL, BAUDRATE, TAMANHO, MUL_TEMPO, MUL_TENSAO)

    print(f"--- Iniciando leitura do Arquivo: {CAMINHO_ARQUIVO} ---")
    tempos_arq, tensoes_arq = leitor_arq.ler_dados()
    
    if tempos_arq:
        print("Arquivo lido com sucesso! Calculando FFT e gerando gráfico...")
        freq_arq, mag_arq = calcular_fft(tempos_arq, tensoes_arq)
        plotar_graficos(tempos_arq, tensoes_arq, freq_arq, mag_arq, "Arquivo")

    print("\n--------------------------------------------------\n")

    print(f"--- Iniciando leitura da Serial: {PORTA_SERIAL} ---")
    tempos_ser, tensoes_ser = leitor_ser.ler_dados()
    
    if tempos_ser:
        print("Dados da serial recebidos com sucesso! Calculando FFT e gerando gráfico...")
        freq_ser, mag_ser = calcular_fft(tempos_ser, tensoes_ser)
        plotar_graficos(tempos_ser, tensoes_ser, freq_ser, mag_ser, "Serial")

if __name__ == '__main__':
    main()