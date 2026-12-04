"""Atuador serial para enviar comandos de roda à base ESP32."""

from __future__ import annotations

import time
from collections.abc import Iterable

import serial

from vss.atuadores.base import Atuador
from vss.modelos import ComandoRoda


CABECALHO = bytes((0xAA, 0x55))
BAUD_PADRAO = 115200
REPETICOES_PARADA = 3  # o broadcast ESP-NOW não tem confirmação; o robô ainda para sozinho em 100 ms
INTERVALO_PARADA_S = 0.005


def montar_pacote(comandos: Iterable[ComandoRoda], sequencia: int) -> bytes:
    """Monta um pacote conforme o protocolo PC → base da seção 7.1."""
    if not isinstance(sequencia, int) or not 0 <= sequencia <= 0xFF:
        raise ValueError("sequencia deve estar entre 0 e 255")

    lista = list(comandos)
    if len(lista) > 0xFF:
        raise ValueError("o pacote aceita no máximo 255 robôs")

    ids: set[int] = set()
    dados = bytearray((*CABECALHO, sequencia, len(lista)))
    for comando in lista:
        if not isinstance(comando.id, int) or not 0 <= comando.id <= 0xFF:
            raise ValueError(f"id de robô inválido para o protocolo: {comando.id!r}")
        if comando.id in ids:
            raise ValueError(f"id de robô repetido no pacote: {comando.id}")
        ids.add(comando.id)

        dados.append(comando.id)
        for velocidade in (comando.v_esq, comando.v_dir):
            percentual = round(velocidade * 100)
            # ComandoRoda já restringe a velocidade a [-1, 1].
            dados.extend(percentual.to_bytes(1, byteorder="big", signed=True))

    checksum = 0
    for byte in dados[2:]:  # XOR de seq até o último byte do payload; sem cabeçalho.
        checksum ^= byte
    dados.append(checksum)
    return bytes(dados)


class AtuadorSerial(Atuador):
    """Envia pacotes binários pela USB serial, sem abrir a porta no construtor.

    ``timeout_s`` vale para leitura e escrita: uma escrita travada levanta
    ``serial.SerialTimeoutException`` (um ``OSError``) em vez de congelar o loop.
    """

    def __init__(self, porta: str, baud: int = BAUD_PADRAO, timeout_s: float = 0.1) -> None:
        if not porta:
            raise ValueError("porta serial precisa ser informada")
        if baud <= 0:
            raise ValueError("baud deve ser positivo")
        if timeout_s < 0:
            raise ValueError("timeout_s não pode ser negativo")
        self.porta = porta
        self.baud = baud
        self.timeout_s = timeout_s
        self._conexao: serial.Serial | None = None
        self._sequencia = 0

    def abrir(self) -> None:
        """Abre a porta serial explicitamente."""
        if self._conexao is not None and self._conexao.is_open:
            return
        self._conexao = serial.Serial(
            self.porta, self.baud, timeout=self.timeout_s, write_timeout=self.timeout_s
        )

    def enviar(self, comandos: list[ComandoRoda]) -> None:
        """Escreve um pacote; não tenta abrir uma porta implicitamente."""
        if self._conexao is None or not self._conexao.is_open:
            raise RuntimeError("atuador serial fechado; chame abrir() antes de enviar")
        pacote = montar_pacote(comandos, self._sequencia)
        escritos = self._conexao.write(pacote)
        if escritos != len(pacote):
            raise OSError(f"escrita serial incompleta: {escritos}/{len(pacote)} bytes")
        self._sequencia = (self._sequencia + 1) & 0xFF

    def parar(self, ids: Iterable[int]) -> None:
        """Manda rodas paradas algumas vezes, pois um pacote perdido não é reenviado."""
        ids = list(ids)
        for tentativa in range(REPETICOES_PARADA):
            if tentativa:
                time.sleep(INTERVALO_PARADA_S)
            self.enviar([ComandoRoda.parado(i) for i in ids])

    def fechar(self) -> None:
        """Fecha a porta, se estiver aberta."""
        if self._conexao is not None:
            self._conexao.close()
            self._conexao = None
