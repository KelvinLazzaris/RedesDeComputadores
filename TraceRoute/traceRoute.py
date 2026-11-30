from socket import *
import os
import sys
import struct
import time
import select
import binascii

ICMP_ECHO_REQUEST = 8
ICMP_ECHO_REPLY = 0
ICMP_DEST_UNREACHABLE = 3
ICMP_TIME_EXCEEDED = 11
MAX_HOPS = 25
TIMEOUT = 2.0
TRIES = 2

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

def checksum(string):
    csum = 0
    countTo = (len(string) // 2) * 2
    count = 0

    while count < countTo:
        thisVal = string[count + 1] * 256 + string[count]
        csum = csum + thisVal
        csum = csum & 0xffffffff
        count = count + 2

    if countTo < len(string):
        csum = csum + string[len(string) - 1]
        csum = csum & 0xffffffff

    csum = (csum >> 16) + (csum & 0xffff)
    csum = csum + (csum >> 16)
    answer = ~csum
    answer = answer & 0xffff
    answer = answer >> 8 | (answer << 8 & 0xff00)
    return answer


def build_packet(ID, seq):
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
    return packet


def receive_packet(mySocket, ID, seq):
    timeLeft = TIMEOUT

    while True:
        startedSelect = time.time()
        whatReady = select.select([mySocket], [], [], timeLeft)
        howLongInSelect = (time.time() - startedSelect)
        if whatReady[0] == []:
            raise timeout("Request timed out.")

        recvPacket, addr = mySocket.recvfrom(1024)
        timeReceived = time.time()

        ipHeaderLen = (recvPacket[0] & 0x0F) * 4
        icmpHeader = recvPacket[ipHeaderLen:ipHeaderLen + 8]
        if len(icmpHeader) == 8:
            types, code, _, packetID, sequence = struct.unpack("bbHHh", icmpHeader)

            if types == ICMP_ECHO_REPLY and packetID == ID and sequence == seq:
                return recvPacket, addr, timeReceived

            if types in (ICMP_TIME_EXCEEDED, ICMP_DEST_UNREACHABLE):
                origIPStart = ipHeaderLen + 8
                if len(recvPacket) > origIPStart:
                    origIPLen = (recvPacket[origIPStart] & 0x0F) * 4
                    origICMP = recvPacket[origIPStart + origIPLen:origIPStart + origIPLen + 8]
                    if len(origICMP) == 8:
                        _, _, _, origID, origSeq = struct.unpack("bbHHh", origICMP)
                        if origID == ID and origSeq == seq:
                            return recvPacket, addr, timeReceived

        timeLeft = timeLeft - howLongInSelect
        if timeLeft <= 0:
            raise timeout("Request timed out.")


def host_name(ip):
    try:
        name = gethostbyaddr(ip)[0]
    except (herror, gaierror):
        return ip
    return f"{name} [{ip}]"


def print_hop(ttl, rtt, ip):
    print(f"{ttl:>3}   {rtt * 1000:>4.0f} ms   {host_name(ip)}")


def get_route(hostname):
    destAddr = gethostbyname(hostname)
    myID = os.getpid() & 0xFFFF
    print(f"Traceroute para {hostname} [{destAddr}], no máximo {MAX_HOPS} saltos:")
    print("")

    seq = 0
    for ttl in range(1, MAX_HOPS + 1):
        for tries in range(TRIES):
            seq += 1
            icmp = getprotobyname("icmp")
            mySocket = socket(AF_INET, SOCK_RAW, icmp)
            mySocket.setsockopt(IPPROTO_IP, IP_TTL, struct.pack('I', ttl))
            mySocket.settimeout(TIMEOUT)

            try:
                d = build_packet(myID, seq)
                mySocket.sendto(d, (destAddr, 0))
                t = time.time()
                recvPacket, addr, timeReceived = receive_packet(mySocket, myID, seq)

            except timeout:
                continue

            else:
                ipHeaderLen = (recvPacket[0] & 0x0F) * 4
                types, code = struct.unpack("bb", recvPacket[ipHeaderLen:ipHeaderLen + 2])

                if types == ICMP_TIME_EXCEEDED:
                    print_hop(ttl, timeReceived - t, addr[0])

                elif types == ICMP_DEST_UNREACHABLE:
                    print_hop(ttl, timeReceived - t, addr[0])
                    texto = DEST_UNREACHABLE_CODES.get(code, "Destino inalcançável")
                    print(f"\n{texto} (tipo 3, código {code}).")
                    return

                elif types == ICMP_ECHO_REPLY:
                    bytesInDouble = struct.calcsize("d")
                    timeSent = struct.unpack("d", recvPacket[ipHeaderLen + 8:ipHeaderLen + 8 + bytesInDouble])[0]
                    print_hop(ttl, timeReceived - timeSent, addr[0])
                    print("\nDestino alcançado.")
                    return

                break

            finally:
                mySocket.close()

        else:
            print(f"{ttl:>3}      *      Request timed out.")

    print(f"\nDestino não alcançado em {MAX_HOPS} saltos.")


if __name__ == "__main__":
    hosts = [
        ("www.caida.org", "América do Norte (San Diego, EUA)"),
        ("www.uni-heidelberg.de", "Europa (Heidelberg, Alemanha)"),
        ("www.anu.edu.au", "Oceania (Canberra, Austrália)"),
        ("www.tsinghua.edu.cn", "Ásia (Pequim, China)"),
    ]

    for host, continente in hosts:
        print(f"===== {continente} =====")
        try:
            get_route(host)
        except gaierror:
            print(f"Não foi possível resolver o nome do host '{host}'.")
        except PermissionError:
            print("Erro: raw sockets exigem privilégios de administrador (sudo no Linux/macOS).")
        print()
