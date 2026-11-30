from socket import *
import os
import sys
import struct
import time
import select

ICMP_ECHO_REQUEST = 8   
ICMP_ECHO_REPLY = 0
ICMP_DEST_UNREACHABLE = 3
ICMP_TIME_EXCEEDED = 11

DEST_UNREACHABLE_CODES = {
    0: "Rede de destino inalcançável",
    1: "Host de destino inalcançável",
    2: "Protocolo de destino inalcançável",
    3: "Porta de destino inalcançável",
    4: "Fragmentação necessária, mas o bit DF está ligado",
    5: "Falha na rota de origem",
    6: "Rede de destino desconhecida",
    7: "Host de destino desconhecido",
    8: "Host de origem isolado",
    9: "Comunicação com a rede de destino proibida administrativamente",
    10: "Comunicação com o host de destino proibida administrativamente",
    11: "Rede inalcançável para o tipo de serviço",
    12: "Host inalcançável para o tipo de serviço",
    13: "Comunicação proibida administrativamente (filtro)",
}

TIME_EXCEEDED_CODES = {
    0: "TTL expirou em trânsito",
    1: "Tempo de remontagem de fragmentos excedido",
}

def checksum(data):
    csum = 0
    countTo = (len(data) // 2) * 2
    count = 0

    while count < countTo:
        thisVal = data[count + 1] * 256 + data[count]
        csum = csum + thisVal
        csum = csum & 0xffffffff
        count = count + 2

    if countTo < len(data):
        csum = csum + data[len(data) - 1]
        csum = csum & 0xffffffff

    csum = (csum >> 16) + (csum & 0xffff)
    csum = csum + (csum >> 16)
    answer = ~csum
    answer = answer & 0xffff
    answer = answer >> 8 | (answer << 8 & 0xff00)
    return answer


def describeError(icmpType, code):
    if icmpType == ICMP_DEST_UNREACHABLE:
        texto = DEST_UNREACHABLE_CODES.get(code, "Destino inalcançável")
        return f"Destination Unreachable - {texto} (tipo 3, código {code})"
    if icmpType == ICMP_TIME_EXCEEDED:
        texto = TIME_EXCEEDED_CODES.get(code, "Tempo excedido")
        return f"Time Exceeded - {texto} (tipo 11, código {code})"
    return f"Mensagem ICMP tipo {icmpType}, código {code}"

# Aguarda e analisa respostas ICMP recebidas
def receiveOnePing(mySocket, ID, seq, timeout, destAddr):
    timeLeft = timeout

    while 1:
        startedSelect = time.time()
        whatReady = select.select([mySocket], [], [], timeLeft)
        howLongInSelect = (time.time() - startedSelect)
        if whatReady[0] == []:
            return None, "Request timed out."

        timeReceived = time.time()
        recPacket, addr = mySocket.recvfrom(1024)

        ipHeaderLen = (recPacket[0] & 0x0F) * 4
        ttl = recPacket[8]

        icmpHeader = recPacket[ipHeaderLen:ipHeaderLen + 8]
        if len(icmpHeader) == 8:
            icmpType, code, recChecksum, packetID, sequence = struct.unpack("bbHHh", icmpHeader)

            if icmpType == ICMP_ECHO_REPLY and packetID == ID and sequence == seq:
                bytesInDouble = struct.calcsize("d")
                payload = recPacket[ipHeaderLen + 8:ipHeaderLen + 8 + bytesInDouble]
                timeSent = struct.unpack("d", payload)[0]
                rtt = timeReceived - timeSent
                numBytes = len(recPacket) - ipHeaderLen 
                return rtt, (f"Resposta de {addr[0]}: bytes={numBytes} seq={sequence} "
                             f"TTL={ttl} tempo={rtt * 1000:.3f} ms")

            if icmpType in (ICMP_DEST_UNREACHABLE, ICMP_TIME_EXCEEDED):
                origIPStart = ipHeaderLen + 8
                if len(recPacket) > origIPStart:
                    origIPLen = (recPacket[origIPStart] & 0x0F) * 4
                    origICMP = recPacket[origIPStart + origIPLen:origIPStart + origIPLen + 8]
                    if len(origICMP) == 8:
                        _, _, _, origID, origSeq = struct.unpack("bbHHh", origICMP)
                        if origID == ID and origSeq == seq:
                            return None, f"Resposta de {addr[0]}: {describeError(icmpType, code)}"

        timeLeft = timeLeft - howLongInSelect
        if timeLeft <= 0:
            return None, "Request timed out."

# Manda o pacote ICMP pro destino
def sendOnePing(mySocket, destAddr, ID, seq):
    myChecksum = 0

    header = struct.pack("bbHHh", ICMP_ECHO_REQUEST, 0, myChecksum, ID, seq)
    data = struct.pack("d", time.time())

    myChecksum = checksum(header + data)

    if sys.platform == 'darwin':
        myChecksum = htons(myChecksum) & 0xffff
    else:
        myChecksum = htons(myChecksum)

    header = struct.pack("bbHHh", ICMP_ECHO_REQUEST, 0, myChecksum, ID, seq)
    packet = header + data

    mySocket.sendto(packet, (destAddr, 1))


def doOnePing(destAddr, timeout, seq=1):
    icmp = getprotobyname("icmp")
    mySocket = socket(AF_INET, SOCK_RAW, icmp)

    myID = os.getpid() & 0xFFFF
    seq = seq & 0x7FFF
    sendOnePing(mySocket, destAddr, myID, seq)
    result = receiveOnePing(mySocket, myID, seq, timeout, destAddr)

    mySocket.close()
    return result


def printStats(host, dest, enviados, rtts):
    recebidos = len(rtts)
    perdidos = enviados - recebidos
    taxaPerda = (perdidos / enviados * 100) if enviados else 0.0

    print(f"\n--- Estatísticas de ping para {host} [{dest}] ---")
    print(f"{enviados} pacotes transmitidos, {recebidos} recebidos, {perdidos} perdidos, "
          f"{taxaPerda:.1f}% de perda de pacotes")

    if rtts:
        rttMin = min(rtts) * 1000
        rttMax = max(rtts) * 1000
        rttAvg = sum(rtts) / len(rtts) * 1000
        print(f"RTT mínimo/médio/máximo = {rttMin:.3f}/{rttAvg:.3f}/{rttMax:.3f} ms")
    else:
        print("Nenhuma resposta recebida; não foi possível calcular o RTT.")


def ping(host, timeout=1, count=10):
    dest = gethostbyname(host)
    print("Pinging " + host + " [" + dest + "]:")
    print("")

    rtts = []
    enviados = 0
    try:
        while count == 0 or enviados < count:
            rtt, mensagem = doOnePing(dest, timeout, enviados + 1)
            enviados += 1
            print(mensagem)
            if rtt is not None:
                rtts.append(rtt)
            if count == 0 or enviados < count:
                time.sleep(1)
    except KeyboardInterrupt:
        print("\nPing interrompido pelo usuário.")

    printStats(host, dest, enviados, rtts)

if __name__ == "__main__":
    hosts = [
        "127.0.0.1",              # teste local
        "www.caida.org",          # América do Norte (San Diego, EUA)
        "www.uni-heidelberg.de",  # Europa (Alemanha)
        "www.anu.edu.au",         # Oceania (Austrália)
        "www.tsinghua.edu.cn",    # Ásia (China)
    ]

    for host in hosts:
        try:
            ping(host, timeout=1, count=10)
        except gaierror:
            print(f"Não foi possível resolver o nome do host '{host}'.")
        except PermissionError:
            print("Erro: raw sockets exigem privilégios de administrador.")
            print()
        print()
