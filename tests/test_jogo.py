"""Troca de estado do operador: só estado, começa em PARADO, início em duas etapas."""

import pytest

from vss.jogo import TEMPO_CONFIRMACAO_S, SeletorEstadoJogo
from vss.modelos import EstadoJogo, FaseJogo

J, P, ENTER = ord("j"), ord("p"), 13


def test_comeca_parado_e_sem_bola_parada():
    s = SeletorEstadoJogo()
    assert s.estado == EstadoJogo()
    assert s.estado.fase is FaseJogo.PARADO
    assert s.estado.bola_parada is None


def test_tecla_nenhuma_e_tecla_desconhecida_nao_mudam_nada():
    s = SeletorEstadoJogo()
    for tecla in (-1, ord("m"), ord(" "), 27, 0):
        assert s.processar_tecla(tecla, 0.0).fase is FaseJogo.PARADO
    assert not s.armado(0.0)


def test_j_sozinho_nao_inicia_so_arma():
    s = SeletorEstadoJogo()
    assert s.processar_tecla(J, 1.0).fase is FaseJogo.PARADO
    assert s.armado(1.0)


def test_enter_sem_armar_nao_inicia():
    s = SeletorEstadoJogo()
    assert s.processar_tecla(ENTER, 1.0).fase is FaseJogo.PARADO


def test_j_e_enter_dentro_do_prazo_iniciam():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 10.0)
    assert s.processar_tecla(ENTER, 10.0 + TEMPO_CONFIRMACAO_S).fase is FaseJogo.JOGANDO
    assert not s.armado(11.0)


def test_enter_depois_do_prazo_nao_inicia():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 10.0)
    assert s.processar_tecla(ENTER, 10.0 + TEMPO_CONFIRMACAO_S + 0.01).fase is FaseJogo.PARADO
    assert not s.armado(10.0 + TEMPO_CONFIRMACAO_S + 0.01)


def test_p_cancela_o_armamento():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 0.0)
    s.processar_tecla(P, 0.5)
    assert s.processar_tecla(ENTER, 1.0).fase is FaseJogo.PARADO


def test_p_para_na_hora_sem_confirmacao():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 0.0)
    s.processar_tecla(ENTER, 0.1)
    assert s.estado.fase is FaseJogo.JOGANDO
    assert s.processar_tecla(P, 0.2).fase is FaseJogo.PARADO


def test_depois_de_parar_e_preciso_armar_de_novo():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 0.0)
    s.processar_tecla(ENTER, 0.1)
    s.processar_tecla(P, 0.2)
    assert s.processar_tecla(ENTER, 0.3).fase is FaseJogo.PARADO


def test_j_durante_o_jogo_nao_rearma():
    s = SeletorEstadoJogo()
    s.processar_tecla(J, 0.0)
    s.processar_tecla(ENTER, 0.1)
    s.processar_tecla(J, 0.2)
    assert not s.armado(0.2)
    assert s.estado.fase is FaseJogo.JOGANDO


def test_maiusculas_e_bits_altos_da_tecla():
    s = SeletorEstadoJogo()
    s.processar_tecla(ord("J"), 0.0)
    s.processar_tecla(ENTER | 0x10000, 0.1)  # alguns backends devolvem bits extras
    assert s.estado.fase is FaseJogo.JOGANDO
    s.processar_tecla(ord("P") | 0x10000, 0.2)
    assert s.estado.fase is FaseJogo.PARADO


def test_tecla_repetida_do_overlay_e_inofensiva():
    # a janela pode repetir a última tecla em quadros sem leitura nova
    s = SeletorEstadoJogo()
    for t in (0.0, 0.016, 0.033):
        s.processar_tecla(J, t)
    assert s.estado.fase is FaseJogo.PARADO
    s.processar_tecla(ENTER, 0.05)
    for t in (0.066, 0.083, 0.1):
        s.processar_tecla(ENTER, t)
    assert s.estado.fase is FaseJogo.JOGANDO


def test_texto_do_overlay_descreve_o_estado():
    s = SeletorEstadoJogo()
    assert "PARADO" in s.texto(0.0) and "juiz" in s.texto(0.0)
    s.processar_tecla(J, 0.0)
    assert "ARMADO" in s.texto(1.0) and "Enter" in s.texto(1.0)
    s.processar_tecla(ENTER, 1.0)
    assert "JOGANDO" in s.texto(2.0)


@pytest.mark.parametrize("tempo", [0, -1.0])
def test_rejeita_tempo_de_confirmacao_invalido(tempo):
    with pytest.raises(ValueError, match="tempo_confirmacao_s"):
        SeletorEstadoJogo(tempo)
