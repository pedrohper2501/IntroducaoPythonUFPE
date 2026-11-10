import sys
sys.dont_write_bytecode = True
#isso não fz parte do código, é apenas para o python parar de criar cache e não atualizar o código quando houver mudanças, assim não é necessário ficar limpando a pasta __pycache__ toda hora.

#O códdigo prorpiamente dito começa aqui

"""
Organização: optei por criar módulos separados para cada função por costume de projetos maiores e utilizei uma main.py mais enxuta para executar o programa.
Neste arquivo priorizei a leitura do .csv e a análise das linhas. os import NÃO SÃO FUNÇÕES EXTRAS do python, são apenas os módulos que eu criei, outro ponto importante de mencionar é que coloquei o caminho do arquivo .csv
pois estava dando algum erro no meu pc que não o encontrava de forma alguma sem o path completo (uso windows 11). Sobre o código em si, criei um 
dicionário para armazenar os dados de cada linha do .csv e utilizei o enumerate para ter o número da linha, assim posso informar ao usuário qual linha está sendo processada e quais os seus erros separadamente.
"""
from CPF import validar_CPF 
from Cartao import validar_cartao 
from Nome import validar_nome

path = "C:\\Users\\Perei\\programacao\\TrabalhosUFPE\\IntPython\\Lista1\\exemplo.csv"



print("iniciando análise do arquivo .csv")
with open(path, "r", encoding='utf-8') as arquivo:
        linhas = arquivo.readlines()
        for num, linha in enumerate(linhas, start=0):
            clear_line = linha.strip()
            if not clear_line:
                continue
            data = clear_line.split(',')
            if data[0].strip().lower() == 'nome':
                continue
            login={
                'nome': data[0].strip(),
                'cpf': data[1].strip(),
                'cartao': data[2].strip()
            }
            print(f"---Processando a linha{num}---")
            print(f"Nome: {login['nome']} | CPF: {login['cpf']} | Cartão: {login['cartao']}")
            resultado_nome = validar_nome(login['nome'])
            if resultado_nome is True:
                print("Nome válido.")
            else:
                print(f"Nome inválido: {resultado_nome}")
            resultado_cpf = validar_CPF(login['cpf'])

            if resultado_cpf is True:
                print("CPF válido.")
            else:
                print(f"CPF inválido: {resultado_cpf}")
            resultado_cartao = validar_cartao(login['cartao'])
            if resultado_cartao is True:
                print("Cartão de crédito válido.")
            else:
                print(f"Cartão de crédito inválido: {resultado_cartao}")