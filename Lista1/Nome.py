"""
No caso da função validar_nome, ela verifica se o nome fornecido é válido, criei ela mais para garantir a segurança do código contra hackers e possíveis erros
de usuários ao colocarem seus dados no arquivo .csv
"""

def validar_nome(nome):
    if not nome:
        return"Nenhum nome foi inserido. Por favor, insira um nome válido."

    char_pass = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZáàâãéèêíïóôõöúçÁÀÂÃÉÈÍÏÓÔÕÖÚÇ "
    check_char = all(char in char_pass for char in nome)
    if not check_char:
        return "O nome contém caracteres inválidos. Por favor, insira apenas letras e espaços."

    return True