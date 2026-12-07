import math
from comunicacao import C

FAIXA = C.FAIXA
LARGURA_RUA = 2 * FAIXA  # duas maos, uma faixa cada

# A cidade comeca na primeira rua e termina na ultima (grade fechada).
CIDADE_X_MIN = C.RUAS_V[0]
CIDADE_X_MAX = C.RUAS_V[-1] + LARGURA_RUA
CIDADE_Y_MIN = C.RUAS_H[0]
CIDADE_Y_MAX = C.RUAS_H[-1] + LARGURA_RUA

# distancia entre os centros de dois carros abaixo da qual a central freia
DISTANCIA_SEGURA = 1 * FAIXA


def cruzamento(i, j):
    """Centro do cruzamento entre a rua horizontal i e a rua vertical j."""
    x = C.RUAS_V[j] + FAIXA
    y = C.RUAS_H[i] + FAIXA
    return [x, y]


CRUZAMENTOS = [
    cruzamento(i, j)
    for i in range(len(C.RUAS_H))
    for j in range(len(C.RUAS_V))
]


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
    return (
        posicao[0] + dy * FAIXA / 2,
        posicao[1] - dx * FAIXA / 2,
    )