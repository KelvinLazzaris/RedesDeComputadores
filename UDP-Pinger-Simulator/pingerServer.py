import random
from socket import *

serverPort = 12000
serverSocket = socket(AF_INET, SOCK_DGRAM)

# Atribuir endereço IP e número da porta ao socket
serverSocket.bind(('', serverPort))
print(f"Servidor UDP de Ping ativo na porta {serverPort}...")

while True:
    rand = random.randint(0, 10)

    # Receber o pacote do cliente junto com o endereço de origem
    message, address = serverSocket.recvfrom(1024)

    message = message.upper()

    # Não responde
    if rand < 4:
        print("Simulando perda de pacote.\n")
        continue

    # Caso contrário, o servidor responde
    serverSocket.sendto(message, address)
    print(f"Respondendo ao cliente {address} com a mensagem: {message.decode()}\n")
