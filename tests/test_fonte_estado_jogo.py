"""FonteComVisao: o estado do jogo vem das teclas, só com troca_estado=True."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from vss.configuracao import carregar
from vss.fontes.visao import FonteComVisao
from vss.modelos import EstadoBola, FaseJogo

PASTA_CONFIG = Path(__file__).resolve().parent.parent / "config"
J, P, ENTER = ord("j"), ord("p"), 13


class FonteTeste(FonteComVisao):
    def ler(self):  # não usada: os testes chamam _processar direto
        return None


class ProcessadorFalso:
    motivo_sem_robos = None

    def processar(self, quadro, t):
        return SimpleNamespace(bola=EstadoBola(0.0, 0.0), aliados={}, adversarios=[], tempos_ms={"visao": 1.0})


class JanelaFalsa:
    def __init__(self):
        self.ultima_tecla = -1
        self.infos = []
        self.aberta = True

    def mostrar(self, quadro, resultado, info):
        self.infos.append(list(info))
        return self.aberta

    def fechar(self):
        pass


def _fonte(troca_estado, com_janela=True):
    geral, _ = carregar(PASTA_CONFIG)
    fonte = FonteTeste(geral, troca_estado=troca_estado)
    fonte.processador = ProcessadorFalso()
    fonte.janela = JanelaFalsa() if com_janela else None
    return fonte


def _quadro(fonte, t, tecla=-1):
    if fonte.janela is not None:
        fonte.janela.ultima_tecla = tecla
    estado = fonte._processar(np.zeros((4, 4, 3), np.uint8), t, None, [])
    return estado


def test_comeca_parado():
    fonte = _fonte(True)
    assert _quadro(fonte, 0.0).estado_jogo.fase is FaseJogo.PARADO


def test_sequencia_armar_confirmar_e_parar():
    fonte = _fonte(True)
    assert _quadro(fonte, 0.0, J).estado_jogo.fase is FaseJogo.PARADO
    assert _quadro(fonte, 0.1, ENTER).estado_jogo.fase is FaseJogo.JOGANDO
    assert _quadro(fonte, 0.2).estado_jogo.fase is FaseJogo.JOGANDO  # sem tecla, continua
    assert _quadro(fonte, 0.3, P).estado_jogo.fase is FaseJogo.PARADO


def test_sem_troca_estado_as_teclas_sao_ignoradas():
    fonte = _fonte(False)
    for t, tecla in ((0.0, J), (0.1, ENTER), (0.2, ENTER)):
        assert _quadro(fonte, t, tecla).estado_jogo.fase is FaseJogo.PARADO
    assert fonte.seletor_estado is None


def test_sem_janela_nao_ha_tecla_e_fica_parado():
    fonte = _fonte(True, com_janela=False)
    for t in (0.0, 0.1, 0.2):
        assert _quadro(fonte, t).estado_jogo.fase is FaseJogo.PARADO


def test_overlay_mostra_o_estado_e_ultima_tecla_continua_disponivel():
    fonte = _fonte(True)
    _quadro(fonte, 0.0, J)
    assert any("estado: PARADO" in linha for linha in fonte.janela.infos[0])
    assert fonte.ultima_tecla == J  # ferramentas como medir_bola continuam lendo isto


def test_fechar_a_janela_encerra_a_fonte():
    fonte = _fonte(True)
    fonte.janela.aberta = False
    assert _quadro(fonte, 0.0) is None
