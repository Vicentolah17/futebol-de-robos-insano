"""Confere a lógica do firmware do robô contra o protocolo em Python.

Compila ``firmware/testes/protocolo_cli.cpp`` no PC (g++, clang++ ou c++) e
alimenta com pacotes de ``montar_pacote``. Isso valida o protocolo, o duty de PWM
e o timeout de 100 ms, mas NÃO valida os .ino na placa. Sem compilador, é pulado.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from vss.atuadores.serial_base import montar_pacote
from vss.modelos import ComandoRoda

RAIZ = Path(__file__).resolve().parent.parent
_cache: dict[str, str] = {}


def _cli() -> str:
    if "exe" not in _cache:
        compilador = next((c for c in ("g++", "clang++", "c++") if shutil.which(c)), None)
        if compilador is None:
            pytest.skip("sem compilador C++ para testar o protocolo do firmware")
        exe = str(Path(tempfile.mkdtemp()) / "protocolo_cli")
        subprocess.run(
            [compilador, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-o", exe,
             str(RAIZ / "firmware" / "testes" / "protocolo_cli.cpp")],
            check=True, capture_output=True, text=True,
        )
        _cache["exe"] = exe
    return _cache["exe"]


def _rodar(*args) -> str:
    return subprocess.run([_cli(), *map(str, args)], check=True, capture_output=True, text=True).stdout.strip()


def _extrair(meu_id: int, pacote: bytes):
    resultado, esq, dir_, seq = _rodar("extrair", meu_id, pacote.hex()).split()
    return resultado, int(esq), int(dir_), int(seq)


def _com_checksum(corpo: bytes) -> bytes:
    """Monta um pacote à mão (para casos que montar_pacote recusa) com checksum certo."""
    c = 0
    for b in corpo[2:]:
        c ^= b
    return corpo + bytes((c,))


def test_cada_robo_acha_o_proprio_comando_no_pacote_do_python():
    pacote = montar_pacote([ComandoRoda(1, 1.0, -1.0), ComandoRoda(3, 0.254, -0.254)], sequencia=7)
    assert _extrair(1, pacote) == ("Ok", 100, -100, 7)
    assert _extrair(3, pacote) == ("Ok", 25, -25, 7)


def test_pacote_sem_o_meu_id_nao_renova_o_timeout():
    pacote = montar_pacote([ComandoRoda(1, 0.5, 0.5)], sequencia=1)
    assert _extrair(4, pacote)[0] == "SemEntradaParaMim"


def test_pacote_vazio_e_valido_mas_sem_entrada():
    assert _extrair(1, montar_pacote([], 0xA5))[0] == "SemEntradaParaMim"


def test_pacote_do_tamanho_maximo():
    comandos = [ComandoRoda(i, 0.01 * (i % 100), -0.01 * (i % 100)) for i in range(81)]
    pacote = montar_pacote(comandos, 255)
    assert len(pacote) <= 250
    assert _extrair(80, pacote) == ("Ok", 80, -80, 255)


def test_rejeita_checksum_cabecalho_e_tamanho():
    pacote = bytearray(montar_pacote([ComandoRoda(3, 0.5, 0.5)], 2))
    ruim = bytearray(pacote); ruim[-1] ^= 0x01
    assert _extrair(3, bytes(ruim))[0] == "ChecksumInvalido"
    ruim = bytearray(pacote); ruim[0] = 0xAB
    assert _extrair(3, bytes(ruim))[0] == "CabecalhoInvalido"
    ruim = bytearray(pacote); ruim[1] = 0x54
    assert _extrair(3, bytes(ruim))[0] == "CabecalhoInvalido"
    assert _extrair(3, bytes(pacote[:-1]))[0] == "ContagemInvalida"   # faltou o checksum
    assert _extrair(3, bytes(pacote) + b"\x00")[0] == "ContagemInvalida"  # sobrou um byte
    assert _extrair(3, bytes(pacote[:3]))[0] == "TamanhoInvalido"


def test_rejeita_id_repetido_e_velocidade_fora_da_faixa():
    repetido = _com_checksum(bytes((0xAA, 0x55, 1, 2, 1, 10, 10, 1, 20, 20)))
    assert _extrair(1, repetido)[0] == "IdRepetido"
    for fora in (101, -101, 127, -128):
        pacote = _com_checksum(bytes((0xAA, 0x55, 1, 1, 3, fora & 0xFF, 0)))
        assert _extrair(3, pacote)[0] == "VelocidadeInvalida", fora


def test_item_invalido_de_outro_robo_invalida_o_pacote_todo():
    pacote = _com_checksum(bytes((0xAA, 0x55, 1, 2, 1, 50, 50, 2, 120, 0)))
    assert _extrair(1, pacote)[0] == "VelocidadeInvalida"


@pytest.mark.parametrize("limite", [50, 80, 100])
def test_duty_chega_no_limite_do_robo_e_nao_passa(limite):
    maximo = 255
    esperado = round(limite / 100 * maximo)
    assert abs(int(_rodar("duty", 100, limite, 0, maximo)) - esperado) <= 1
    assert abs(int(_rodar("duty", -100, limite, 0, maximo)) - esperado) <= 1  # ré tem o mesmo limite
    anterior = 0
    for pct in range(0, 101, 5):
        duty = int(_rodar("duty", pct, limite, 0, maximo))
        assert anterior <= duty <= esperado + 1
        anterior = duty


def test_duty_zero_e_limite_zero_sempre_desligam():
    assert int(_rodar("duty", 0, 80, 0, 255)) == 0
    assert int(_rodar("duty", 100, 0, 0, 255)) == 0  # firmware sem limite configurado nunca aciona


def test_duty_com_zona_morta_parte_dela_e_chega_no_limite():
    assert int(_rodar("duty", 1, 80, 20, 255)) >= round(0.20 * 255) - 1
    assert abs(int(_rodar("duty", 100, 80, 20, 255)) - round(0.80 * 255)) <= 1
    assert int(_rodar("duty", 0, 80, 20, 255)) == 0


def test_timeout_de_100_ms_inclusive_e_sobrevive_ao_estouro_do_millis():
    assert _rodar("expira", 1099, 1000) == "0"
    assert _rodar("expira", 1100, 1000) == "1"
    assert _rodar("expira", 5000, 1000) == "1"
    assert _rodar("expira", 1000, 1000) == "0"
    ultimo = 0xFFFFFFF0  # millis() vai dar a volta
    assert _rodar("expira", (ultimo + 99) & 0xFFFFFFFF, ultimo) == "0"
    assert _rodar("expira", (ultimo + 100) & 0xFFFFFFFF, ultimo) == "1"


def test_firmware_nao_inventa_valores_pendentes():
    robo = (RAIZ / "firmware" / "robo" / "robo.ino").read_text(encoding="utf-8")
    base = (RAIZ / "firmware" / "base" / "base.ino").read_text(encoding="utf-8")
    for nome in ("ID_ROBO_TODO", "CANAL_ESPNOW_TODO", "LIMITE_PWM_PERCENT_TODO"):
        assert f"constexpr uint8_t {nome} = 0;" in robo, nome
    assert "constexpr uint8_t CANAL_ESPNOW_TODO = 0;" in base
    # pinagem confirmada em 02/12/2026
    for linha in ("PIN_PWMA = 0", "PIN_AIN1 = 1", "PIN_AIN2 = 3", "PIN_PWMB = 4", "PIN_BIN1 = 5", "PIN_BIN2 = 6"):
        assert linha in robo, linha
