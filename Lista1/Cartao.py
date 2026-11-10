"""
A função validar_cartão, semelhante a do CPF, analisa se o número do cartão de crédito fornecido é válido. Da mesma forma, um cartão possui o calculo de luhn, que é 
um algoritmo de validação de números de identificação. A função realiza as seguintes etapas de validação:
1. Verifica se o número do cartão foi fornecido;
2. Verifica se o número do cartão possui exatamente 16 dígitos;
3. Verifica se todos os dígitos do cartão são iguais, o que é considerado inválido;
4. Calcula o dígito de verificação do cartão utilizando o algoritmo de Luhn     
Se algum dos critérios de validação não for atendido, a função retorna uma mensagem de erro específica. Se o cartão for válido, a função retorna True.
"""

def validar_cartao(cartao):
    if not cartao: 
        return "O número do cartão é obrigatório. Por favor, insira um número de cartão."

    clear = ''.join(c for c in cartao if c.isdigit())
    if len(clear) != 16:
        return "O número do cartão deve conter exatamente 16 dígitos. Por favor, insira um número de cartão válido."

    if len(set(clear)) == 1:
        return "O número do cartão contém todos os dígitos iguais. Por favor, insira um número de cartão válido."

    luhn = 0
    for i in range(len(clear)): 
                        digito = int(clear[-(i + 1)])
                        if i % 2 == 1:
                            digito = digito * 2
                            if digito > 9:
                                digito = digito - 9
                        luhn += digito
    if luhn % 10 != 0:
        return "O número do cartão é inválido. Por favor, insira um número de cartão válido."

    return True

yyyyyyuuuiiiiyyyuuuiiiooijjjkijkjkm 9 hj ninn 9oi8h n b76tttty