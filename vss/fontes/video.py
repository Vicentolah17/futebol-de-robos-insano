"""Fonte a partir de vídeo gravado, para desenvolver a visão sem o campo."""

from __future__ import annotations

import csv
import time
from pathlib import Path

import cv2

from vss.configuracao import ConfigGeral, ConfigRobo
from vss.fontes.visao import FonteComVisao
from vss.modelos import EstadoMundo
from vss.visao.calibracao import Calibracao
from vss.visao.captura import ErroCamera


def ler_instantes(caminho_video: Path) -> list[float] | None:
    """Instantes reais de cada quadro, do .csv salvo por ``ferramentas.gravar_video``."""
    csv_path = caminho_video.with_suffix(".csv")
    if not csv_path.exists():
        return None
    with open(csv_path, newline="", encoding="utf-8") as arq:
        return [float(linha["t_s"]) for linha in csv.DictReader(arq)]


class FonteVideo(FonteComVisao):
    """O tempo de cada quadro vem do vídeo, não do relógio.

    Usa os instantes do .csv da gravação se existir; senão, número / fps.
    Com ``tempo_real=False`` processa o mais rápido possível (métricas).
    """

    def __init__(
        self, geral: ConfigGeral, caminho: Path, tempo_real: bool = True,
        robos: dict[int, ConfigRobo] | None = None, troca_estado: bool = False,
    ) -> None:
        super().__init__(geral, robos, troca_estado)
        self.caminho = Path(caminho)
        self.tempo_real = tempo_real
        self.cap: cv2.VideoCapture | None = None
        self.fps_video = 60.0
        self._instantes: list[float] | None = None
        self._n = 0
        self._inicio = 0.0

    def abrir(self) -> None:
        calib = Calibracao.carregar(self.geral.caminho_calibracao)
        self.cap = cv2.VideoCapture(str(self.caminho))
        if not self.cap.isOpened():
            raise ErroCamera(f"não abriu o vídeo {self.caminho}")
        self.fps_video = self.cap.get(cv2.CAP_PROP_FPS) or 60.0
        self._instantes = ler_instantes(self.caminho)
        largura = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        altura = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        try:
            self._preparar_visao(calib, largura, altura)
        except Exception:
            self.fechar()  # o "with" não chama fechar se abrir falhar
            raise
        self._inicio = time.perf_counter()

    def ler(self) -> EstadoMundo | None:
        ok, quadro = self.cap.read()
        if not ok:
            return None
        if self._instantes is not None and self._n < len(self._instantes):
            t = self._instantes[self._n]
        else:
            t = self._n / self.fps_video
        self._n += 1
        if self.tempo_real:
            espera = self._inicio + t - time.perf_counter()
            if espera > 0:
                time.sleep(espera)
        return self._processar(quadro, t, None, [f"video {self.caminho.name} quadro {self._n}"])

    def fechar(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        super().fechar()
