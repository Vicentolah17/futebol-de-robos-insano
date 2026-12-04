"""Fonte ao vivo: câmera USB + visão."""

from __future__ import annotations

import logging

from vss.configuracao import ConfigGeral, ConfigRobo
from vss.fontes.visao import FonteComVisao
from vss.modelos import EstadoMundo
from vss.visao.calibracao import Calibracao
from vss.visao.captura import Captura, ErroCamera, abrir_camera

log = logging.getLogger("vss.camera")


class FonteCamera(FonteComVisao):
    def __init__(
        self, geral: ConfigGeral, robos: dict[int, ConfigRobo] | None = None,
        troca_estado: bool = False,
    ) -> None:
        super().__init__(geral, robos, troca_estado)
        self.captura: Captura | None = None
        self._n = 0
        self.perdidos = 0  # quadros que a câmera mandou e o processamento não usou

    def abrir(self) -> None:
        calib = Calibracao.carregar(self.geral.caminho_calibracao)  # falha antes de abrir a câmera
        cap = abrir_camera(self.geral.camera)
        self.captura = Captura(cap).iniciar()
        try:
            primeiro = self.captura.proximo(0)
            if primeiro is None:
                raise ErroCamera(self.captura.erro or "a câmera não mandou quadros")
            altura, largura = primeiro[2].shape[:2]
            self._preparar_visao(calib, largura, altura)
        except Exception:
            self.fechar()  # o "with" não chama fechar se abrir falhar
            raise

    def ler(self) -> EstadoMundo | None:
        r = self.captura.proximo(self._n)
        if r is None:
            log.error("captura parou: %s", self.captura.erro or "sem quadros por 2 s")
            return None
        n, t, quadro = r
        if self._n:
            self.perdidos += n - self._n - 1
        self._n = n
        texto = f"captura {self.captura.fps:5.1f} fps | latencia {self.latencia_ms:4.1f} ms | perdidos {self.perdidos}"
        return self._processar(quadro, t, t, [texto])

    def fechar(self) -> None:
        if self.captura is not None:
            self.captura.parar()
            self.captura = None
        super().fechar()
