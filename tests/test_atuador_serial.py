"""AtuadorSerial com uma conexão falsa: nenhuma porta real é aberta."""

import pytest

from vss.atuadores import serial_base
from vss.atuadores.serial_base import REPETICOES_PARADA, AtuadorSerial, montar_pacote
from vss.modelos import ComandoRoda


class ConexaoFalsa:
    def __init__(self, porta, baud, timeout=None, write_timeout=None):
        self.porta, self.baud, self.timeout, self.write_timeout = porta, baud, timeout, write_timeout
        self.is_open = True
        self.escritos: list[bytes] = []
        self.escrever_so = None  # simula escrita incompleta

    def write(self, dados):
        self.escritos.append(bytes(dados))
        return len(dados) if self.escrever_so is None else self.escrever_so

    def close(self):
        self.is_open = False


def _abrir(monkeypatch, porta="COM9", baud=115200):
    criadas = []

    def fabrica(*a, **kw):
        c = ConexaoFalsa(*a, **kw)
        criadas.append(c)
        return c

    monkeypatch.setattr(serial_base.serial, "Serial", fabrica)
    atuador = AtuadorSerial(porta, baud)
    atuador.abrir()
    return atuador, criadas[0]


def test_abrir_usa_porta_baud_e_timeout_de_escrita(monkeypatch):
    atuador, conexao = _abrir(monkeypatch, "COM9", 57600)
    assert (conexao.porta, conexao.baud) == ("COM9", 57600)
    assert conexao.write_timeout == 0.1  # escrita travada não pode congelar o loop


def test_enviar_escreve_o_pacote_e_a_sequencia_anda_e_da_a_volta(monkeypatch):
    atuador, conexao = _abrir(monkeypatch)
    cmd = [ComandoRoda(1, 0.5, -0.5)]
    atuador._sequencia = 255
    atuador.enviar(cmd)
    atuador.enviar(cmd)
    assert conexao.escritos[0] == montar_pacote(cmd, 255)
    assert conexao.escritos[1] == montar_pacote(cmd, 0)


def test_escrita_incompleta_levanta_oserror(monkeypatch):
    atuador, conexao = _abrir(monkeypatch)
    conexao.escrever_so = 2
    with pytest.raises(OSError, match="incompleta"):
        atuador.enviar([ComandoRoda(1, 0, 0)])


def test_parar_repete_o_pacote_de_parada_com_sequencias_diferentes(monkeypatch):
    monkeypatch.setattr(serial_base.time, "sleep", lambda s: None)
    atuador, conexao = _abrir(monkeypatch)
    atuador.parar([1, 3])
    assert len(conexao.escritos) == REPETICOES_PARADA >= 2
    for i, pacote in enumerate(conexao.escritos):
        assert pacote == montar_pacote([ComandoRoda.parado(1), ComandoRoda.parado(3)], i)


def test_parar_com_porta_fechada_levanta_runtimeerror():
    with pytest.raises(RuntimeError, match="chame abrir"):
        AtuadorSerial("COM9").parar([1])


def test_fechar_fecha_a_conexao_e_exige_abrir_de_novo(monkeypatch):
    atuador, conexao = _abrir(monkeypatch)
    atuador.fechar()
    assert not conexao.is_open
    with pytest.raises(RuntimeError, match="chame abrir"):
        atuador.enviar([ComandoRoda.parado(1)])
