"""
A função validar_CPF é responsável por validar um número de CPF (Cadastro de Pessoas Físicas) fornecido como entrada. O CPF deve seguir regras específicas para ser considerado válido,
entre elas estão os números verificadores que são calculados a partir dos primeiros nove dígitos do CPF. A função realiza as seguintes etapas de validação:
1. Verifica se o CPF foi fornecido;
2. Verifica se o CPF contém apenas caracteres válidos (números, pontos, traços e espaços). Se houver caracteres inválidos;
3. Verifica se o CPF possui exatamente 11 dígitos;
4. Verifica se todos os dígitos do CPF são iguais, o que é considerado inválido;
5. Calcula os dígitos verificadores do CPF e compara com os dígitos fornecidos.
Caso algum dos critérios de validação não seja atendido, a função retorna uma mensagem de erro específica. Se o CPF for válido, a função retorna True.
"""

def validar_CPF(cpf):
    
    if not cpf:
        return "O CPF é obrigatório. Por favor, insira um CPF."

    char_pass = "0123456789.-/ "
    check_char = all(char in char_pass for char in cpf)
    if not check_char:
        return "O CPF contém caracteres inválidos. Por favor, insira apenas números, pontos, traços ou espaços."

    if len(cpf) > 30:
        return "Grande quantidade de caracteres detectada. Possivel erro de digitação ou tentaiva de ataque. Por favor, insira um CPF válido."

    clear = ''.join(c for c in cpf if c.isdigit())
    if len(clear) != 11:
        return "O CPF deve conter exatamente 11 dígitos. Por favor, insira um CPF válido."
    if len(set(clear)) == 1:
        return "O CPF contém todos os dígitos iguais. Por favor, insira um CPF válido."

    soma_1 = 0
    for d, w in zip(clear[:9], range(10, 1, -1)):
        soma_1 += int(d) * w

    resto_1 = (soma_1 * 10) % 11
    dv1 = 0 if resto_1 == 10 else resto_1

    soma_2 = 0
    for d, w in zip(clear[:10], range(11, 1, -1)):
        soma_2 += int(d) * w

    resto_2 = (soma_2 * 10) % 11
    dv2 = 0 if resto_2 == 10 else resto_2
    if int(clear[9]) != dv1 or int(clear[10]) != dv2:
        return "Erro nos digitos verificadores. Por favor, insira um CPF válido."    

    return True
