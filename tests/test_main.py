import os
from pathlib import Path

import pytest

import main
from vss.atuadores.base import Atuador
from vss.configuracao import carregar
from vss.fontes.base import Fonte
from vss.modelos import EstadoBola, EstadoJogo, EstadoMundo, EstadoRobo, FaseJogo

PASTA_CONFIG = Path(__file__).resolve().parent.parent / "config"


@pytest.mark.parametrize(
    ("argv", "trecho"),
    [
        (["--atuador", "serial"], "só funciona com a fonte 'camera'"),
        (["--fonte", "sim", "--atuador", "serial"], "só funciona com a fonte 'camera'"),
        (["--fonte", "video", "--video", "x.avi", "--atuador", "serial"], "só funciona com a fonte 'camera'"),
        (["--fonte", "camera", "--atuador", "serial"], "serial.porta está vazia"),  # geral.yaml tem porta: null
        (["--fonte", "camera", "--atuador", "sim"], "só funciona com a fonte 'sim'"),
        (["--fonte", "video", "--atuador", "nenhum"], "precisa do arquivo: --video"),
        (["--video", "x.avi"], "--video só vale com --fonte video"),
    ],
)
def test_combinacoes_invalidas_saem_com_mensagem(argv, trecho, capsys):
    assert main.main(argv) == 2
    assert trecho in capsys.readouterr().err


def test_opcao_inexistente_e_rejeitada_pelo_argparse():
    with pytest.raises(SystemExit):
        main.criar_parser().parse_args(["--fonte", "teclado"])


class FonteFalsa(Fonte):
    def __init__(self, n: int) -> None:
        self.n = n
        self.aberta = self.fechada = False

    def abrir(self):
        self.aberta = True

    def ler(self):
        if self.n == 0:
            return None
        self.n -= 1
        return EstadoMundo(0.0, EstadoBola(10.0, 0.0), {}, [], EstadoJogo())

    def fechar(self):
        self.fechada = True


class AtuadorFalso(Atuador):
    def __init__(self) -> None:
        self.enviados = []

    def enviar(self, comandos):
        self.enviados.append(list(comandos))


def test_loop_em_parado_so_manda_zero_e_para_no_fim():
    geral, _ = carregar(PASTA_CONFIG)
    fonte, atuador = FonteFalsa(5), AtuadorFalso()
    assert main.rodar(fonte, atuador, geral) == 5
    assert fonte.aberta and fonte.fechada
    assert len(atuador.enviados) == 6  # 5 quadros + parar() no fim
    for pacote in atuador.enviados:
        assert sorted(c.id for c in pacote) == sorted(geral.papeis)
        assert all(c.v_esq == 0.0 and c.v_dir == 0.0 for c in pacote)


def test_loop_respeita_max_quadros():
    geral, _ = carregar(PASTA_CONFIG)
    assert main.rodar(FonteFalsa(100), AtuadorFalso(), geral, max_quadros=7) == 7


def test_loop_aplica_estrategia_quando_estado_jogando():
    geral, robos = carregar(PASTA_CONFIG)

    class FonteJogando(Fonte):
        def __init__(self):
            self.estado = EstadoMundo(
                0.0,
                EstadoBola(0.0, 0.0, visivel=True),
                {
                    1: EstadoRobo(1, -67.0, 0.0, 0.0),
                    3: EstadoRobo(3, -20.0, 15.0, 0.0),
                },
                [],
                EstadoJogo(FaseJogo.JOGANDO),
            )

        def ler(self):
            if self.estado is None:
                return None
            estado, self.estado = self.estado, None
            return estado

    atuador = AtuadorFalso()
    assert main.rodar(FonteJogando(), atuador, geral, robos=robos) == 1
    comandos = {c.id: c for c in atuador.enviados[0]}
    assert comandos[1].v_esq == comandos[1].v_dir == 0.0
    assert (comandos[3].v_esq, comandos[3].v_dir) != (0.0, 0.0)


def test_simulador_abre_e_roda_sem_janela(monkeypatch):
    # critério de aceite da Fase 0, sem abrir janela de verdade
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    assert os.environ["SDL_VIDEODRIVER"] == "dummy"
    assert main.main(["--fonte", "sim", "--atuador", "sim", "--quadros", "30"]) == 0
    assert main.main(["--fonte", "sim", "--atuador", "nenhum", "--quadros", "5"]) == 0
