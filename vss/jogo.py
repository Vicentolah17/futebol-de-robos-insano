"""Troca de estado do jogo feita pelo operador, depois da autorização do juiz.

Regra da competição: o operador só pode mandar comandos de *estado* (parar,
iniciar). Este módulo só produz um :class:`EstadoJogo`; ele nunca gera nem
altera comando de movimento. Quem transforma estado em movimento é a
estratégia, de forma autônoma.

Teclas (janela de visão):

- ``p``: vai para PARADO na hora (parar nunca pede confirmação).
- ``j``: arma o início. Não muda nada ainda.
- Enter: confirma o início, só se estiver armado e dentro de
  ``tempo_confirmacao_s``. Aí o estado vira JOGANDO.

O começo é sempre PARADO. Armar e confirmar em duas etapas evita que uma tecla
tocada por engano coloque robôs reais em movimento. O simulador mantém o ``j``
direto, porque lá não há robô físico.

A máquina completa (POSICIONANDO e bolas paradas) continua na Fase 7.
"""

from __future__ import annotations

import logging

from vss.modelos import EstadoJogo, FaseJogo

log = logging.getLogger("vss.jogo")

TECLAS_PARAR = (ord("p"), ord("P"))
TECLAS_ARMAR = (ord("j"), ord("J"))
TECLA_CONFIRMAR = 13  # Enter
TEMPO_CONFIRMACAO_S = 3.0  # janela entre armar e confirmar


class SeletorEstadoJogo:
    """Guarda o estado do jogo e aplica as teclas do operador.

    ``t`` é o instante do quadro, em segundos, no mesmo relógio em todas as
    chamadas (a fonte de visão já fornece isso).
    """

    def __init__(self, tempo_confirmacao_s: float = TEMPO_CONFIRMACAO_S) -> None:
        if tempo_confirmacao_s <= 0:
            raise ValueError("tempo_confirmacao_s deve ser positivo")
        self.tempo_confirmacao_s = tempo_confirmacao_s
        self._estado = EstadoJogo()  # PARADO
        self._armado_ate: float | None = None

    @property
    def estado(self) -> EstadoJogo:
        return self._estado

    def armado(self, t: float) -> bool:
        """``True`` se o início foi armado e ainda dá tempo de confirmar."""
        return self._armado_ate is not None and t <= self._armado_ate

    def processar_tecla(self, tecla: int, t: float) -> EstadoJogo:
        """Aplica uma tecla (``-1`` = nenhuma) e devolve o estado atual."""
        if self._armado_ate is not None and t > self._armado_ate:
            log.info("início expirou sem confirmação; continua %s", self._estado.fase.value)
            self._armado_ate = None
        if tecla < 0:
            return self._estado
        tecla &= 0xFF

        if tecla in TECLAS_PARAR:
            self._armado_ate = None
            self._mudar(FaseJogo.PARADO)
        elif tecla in TECLAS_ARMAR:
            if self._estado.fase is not FaseJogo.JOGANDO:
                self._armado_ate = t + self.tempo_confirmacao_s
                log.info("início armado: Enter confirma em até %.0f s, p cancela", self.tempo_confirmacao_s)
        elif tecla == TECLA_CONFIRMAR and self.armado(t):
            self._armado_ate = None
            self._mudar(FaseJogo.JOGANDO)
        return self._estado

    def texto(self, t: float) -> str:
        """Linha curta para o overlay."""
        fase = self._estado.fase
        if self.armado(t):
            restante = max(0.0, self._armado_ate - t)
            return f"estado: {fase.value.upper()} | INICIO ARMADO: Enter confirma ({restante:.1f} s), p cancela"
        if fase is FaseJogo.JOGANDO:
            return "estado: JOGANDO | p para parar"
        return f"estado: {fase.value.upper()} | j arma o inicio (so apos autorizacao do juiz)"

    def _mudar(self, fase: FaseJogo) -> None:
        if self._estado.fase is not fase:
            log.info("estado do jogo: %s -> %s", self._estado.fase.value, fase.value)
            self._estado = EstadoJogo(fase)
