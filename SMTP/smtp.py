from socket import *
from getpass import getpass
from pathlib import Path
import ssl
import base64

msg = "\r\n Eu amo redes de computadores!"
endmsg = "\r\n.\r\n"

mailserver = ('smtp.gmail.com', 587)
remetente = input('Seu Gmail: ').strip()
senha = getpass('Senha de app: ').replace(' ', '')
destinatario = 'teste@gmail.com'

imagem = Path(__file__).parent / 'imagem.png'
imagemBase64 = base64.encodebytes(imagem.read_bytes()).decode().replace('\n', '\r\n')

clientSocket = socket(AF_INET, SOCK_STREAM)
clientSocket.connect(mailserver)

recv = clientSocket.recv(1024).decode()
print(recv)
if recv[:3] != '220':
    print('220 resposta não recebida do servidor.')

ehloCommand = 'EHLO Luan\r\n'
clientSocket.send(ehloCommand.encode())
recv1 = clientSocket.recv(1024).decode()
print(recv1)
if recv1[:3] != '250':
    print('250 resposta não recebida do servidor.')

tlsCommand = 'STARTTLS\r\n'
clientSocket.send(tlsCommand.encode())
recvTls = clientSocket.recv(1024).decode()
print(recvTls)
if recvTls[:3] != '220':
    print('220 resposta não recebida do servidor.')

contexto = ssl.create_default_context()
clientSocket = contexto.wrap_socket(clientSocket, server_hostname=mailserver[0])

clientSocket.send(ehloCommand.encode())
recvEhlo = clientSocket.recv(1024).decode()
print(recvEhlo)
if recvEhlo[:3] != '250':
    print('250 resposta não recebida do servidor.')

authCommand = 'AUTH LOGIN\r\n'
clientSocket.send(authCommand.encode())
recvAuth = clientSocket.recv(1024).decode()
print(recvAuth)
if recvAuth[:3] != '334':
    print('334 resposta não recebida do servidor.')

usuarioBase64 = base64.b64encode(remetente.encode()) + b'\r\n'
clientSocket.send(usuarioBase64)
recvUsuario = clientSocket.recv(1024).decode()
print(recvUsuario)
if recvUsuario[:3] != '334':
    print('334 resposta não recebida do servidor.')

senhaBase64 = base64.b64encode(senha.encode()) + b'\r\n'
clientSocket.send(senhaBase64)
recvSenha = clientSocket.recv(1024).decode()
print(recvSenha)
if recvSenha[:3] != '235':
    print('235 resposta não recebida do servidor.')

mailFromCommand = f'MAIL FROM:<{remetente}>\r\n'
clientSocket.send(mailFromCommand.encode())
recv2 = clientSocket.recv(1024).decode()
print(recv2)
if recv2[:3] != '250':
    print('250 resposta não recebida do servidor.')

rcptToCommand = f'RCPT TO:<{destinatario}>\r\n'
clientSocket.send(rcptToCommand.encode())
recv3 = clientSocket.recv(1024).decode()
print(recv3)
if recv3[:3] != '250':
    print('250 resposta não recebida do servidor.')

dataCommand = 'DATA\r\n'
clientSocket.send(dataCommand.encode())
recv4 = clientSocket.recv(1024).decode()
print(recv4)
if recv4[:3] != '354':
    print('354 resposta não recebida do servidor.')

cabecalho = (f'From: Luan <{remetente}>\r\n'
             f'To: <{destinatario}>\r\n'
             'Subject: Lab SMTP - Redes 2\r\n'
             'MIME-Version: 1.0\r\n'
             'Content-Type: multipart/mixed; boundary="fronteira"\r\n')

parteTexto = ('\r\n--fronteira\r\n'
              'Content-Type: text/plain; charset=utf-8\r\n')

parteImagem = ('\r\n--fronteira\r\n'
               'Content-Type: image/png\r\n'
               'Content-Transfer-Encoding: base64\r\n'
               f'Content-Disposition: inline; filename="{imagem.name}"\r\n'
               '\r\n'
               f'{imagemBase64}'
               '--fronteira--')

clientSocket.send(cabecalho.encode())
clientSocket.send(parteTexto.encode())
clientSocket.send(msg.encode())
clientSocket.sendall(parteImagem.encode())

clientSocket.send(endmsg.encode())
recv5 = clientSocket.recv(1024).decode()
print(recv5)
if recv5[:3] != '250':
    print('250 resposta não recebida do servidor.')

quitCommand = 'QUIT\r\n'
clientSocket.send(quitCommand.encode())
recv6 = clientSocket.recv(1024).decode()
print(recv6)
if recv6[:3] != '221':
    print('221 resposta não recebida do servidor.')

clientSocket.close()
