"""Base comum de FonteCamera e FonteVideo: quadro -> visão -> overlay -> EstadoMundo."""

from __future__ import annotations

import logging
import time

import numpy as np

from vss.configuracao import ConfigGeral, ConfigRobo
from vss.fontes.base import Fonte
from vss.jogo import SeletorEstadoJogo
from vss.modelos import EstadoJogo, EstadoMundo
from vss.visao.calibracao import Calibracao
from vss.visao.overlay import JanelaVisao
from vss.visao.processador import ProcessadorVisao, ResultadoVisao

log = logging.getLogger("vss.fontes.visao")


class FonteComVisao(Fonte):
    """Processa cada quadro e, se configurado, mostra o overlay.

    ``textos_extra`` aparece no overlay e ``ultima_tecla`` guarda a tecla do
    último quadro, para ferramentas como ``ferramentas.medir_bola``.

    Com ``troca_estado=True`` (usado pelo ``main.py``), as teclas ``p``, ``j``
    e Enter trocam o estado do jogo (``vss.jogo.SeletorEstadoJogo``). O estado
    começa em PARADO. Nenhuma tecla gera movimento. Sem a janela de overlay não
    há teclas e o estado fica em PARADO.
    """

    def __init__(
        self, geral: ConfigGeral, robos: dict[int, ConfigRobo] | None = None,
        troca_estado: bool = False,
    ) -> None:
        self.geral = geral
        self.robos = robos or {}
        self.seletor_estado: SeletorEstadoJogo | None = SeletorEstadoJogo() if troca_estado else None
        self.processador: ProcessadorVisao | None = None
        self.janela: JanelaVisao | None = None
        self.textos_extra: list[str] = []
        self.ultima_tecla = -1
        self.ultimo_resultado: ResultadoVisao | None = None
        self.fps_processamento = 0.0
        self.latencia_ms = 0.0
        self._ultimo_fim = 0.0

    def _preparar_visao(self, calib: Calibracao, largura: int, altura: int) -> None:
        calib.conferir_resolucao(largura, altura)
        v = self.geral.visao
        self.processador = ProcessadorVisao(
            calib, v.corrigir_paralaxe, self.geral.camera.altura_montagem_cm,
            robos=self.robos, cor_time=self.geral.cor,
        )
        if v.mostrar_overlay:
            self.janela = JanelaVisao(calib, self.processador.detector.roi)
        elif self.seletor_estado is not None:
            log.warning(
                "visao.mostrar_overlay está desligado: sem a janela não há teclas, "
                "então o estado do jogo fica em PARADO e os robôs não se movem"
            )

    def _processar(
        self, quadro: np.ndarray, t: float, t_captura: float | None, textos: list[str]
    ) -> EstadoMundo | None:
        r = self.processador.processar(quadro, t)
        fim = time.perf_counter()
        if t_captura is not None:
            self.latencia_ms = 1000 * (fim - t_captura)
        if self._ultimo_fim:
            dt = fim - self._ultimo_fim
            if dt > 0:
                inst = 1 / dt
                self.fps_processamento = inst if not self.fps_processamento else 0.9 * self.fps_processamento + 0.1 * inst
        self._ultimo_fim = fim
        self.ultimo_resultado = r

        if self.janela is not None:
            visao_ms = sum(r.tempos_ms.values())
            info = [f"processamento {self.fps_processamento:5.1f} fps | visao {visao_ms:4.1f} ms/quadro", *textos]
            if self.processador.motivo_sem_robos:
                info.append(f"robos desligados: {self.processador.motivo_sem_robos}")
            info += self.textos_extra
            if self.seletor_estado is not None:
                info.append(self.seletor_estado.texto(t))
            if not self.janela.mostrar(quadro, r, info):
                return None
            self.ultima_tecla = self.janela.ultima_tecla
            if self.seletor_estado is not None:
                self.seletor_estado.processar_tecla(self.ultima_tecla, t)
        estado_jogo = self.seletor_estado.estado if self.seletor_estado is not None else EstadoJogo()
        return EstadoMundo(t=t, bola=r.bola, aliados=r.aliados, adversarios=r.adversarios, estado_jogo=estado_jogo)

    def fechar(self) -> None:
        if self.janela is not None:
            self.janela.fechar()
            self.janela = None
