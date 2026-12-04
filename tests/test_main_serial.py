"""Integração do atuador serial no main.py, sem abrir porta nem câmera reais."""

import dataclasses
from pathlib import Path

import pytest

import main
from vss.atuadores.base import Atuador
from vss.atuadores.nenhum import AtuadorNenhum
from vss.atuadores.serial_base import AtuadorSerial
from vss.configuracao import carregar
from vss.fontes.base import Fonte
from vss.fontes.camera import FonteCamera
from vss.fontes.video import FonteVideo
from vss.modelos import EstadoBola, EstadoJogo, EstadoMundo

PASTA_CONFIG = Path(__file__).resolve().parent.parent / "config"


def _geral_com_serial(porta, baud=115200):
    geral, robos = carregar(PASTA_CONFIG)
    return dataclasses.replace(geral, serial=dataclasses.replace(geral.serial, porta=porta, baud=baud)), robos


def _args(*argv):
    return main.criar_parser().parse_args(list(argv))


def test_config_padrao_nao_inventa_porta():
    geral, _ = carregar(PASTA_CONFIG)
    assert geral.serial.porta is None


def test_validar_config_recusa_serial_sem_porta():
    geral, _ = _geral_com_serial(None)
    assert "serial.porta" in main.validar_config(_args("--fonte", "camera", "--atuador", "serial"), geral)
    geral, _ = _geral_com_serial("")
    assert "serial.porta" in main.validar_config(_args("--fonte", "camera", "--atuador", "serial"), geral)


@pytest.mark.parametrize("baud", [0, -9600, 1.5, "115200", True])
def test_validar_config_recusa_baud_invalido(baud):
    geral, _ = _geral_com_serial("COM9", baud)
    assert "serial.baud" in main.validar_config(_args("--fonte", "camera", "--atuador", "serial"), geral)


def test_validar_config_ignora_serial_quando_o_atuador_e_outro():
    geral, _ = _geral_com_serial(None)
    assert main.validar_config(_args("--fonte", "camera", "--atuador", "nenhum"), geral) is None
    assert main.validar_config(_args("--fonte", "camera", "--atuador", "serial"), _geral_com_serial("COM9")[0]) is None


def test_criar_usa_porta_e_baud_do_geral_yaml_e_liga_troca_de_estado():
    geral, robos = _geral_com_serial("COM9", 57600)  # baud diferente do padrão: prova que vem do yaml
    fonte, atuador = main.criar_fonte_e_atuador(_args("--fonte", "camera", "--atuador", "serial"), geral, robos)
    assert isinstance(atuador, AtuadorSerial)
    assert (atuador.porta, atuador.baud) == ("COM9", 57600)
    assert isinstance(fonte, FonteCamera)
    assert fonte.seletor_estado is not None
    assert atuador._conexao is None  # criar não abre a porta


def test_camera_sem_serial_continua_com_atuador_nenhum():
    geral, robos = _geral_com_serial(None)
    fonte, atuador = main.criar_fonte_e_atuador(_args("--fonte", "camera", "--atuador", "nenhum"), geral, robos)
    assert isinstance(atuador, AtuadorNenhum)
    assert fonte.seletor_estado is not None


def test_video_tem_troca_de_estado_e_atuador_nenhum():
    geral, robos = _geral_com_serial(None)
    fonte, atuador = main.criar_fonte_e_atuador(
        _args("--fonte", "video", "--video", "x.avi", "--atuador", "nenhum"), geral, robos
    )
    assert isinstance(fonte, FonteVideo) and fonte.seletor_estado is not None
    assert isinstance(atuador, AtuadorNenhum)


def test_main_com_porta_inexistente_sai_com_mensagem(monkeypatch, tmp_path, capsys):
    # Pasta de config copiada, com porta preenchida; a fonte e a porta são falsas.
    for nome in ("geral.yaml", "robos.yaml"):
        texto = (PASTA_CONFIG / nome).read_text(encoding="utf-8")
        if nome == "geral.yaml":
            texto = texto.replace("porta: null", "porta: COM_INEXISTENTE")
        (tmp_path / nome).write_text(texto, encoding="utf-8")

    class FonteQualquer(Fonte):
        def ler(self):
            return None

    class SerialQueFalha(Atuador):
        def abrir(self):
            raise OSError("could not open port 'COM_INEXISTENTE'")

        def enviar(self, comandos):
            raise AssertionError("não deveria enviar")

    monkeypatch.setattr(main, "criar_fonte_e_atuador", lambda args, geral, robos: (FonteQualquer(), SerialQueFalha()))
    codigo = main.main(["--fonte", "camera", "--atuador", "serial", "--config", str(tmp_path)])
    assert codigo == 2
    assert "COM_INEXISTENTE" in capsys.readouterr().err


class _FonteN(Fonte):
    def __init__(self, n):
        self.n = n

    def ler(self):
        if self.n == 0:
            return None
        self.n -= 1
        return EstadoMundo(0.0, EstadoBola(0.0, 0.0), {}, [], EstadoJogo())


class _AtuadorQueCai(Atuador):
    """Simula a USB desconectada: toda escrita falha."""

    def __init__(self):
        self.tentativas = 0

    def enviar(self, comandos):
        self.tentativas += 1
        raise OSError("USB desconectada")


def test_loop_com_usb_desconectada_propaga_o_erro_original_e_tenta_parar():
    geral, _ = carregar(PASTA_CONFIG)
    atuador = _AtuadorQueCai()
    with pytest.raises(OSError, match="USB desconectada"):
        main.rodar(_FonteN(5), atuador, geral)
    assert atuador.tentativas == 2  # 1 do loop + 1 tentativa de parada final, sem mascarar o erro


def test_falha_so_na_parada_final_nao_derruba_o_encerramento():
    geral, _ = carregar(PASTA_CONFIG)

    class FalhaSoNoFim(Atuador):
        def __init__(self):
            self.n = 0

        def enviar(self, comandos):
            self.n += 1
            if self.n > 3:
                raise OSError("sumiu")

    assert main.rodar(_FonteN(3), FalhaSoNoFim(), geral) == 3
