"""Ponto de entrada do time autônomo.

    python main.py --fonte sim|camera|video --atuador sim|serial|nenhum

Loop: fonte (estado em cm) -> referência do time -> decisão -> atuador.
Regra da competição: nada de controle manual de robô aqui. O operador só
troca o estado do jogo (teclas p, j + Enter na janela da câmera; máquina
completa na Fase 7), nunca manda movimento. O estado inicial é PARADO.

O atuador ``serial`` manda os comandos para a base ESP32 e só vale com a
fonte ``camera``: a porta e o baud vêm de ``serial`` em ``config/geral.yaml``.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from vss.atuadores.base import Atuador
from vss.configuracao import ConfigGeral, ConfigRobo, ErroConfiguracao, carregar
from vss.fontes.base import Fonte
from vss.geometria import para_referencia_do_time
from vss.modelos import ComandoRoda, EstadoMundo, FaseJogo
from vss.estrategia.dupla import EstrategiaDoisRobos
from vss.visao.calibracao import ErroCalibracao
from vss.visao.captura import ErroCamera

log = logging.getLogger("vss")

FONTES = ("sim", "camera", "video")
ATUADORES = ("sim", "serial", "nenhum")
INTERVALO_LOG_S = 2.0


def criar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Time VSSS autônomo (UFT).")
    p.add_argument("--fonte", choices=FONTES, default="sim", help="de onde vem o estado do mundo")
    p.add_argument("--atuador", choices=ATUADORES, default="sim", help="para onde vão os comandos")
    p.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent / "config",
        help="pasta com geral.yaml e robos.yaml",
    )
    p.add_argument(
        "--quadros", type=int, default=0, help="encerra depois de N quadros (0 = até fechar)"
    )
    p.add_argument("--video", type=Path, help="arquivo de vídeo para --fonte video")
    p.add_argument(
        "--rapido", action="store_true", help="com --fonte video, processa sem esperar o tempo real"
    )
    return p


def validar(args: argparse.Namespace) -> str | None:
    """Mensagem de erro para combinações que não funcionam, ou ``None``."""
    if args.atuador == "sim" and args.fonte != "sim":
        return "O atuador 'sim' só funciona com a fonte 'sim'. Com câmera ou vídeo use --atuador nenhum."
    if args.atuador == "serial" and args.fonte != "camera":
        return (
            "O atuador 'serial' só funciona com a fonte 'camera': com simulador ou vídeo "
            "os robôs reais se moveriam a partir de dados que não são do campo."
        )
    if args.fonte == "video" and args.video is None:
        return "A fonte 'video' precisa do arquivo: --video caminho/do/video.avi"
    if args.video is not None and args.fonte != "video":
        return "--video só vale com --fonte video."
    return None


def validar_config(args: argparse.Namespace, geral: ConfigGeral) -> str | None:
    """Confere o que o atuador escolhido exige de ``geral.yaml``, ou ``None``."""
    if args.atuador != "serial":
        return None
    if not geral.serial.porta:
        return (
            "serial.porta está vazia (null) em config/geral.yaml. "
            "Preencha com a porta da base (por exemplo COM3) antes de usar --atuador serial."
        )
    baud = geral.serial.baud
    if not isinstance(baud, int) or isinstance(baud, bool) or baud <= 0:
        return f"serial.baud inválido em config/geral.yaml: {baud!r}"
    return None


def decidir(
    estado: EstadoMundo, geral: ConfigGeral, estrategia: EstrategiaDoisRobos | None = None
) -> list[ComandoRoda]:
    """Decisão sem contexto persistente: segura em zero fora de ``JOGANDO``.

    O loop usa :class:`EstrategiaDoisRobos` persistente para manter a histerese
    dos controladores. Esta função mantém o contrato usado por ferramentas e
    testes que pedem apenas uma decisão isolada.
    """
    if estado.estado_jogo.fase is not FaseJogo.JOGANDO or estrategia is None:
        return [ComandoRoda.parado(i) for i in sorted(geral.papeis)]
    return estrategia.decidir(estado)


class Cronometro:
    """Soma o tempo de cada etapa do loop e loga as médias periodicamente."""

    ETAPAS = ("fonte", "estrategia", "envio")

    def __init__(self) -> None:
        self._zerar(time.perf_counter())

    def _zerar(self, agora: float) -> None:
        self.inicio = agora
        self.quadros = 0
        self.soma = dict.fromkeys(self.ETAPAS, 0.0)

    def registrar(self, duracoes: dict[str, float]) -> None:
        for etapa, d in duracoes.items():
            self.soma[etapa] += d
        self.quadros += 1
        agora = time.perf_counter()
        if agora - self.inicio >= INTERVALO_LOG_S:
            n = self.quadros
            medias = "  ".join(f"{e} {1000 * self.soma[e] / n:.2f} ms" for e in self.ETAPAS)
            log.info("%.1f fps  %s", n / (agora - self.inicio), medias)
            self._zerar(agora)


def rodar(
    fonte: Fonte,
    atuador: Atuador,
    geral: ConfigGeral,
    max_quadros: int = 0,
    robos: dict[int, ConfigRobo] | None = None,
) -> int:
    """Roda o loop até a fonte acabar, Ctrl+C ou ``max_quadros``. Devolve os quadros rodados."""
    ids = sorted(geral.papeis)
    estrategia = EstrategiaDoisRobos(geral, robos or {})
    quadros = 0
    with fonte, atuador:
        cronometro = Cronometro()  # depois de abrir, para não contar a criação da janela
        try:
            while True:
                t0 = time.perf_counter()
                estado = fonte.ler()
                if estado is None:
                    break
                t1 = time.perf_counter()
                estado = para_referencia_do_time(estado, geral.atacando_para_direita)
                comandos = decidir(estado, geral, estrategia)
                t2 = time.perf_counter()
                atuador.enviar(comandos)
                t3 = time.perf_counter()
                cronometro.registrar({"fonte": t1 - t0, "estrategia": t2 - t1, "envio": t3 - t2})
                quadros += 1
                if max_quadros and quadros >= max_quadros:
                    break
        except KeyboardInterrupt:
            log.info("interrompido pelo teclado (Ctrl+C)")
        finally:
            try:
                atuador.parar(ids)
            except (OSError, RuntimeError) as e:
                # Sem comando por 100 ms o firmware do robô para sozinho.
                log.error("não consegui enviar a parada final: %s", e)
    return quadros


def criar_fonte_e_atuador(
    args: argparse.Namespace, geral: ConfigGeral, robos: dict[int, ConfigRobo]
) -> tuple[Fonte, Atuador]:
    from vss.atuadores.nenhum import AtuadorNenhum

    if args.fonte == "sim":
        # import aqui para os modos sem simulador não dependerem do pygame
        from simulador.sessao import SessaoSimulador
        from vss.atuadores.simulador import AtuadorSimulador
        from vss.fontes.simulador import FonteSimulador

        sessao = SessaoSimulador(geral, robos, fps=geral.fps_alvo)
        atuador = AtuadorSimulador(sessao) if args.atuador == "sim" else AtuadorNenhum()
        return FonteSimulador(sessao), atuador
    if args.fonte == "camera":
        from vss.fontes.camera import FonteCamera

        if args.atuador == "serial":
            # import aqui para os outros modos não dependerem do pyserial
            from vss.atuadores.serial_base import AtuadorSerial

            atuador = AtuadorSerial(geral.serial.porta, geral.serial.baud)
        else:
            atuador = AtuadorNenhum()
        return FonteCamera(geral, robos, troca_estado=True), atuador
    from vss.fontes.video import FonteVideo

    fonte = FonteVideo(geral, args.video, tempo_real=not args.rapido, robos=robos, troca_estado=True)
    return fonte, AtuadorNenhum()


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    erro = validar(args)
    if erro:
        print(erro, file=sys.stderr)
        return 2
    try:
        geral, robos = carregar(args.config)
    except ErroConfiguracao as e:
        print(f"Erro de configuração: {e}", file=sys.stderr)
        return 2

    erro = validar_config(args, geral)
    if erro:
        print(f"Erro de configuração: {erro}", file=sys.stderr)
        return 2

    log.info(
        "time %s, atacando para a %s, robôs %s",
        geral.cor.value,
        "direita" if geral.atacando_para_direita else "esquerda",
        geral.papeis,
    )
    if args.atuador == "serial":
        log.info("atuador serial em %s a %d baud; o jogo começa em PARADO", geral.serial.porta, geral.serial.baud)
    fonte, atuador = criar_fonte_e_atuador(args, geral, robos)
    try:
        quadros = rodar(fonte, atuador, geral, args.quadros, robos)
    except (ErroCalibracao, ErroCamera) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        # porta serial inexistente ou USB desconectada no meio do jogo
        print(f"Erro de comunicação (porta serial?): {e}", file=sys.stderr)
        return 2
    log.info("encerrado depois de %d quadros", quadros)
    return 0


if __name__ == "__main__":
    sys.exit(main())
