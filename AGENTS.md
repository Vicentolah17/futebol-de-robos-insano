<!-- MD criado para compatibilidade com codex -->
# Projeto: time de futebol de robôs VSSS autônomo

Trabalho final da disciplina de Visão Computacional (Ciência da Computação, UFT). A equipe está construindo robôs da categoria IEEE Very Small Size Soccer (VSSS) que jogam sozinhos. Toda a decisão acontece no computador: a câmera filma o campo de cima, o PC acha a bola e os robôs, decide a jogada e manda a velocidade de cada roda por rádio, dezenas de vezes por segundo.

Este arquivo é a fonte de contexto do projeto. Leia inteiro antes de qualquer tarefa e siga a seção "Como trabalhar".

---

## 1. Estado atual (atualizado em 04/12/2026)

> Para quem chegou agora: rode "Como começar", leia a tabela de fases e a seção 12 (o que a equipe ainda precisa responder). Os comandos de cada ferramenta estão no `README.md`.

### Resumo
- **Mecânica:** chassi impresso em 3D (revisão 2, 72 × 72 × 58 mm), rodas impressas com o-ring como pneu e chave liga/desliga montadas. Tampa e eletrônica ainda em montagem. **Os robôs ainda não andam**
- **Eletrônica:** peças definidas (seção 2), montagem em andamento. Pinagem do TB6612FNG confirmada em 02/12/2026. **Firmware escrito (`firmware/`), mas não compilado para a placa e nunca testado em robô** (seção 7)
- **Software:** Fases 0 e 1 concluídas; código das Fases 2 e 3 e estratégia inicial da Fase 6 têm testes automatizados. A visão (Fases 2 e 3) foi testada só com imagens e vídeos sintéticos: **ainda não rodou com a câmera Intelbras no campo real**. A estratégia foi validada no simulador, sem validação com robôs físicos. O atuador serial (`--fonte camera --atuador serial`) e a troca de estado do jogo na câmera estão no código e têm testes, mas **nunca rodaram com robô real**. A suíte tinha 438 testes passando em 03/12/2026 (Windows); a etapa de 04/12/2026 acrescentou testes novos e **o total precisa ser reconferido com `pytest` e anotado aqui**
- **Apresentação:** 2 × 2 (goleiro + 1 jogador de linha por time). A data registrada era 29/11/2026, que já passou: **confirmar a data atual** (seção 12). O jogo autônomo completo no campo real ainda precisa de bancada do firmware, etiquetas e aceite da visão. Veja "Próximos passos"

### Como começar (Windows, PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe main.py --fonte sim --atuador sim
```
Os testes não precisam de câmera nem de robô: usam imagens e vídeos sintéticos e o simulador sem janela.

### Andamento por fase (critérios de aceite na seção 10)
| Fase | Situação | O que existe | O que falta |
|---|---|---|---|
| 0. Estrutura | **Concluída** | Pastas, `vss/modelos.py`, `vss/geometria.py`, `vss/configuracao.py`, `config/*.yaml`, interfaces `Fonte` e `Atuador`, `main.py` com `--fonte` e `--atuador` | Nada |
| 1. Simulador + controle | **Concluída** (aceite no simulador) | `simulador/fisica.py`, `desenho.py`, `sessao.py`; `vss/controle/cinematica.py`, `ir_para_pose.py`; `ferramentas/teste_controle.py` | Ganhos e velocidade da roda são estimativas: reajustar na Fase 5 |
| 2. Visão da bola | **Código pronto, falta o aceite no campo** | Captura em thread, calibração (homografia + HSV), detector, Kalman, overlay, `FonteCamera`, `FonteVideo`; ferramentas `sondar_camera`, `gravar_video`, `medir_bola` | Ligar a Intelbras, calibrar no campo, rodar `medir_bola` (erro < 1,5 cm, ≥ 60 fps) |
| 3. Robôs na visão | **Código pronto, falta etiqueta e aceite** | `vss/visao/detector_robos.py` (pose, ID, adversários, faixas emendadas), rastreamento, filtro de bola falsa no chassi laranja, `medir_robos` | Escolher as cores, escrever no `robos.yaml`, imprimir, calibrar, rodar `medir_robos` |
| 4. Firmware e rádio | **Código escrito; falta bancada** | `firmware/base/base.ino`, `firmware/robo/robo.ino` + `protocolo_robo.h` (testado no PC contra `montar_pacote`), `AtuadorSerial` ligado ao `main.py`, `ferramentas/teste_motores.py` | Preencher canal, ID e limite de PWM (seção 12), compilar com o core 3.x, validar sentido dos motores, timeout de 100 ms e latência com robô real |
| 5. Malha fechada real | Não iniciada | Controle e ferramenta de clique prontos para o simulador | Depende de 2, 3 e 4. Medir `velocidade_max_roda_cm_s`, zona morta e sentido dos motores |
| 6. Goleiro + atacante | **Estratégia implementada e aceita no simulador; campo real pendente** | Goleiro acompanha y previsto, intercepta chute reto e busca a bola parada na própria área; atacante contorna a bola, conduz ao gol, joga nas paredes e cantos; trava do atacante corrigida em 03/12/2026; estados JOGANDO/PARADO no simulador | Ajustar e validar com robôs reais quando as Fases 4 e 5 permitirem |
| 7. Papéis e bolas paradas | Não iniciada | Tipos `FaseJogo` e `BolaParada` em `modelos.py`; `vss/jogo.py` só troca PARADO ↔ JOGANDO (câmera e vídeo: `p`, `j` + Enter; simulador: `j`/`p`) | Máquina completa com POSICIONANDO, posicionamentos, restrições de área |
| 8. Métricas | Não iniciada | `medir_bola` e `medir_robos` já salvam CSV em `medicoes/` | `ferramentas/metricas.py` a partir de vídeo gravado |

### Próximos passos sugeridos
1. **Aceite da visão no campo** (Fases 2 e 3) assim que a câmera estiver montada, na ordem do README, seção "Visão no campo"
2. **Bancada da Fase 4**: preencher canal, ID e limite de PWM nos `.ino` (seção 7.3), gravar base e robô, rodar `ferramentas/teste_motores.py` com o robô suspenso e medir o timeout de 100 ms
3. **Fase 5 e estratégia no campo** com o primeiro robô montado: `ferramentas/teste_controle.py` hoje só funciona no simulador e precisa ganhar o modo câmera + serial

### Números já medidos (para o relatório)
- Visão da bola, quadro sintético, neste notebook: 1,0 ms (640 × 480), 2,9 ms (1280 × 720), 7,0 ms (1920 × 1080) por quadro
- Visão com 5 robôs e bola em 1280 × 720: ~9 ms por quadro. Em vídeo sintético: 4 IDs certos em 240 de 240 quadros, bola certa em 240 de 240, nenhum candidato falso com lateral laranja de robô na borda
- Precisão em quadro sintético: robô < 0,3 cm e < 1,5° em qualquer ângulo; bola < 0,2 cm (< 0,4 cm depois de compressão MJPG)
- Captura em thread com câmera virtual a 60 fps: nenhum quadro perdido; o quadro tem 0,8 ms de idade quando a visão o pega
- Controle no simulador: 7 trajetos × 4 cenários (até 0,5 cm de ruído e 4 quadros de atraso) chegam em < 3 s, com erro final < 2 cm e sem oscilar
- **Faltam os números reais** (campo e câmera): erro em cm nas marcas, erro de ângulo, fps e latência reais

### Decisões já tomadas (não reabrir sem motivo)
- Lado de ataque por rotação de 180°, não por reflexo: os comandos de roda não mudam (seção 4.1)
- Calibração por até 10 pontos na base das paredes, porque os cantos ficam escondidos pelos triângulos (seção 5.2)
- Layout da etiqueta confirmado (seção 5.4). **As cores ainda não: não preencher por conta própria**
- Resolução recomendada 1280 × 720: em 1080p a visão com robôs passa de 16,7 ms
- Janela de debug a 30 Hz com `cv2.pollKey()`: no Windows `cv2.waitKey(1)` trava ~15,6 ms (seção 5.1)
- Clicar para mandar o robô a um ponto só existe em ferramenta de bancada (`ferramentas/teste_controle.py`), nunca no `main.py`
- `--atuador serial` só vale com `--fonte camera` (com simulador ou vídeo moveria robô real a partir de dados falsos). Porta e baud vêm de `serial` no `geral.yaml`; com `porta: null` o `main.py` recusa iniciar
- Na câmera, o jogo começa em PARADO. Iniciar exige duas etapas, `j` (arma) e Enter (confirma em até 3 s), só depois da autorização do juiz; `p` para na hora. As teclas só trocam estado, nunca movimento
- O simulador manual antigo continua em `simulador/game.py` (com `config.py`, `campo.py`, `bola.py`, `robo.py`, `colisoes.py`) só para comparação, roda com `python -m simulador.game`. `docs/original/game_original.py` não se mexe

### Simulador manual antigo (registro)
Problemas do simulador recebido, todos resolvidos no simulador novo da Fase 1: tudo em pixel e por quadro; campo fora de escala (820 × 520 px, proporção 1,58 contra 1,15) sem triângulos dos cantos nem arco da área; a bola quicava na boca do gol (`margem = 40 + raio` nas 4 paredes), então gol era impossível; robô circular, modelo "girar + andar" pelo teclado, ângulo em graus no sentido horário; chute com espaço e bola saindo pela normal mesmo com o robô de lado; o contato sobrescrevia a velocidade da bola (fator 1,4: todo toque virava um mini-chute); sem placar, sem gol, um robô só.

---

## 2. Hardware (definido pela equipe)

**Por robô (4 robôs: 3 em campo + 1 reserva):**
- Microcontrolador: ESP32-C3 SuperMini, rádio ESP-NOW
- Driver: TB6612FNG (motor A = esquerdo, motor B = direito, PWM + 2 pinos de direção cada)
- Motores: N20 6 V sem encoder. **Robôs 1 e 2 (defesa): 500 rpm. Robôs 3 e 4 (ataque e reserva): 1000 rpm.** Os dois motores de um mesmo robô são iguais
- Limite de PWM no firmware: ~80% (motor de 6 V em bateria de 7,4 V). Nos robôs de 1000 rpm, limite normal de ~50% para andarem igual aos de 500 rpm; o atacante pode passar disso na corrida até a bola
- Bateria LiPo 2S 7,4 V (~300 mAh), step-down MP1482 para 5 V no ESP32
- Rodas Ø 34 mm (confirmado com paquímetro em 02/12/2026), distância entre rodas 6,4 cm (3,2 cm do centro de cada roda ao centro do robô, medido pelo operador em 02/12/2026), tração diferencial, dois apoios deslizantes
- Ligação do TB6612: VCC e STBY no 3V3 do ESP32 (STBY não usa GPIO). GPIOs confirmados pelo operador em 02/12/2026: PWMA = 0, AIN1 = 1, AIN2 = 3, PWMB = 4, BIN1 = 5, BIN2 = 6
- Sem encoder e sem chutador
- Etiqueta de topo 80 × 80 mm presa com velcro (layout na seção 5.4)

**Base:** 1 ESP32-C3 SuperMini ligado na USB do notebook. Recebe comandos pela serial e repassa por ESP-NOW para os robôs.

**Câmera:** USB, alvo de 60 fps, a ≥ 2 m de altura sobre o meio de campo. Modelo: **Intelbras WCI 1080p** (60 fps pela ficha; a variante "Lite" é 30 fps, confirmar qual é). Lojas informam 70,6° de ângulo: se for diagonal, a 2 m cobre ≈ 2,47 × 1,39 m e o lado de 135 cm do campo cabe com pouca folga. Preferir ≈ 2,3 m.

**Computador:** um notebook com **Windows** e Python 3.12.5 (regra: um único computador por equipe).

**Atenção, chassi laranja:** o chassi e as rodas foram impressos em PLA laranja, a mesma cor da bola. De cima a etiqueta cobre o topo, mas com lente grande angular as laterais dos robôs perto das bordas da imagem aparecem e geram falsos positivos de bola. A visão precisa tratar isso (seção 5.3). A equipe também deve cobrir as laterais com fita/tinta preta fosca ou imprimir os próximos em outra cor.

---

## 3. Regras que afetam o software

Fonte: Regras IEEE VSSS Série B 2021 (em `docs/`). O documento de construção da equipe cita a Série A 2023. Em caso de dúvida, pergunte qual vale.

**Campo e bola**
- Área de jogo 150 × 130 cm, preta fosca, paredes de 5 cm de altura × 2,5 de espessura. Série B 2021: topo das paredes preto e **face interna branca** (o projeto de construção diz que o texto da Série A 2023 pede preta: confirmar). Com a grande angular a face interna aparece nas bordas da imagem
- Gol: 40 de largura × 10 de profundidade, **fora** dos 150 cm, sem trave
- Área do gol: retângulo 70 × 15 na frente do gol + arco de 20 (na linha da área) × 5 (para fora)
- Círculo central r = 20. Triângulos 7 × 7 nos 4 cantos
- Cruzes de bola livre: 37,5 da linha do gol e 25 da parede lateral; círculos de bola livre a ±20 da cruz na horizontal
- Cruz de tiro livre/pênalti: no centro vertical, a 37,5 da linha do gol
- Bola laranja, Ø 42,7 mm, 46 g
- Gol vale quando a bola cruza a linha do gol **inteira**

**Robôs**
- Até 3 por time; o robô dentro da própria área é o goleiro (papel dinâmico). **Na apresentação: 2 × 2**, cada time com 1 goleiro e 1 jogador de linha
- Topo: cor do time (azul ou amarelo, **muda a cada partida**, então tem que ser configurável sem mexer em código), no máximo mais 2 cores além de preto e da cor do time, **proibido laranja, branco e cinza**, e nada da cor do time adversário. A região da cor do time precisa conter um quadrado de 3,5 cm ou um círculo de 4 cm
- Nenhum robô além do goleiro pode cobrir mais de 30% da bola

**Controle**
- **Proibido controlar robô por teclado ou joystick durante o jogo.** O PC só manda comandos gerados de forma autônoma
- O operador pode mandar comandos de estado (parar, posicionar, iniciar) só com autorização do juiz. No software isso vira troca de estado de jogo, nunca comando de movimento manual

**Faltas e bolas paradas que a estratégia precisa respeitar**
- Mais de 1 robô na própria área com a bola na área → pênalti contra. Na defesa, o robô só conta como dentro da área se **mais de 50%** dele estiver dentro
- Mais de 1 robô na área adversária participando da jogada → tiro de meta contra. No ataque, basta **qualquer parte** do robô dentro da área
- Goleiro com a bola sem disputa: tem que tirar da área em até 10 s
- Reter a bola (nenhum outro robô consegue mover) → falta
- Bolas paradas: início/reinício, tiro livre, pênalti, tiro de meta, bola livre (impasse de 10 s fora das áreas). Mover antes do apito = saída falsa
- Os times trocam de lado no intervalo, então o lado de ataque é configurável
- Partida: 2 tempos de 5 min, intervalo de 10. Empurrar o adversário é permitido se a bola estiver entre os dois. No pênalti, um lado do goleiro tem que encostar na linha do gol

---

## 4. Arquitetura alvo

Itens marcados com **(a fazer)** ainda não existem; todo o resto já está no repositório.

```
projeto/
├── CLAUDE.md
├── README.md
├── requirements.txt
├── main.py                  # --fonte sim|camera|video --atuador sim|serial|nenhum
├── config/
│   ├── geral.yaml           # cor do time, lado de ataque, porta serial, fps
│   ├── robos.yaml           # por robô: id, rpm, limite PWM, ganhos, inversão de motor, offset de ângulo
│   └── calibracao.json      # homografia + faixas HSV (gerado por vss.visao.calibrar; ainda não gerado)
├── docs/                    # regras, projeto de construção, artigo de referência
├── vss/
│   ├── modelos.py           # dataclasses do estado do mundo e comandos
│   ├── geometria.py         # normalizar ângulo, espelhar lado, distâncias, campo oficial
│   ├── configuracao.py      # leitura e validação dos YAML
│   ├── jogo.py              # troca PARADO/JOGANDO por tecla (pronta); máquina completa com POSICIONANDO: a fazer, Fase 7
│   ├── fontes/
│   │   ├── base.py          # interface Fonte
│   │   ├── visao.py         # base comum de câmera e vídeo (visão + overlay)
│   │   ├── camera.py        # FonteCamera (captura + visão)
│   │   ├── video.py         # FonteVideo (arquivo gravado, para desenvolver sem campo)
│   │   └── simulador.py     # FonteSimulador
│   ├── visao/
│   │   ├── captura.py       # thread que guarda só o último frame
│   │   ├── calibracao.py    # homografia, máscara do campo, faixas HSV, JSON
│   │   ├── calibrar.py      # ferramenta: pontos do campo + trackbars HSV
│   │   ├── processador.py   # quadro -> robôs + bola -> rastreamento
│   │   ├── segmentacao.py   # máscaras HSV + morfologia
│   │   ├── detector.py      # bola
│   │   ├── detector_robos.py # robôs aliados (pose + id), adversários
│   │   ├── rastreador.py    # Kalman da bola, suavização dos robôs
│   │   └── overlay.py       # desenho de debug
│   ├── controle/
│   │   ├── cinematica.py    # (v, w) <-> (vE, vD), saturação
│   │   └── ir_para_pose.py  # controlador de posição e ângulo
│   ├── estrategia/
│   │   ├── dupla.py         # papéis fixos e de quem é a bola (Fase 6)
│   │   ├── conducao.py      # direção do empurrão, contorno, giro no canto, destravar (Fase 6)
│   │   ├── goleiro.py       # defesa e retirada da bola da área (Fase 6)
│   │   ├── atacante.py      # posicionamento e condução (Fase 6)
│   │   ├── papeis.py        # atribuição dinâmica (a fazer, Fase 7)
│   │   ├── zagueiro.py      # (a fazer, Fase 7)
│   │   └── bola_parada.py   # posicionamento automático (a fazer, Fase 7)
│   └── atuadores/
│       ├── base.py          # interface Atuador
│       ├── serial_base.py   # AtuadorSerial (protocolo da seção 7); só com --fonte camera
│       ├── nenhum.py        # descarta os comandos (visão sem robô)
│       └── simulador.py     # AtuadorSimulador
├── simulador/               # fisica.py (cm), desenho.py, sessao.py (usada pelo main.py); game.py etc. = simulador manual antigo
├── firmware/                # Fase 4: escrito, falta compilar na placa e bancada
│   ├── robo/robo.ino        # motores, ESP-NOW, timeout de 100 ms; constantes TODO no topo
│   ├── robo/protocolo_robo.h # lógica pura (pacote, duty, timeout), testada no PC
│   ├── base/base.ino        # USB serial -> ESP-NOW broadcast
│   └── testes/protocolo_cli.cpp # só para o pytest compilar no PC; não vai para a placa
├── ferramentas/
│   ├── teste_motores.py     # sequências fixas, sem visão, para validar firmware (pronto; sem --executar só mostra)
│   ├── teste_controle.py    # clique no simulador e o robô vai até o ponto (aceite da Fase 1)
│   ├── sondar_camera.py     # lista câmeras e mede o fps real de cada modo
│   ├── gravar_video.py      # .avi MJPG + .csv com o instante de cada quadro
│   ├── medir_bola.py        # erro da bola nas marcas pintadas (aceite da Fase 2)
│   ├── medir_robos.py       # ângulo, troca de ID e bola falsa na borda (aceite da Fase 3)
│   └── metricas.py          # fps, latência, erro de posição, taxa de detecção (a fazer, Fase 8)
├── medicoes/                # CSVs de medir_bola e medir_robos (criada na primeira medição)
├── gravacoes/               # vídeos de gravar_video (fora do git)
└── tests/                   # pytest (438 em 03/12/2026, mais os desta etapa; reexecutar para o total)
```

**Princípio central:** a estratégia recebe um `EstadoMundo` em cm e devolve comandos de roda. Ela não sabe se o estado veio da câmera, de um vídeo ou do simulador, nem se o comando vai para o rádio ou para o pygame. O mesmo código roda nos três modos.

### 4.1 Convenções
- Unidades internas: cm, rad, segundos. Conversão para pixel só na visão e no desenho
- Sistema do campo: origem no centro, **x positivo na direção do gol adversário** (+75), y positivo para cima (+65). Ângulo anti-horário a partir de +x, normalizado em (-π, π]
- A imagem tem y para baixo: isso fica resolvido dentro da homografia, nunca espalhado pelo código
- Lado de ataque: uma flag `atacando_para_direita` em `geral.yaml` (direita da imagem da câmera). Quando é `false`, o estado é girado 180° em torno do centro uma vez (`geometria.para_referencia_do_time`); a estratégia sempre pensa como se atacasse para +x. A rotação (e não um reflexo) preserva frente e esquerda/direita do robô, então os comandos de roda voltam sem conversão nenhuma
- Comandos de roda normalizados em [-1, 1]. A conversão para PWM e os limites por robô ficam na calibração do robô

### 4.2 Modelos (implementados em `vss/modelos.py`)
```python
class CorTime(Enum): AZUL, AMARELO
class FaseJogo(Enum): PARADO, POSICIONANDO, JOGANDO
class BolaParada(Enum): INICIO, TIRO_LIVRE, PENALTI, TIRO_DE_META, BOLA_LIVRE

@dataclass(frozen=True)
class EstadoJogo:
    fase: FaseJogo = PARADO; bola_parada: BolaParada | None; nossa_posse: bool | None

@dataclass
class EstadoBola:
    x: float; y: float; vx: float; vy: float
    visivel: bool; t: float

@dataclass
class EstadoRobo:
    id: int; x: float; y: float; theta: float
    vx: float; vy: float; w: float
    visivel: bool

@dataclass
class EstadoMundo:
    t: float
    bola: EstadoBola
    aliados: dict[int, EstadoRobo]
    adversarios: list[EstadoRobo]   # sem theta confiável
    estado_jogo: EstadoJogo

@dataclass
class ComandoRoda:
    id: int; v_esq: float; v_dir: float   # [-1, 1]; fora disso ou NaN levanta ValueError
```

---

## 5. Visão computacional (núcleo da disciplina)

Visão clássica com OpenCV. **Não usar deep learning:** o ambiente é controlado (fundo preto, bola laranja, etiquetas coloridas) e a segmentação por cor roda a 60+ fps com latência baixa. **Não usar ArUco:** o padrão tem branco, que é proibido no topo do robô.

### 5.1 Captura
- `cv2.VideoCapture` com FOURCC MJPG (muitas webcams só dão 60 fps assim)
- Resolução: a maior que mantiver 60 fps. Referência: em 640 px de largura cobrindo ~180 cm dá ~3,5 px/cm, e um quadrado de 30 mm vira ~10 × 10 px. Funciona, mas é apertado; 1280 × 720 a 60 fps é melhor se a câmera der
- Desligar exposição automática, balanço de branco e foco automático. Isso varia por backend (V4L2 no Linux, DirectShow/MSMF no Windows): implementar em modo "melhor esforço" e logar quais propriedades a câmera aceitou
- Captura numa thread separada que guarda só o último frame, para não acumular buffer e latência
- Medir e mostrar fps de captura e de processamento
- **Windows:** `cv2.waitKey(1)` bloqueia ~15,6 ms (resolução do timer) e sozinho limita o loop a 60 fps. Na janela do jogo usar `cv2.pollKey()`, e atualizar a janela de debug a no máximo 30 Hz (repintar 1280 × 720 custa ~6 ms)
- Medido em 28/11/2026 no notebook, com quadro sintético: visão da bola 1,0 ms em 640 × 480, 2,9 ms em 1280 × 720, 7,0 ms em 1920 × 1080

### 5.2 Calibração (ferramenta `vss/visao/calibrar.py`)
1. **Campo:** os 4 cantos da área de jogo ficam escondidos pelos triângulos de 7 cm, então o usuário clica em até 10 pontos físicos na base das paredes (`PONTOS_REFERENCIA` em `vss/visao/calibracao.py`): pontas dos triângulos nas paredes de cima e de baixo (±68, ±65), linha central nas paredes (0, ±65) e cantos das bocas dos gols (±75, ±20). Pode pular pontos; com 4 usa `cv2.getPerspectiveTransform`, com mais usa `cv2.findHomography` por mínimos quadrados e mostra o erro de reprojeção de cada ponto. Gera também a máscara do polígono do campo (incluindo os gols). Salva em `config/calibracao.json`. As marcas pintadas (centro, cruzes, círculos) ficam de fora da calibração para medir o erro de forma independente (`ferramentas/medir_bola.py`)
2. **Cores:** trackbars HSV com preview da máscara ao vivo, uma faixa por cor: laranja (bola), azul, amarelo, e as cores de ID. Cuidado com o wrap do Hue no vermelho/laranja. Salvar e carregar do JSON. A calibração vai ser refeita no local da apresentação
3. **Opcional:** correção de distorção da lente com tabuleiro de xadrez (`cv2.calibrateCamera`), se a lente grande angular curvar as linhas do campo

**Paralaxe:** a homografia vale para o plano do chão. O topo do robô está a ~7,5 cm de altura, então longe do centro da imagem a posição do robô sai deslocada para fora. Correção simples, com `c` = ponto do chão logo abaixo da câmera e `H` = altura da câmera:

```
p_corrigido = c + (p - c) * (H - h) / H      # h = altura da etiqueta (~7,5 cm)
```

Na bola usar h = 4,27 / 2. Implementar primeiro sem a correção, medir o erro, depois aplicar.

**Implementado:** `geometria.corrigir_paralaxe`, ligada por `visao.corrigir_paralaxe` em `geral.yaml` (desligada por padrão; precisa de `camera.altura_montagem_cm`). O ponto abaixo da câmera é aproximado pelo centro da imagem. A altura da etiqueta em `robos.yaml` é 5,7 cm (medida pelo operador em 02/12/2026, topo sem rodas), não 7,5.

### 5.3 Bola
1. Máscara laranja dentro do polígono do campo → abertura/fechamento morfológico → `findContours`
2. Filtrar candidatos por área compatível com Ø 4,27 cm (calcular a área esperada em px a partir da escala) e por circularidade (> ~0,6)
3. **Descartar candidatos dentro da pegada dos robôs já detectados** (raio ~5 cm do centro), por causa do chassi laranja
4. Entre os que sobrarem, escolher o mais próximo da previsão do Kalman
5. Centroide por `cv2.moments`, transformar para cm com `cv2.perspectiveTransform` (transformar só os pontos, não o frame inteiro, a menos que o `warpPerspective` caiba no orçamento de tempo)

### 5.4 Robôs
**Layout da etiqueta 80 × 80 mm (confirmado pela equipe em 28/11/2026; as cores ainda não):**
- Metade de trás: faixa da cor do time (80 × ~35 mm, cabe o quadrado de 3,5 cm exigido)
- Metade da frente: dois quadrados de 30 × 30 mm lado a lado com cores de ID
- Fundo preto fosco
- Cores de ID candidatas: verde, rosa/magenta, ciano, roxo. Nada de laranja, branco, cinza, azul ou amarelo
- ID pela combinação ordenada (cor esquerda, cor direita) em relação à frente do robô. Exemplo: robô 1 = verde+verde, robô 2 = rosa+rosa, robô 3 = verde+rosa, robô 4 = rosa+verde. **Estas cores de exemplo não serão usadas** (decisão de 28/11/2026): a equipe escolhe as cores quando os robôs estiverem prontos e preenche o `robos.yaml`

**Detecção:**
1. Blobs da cor do time com área compatível com a faixa
2. Para cada blob, procurar blobs de ID num raio de ~6 cm
3. Centro do robô: ponto médio entre o centroide da faixa e o ponto médio dos quadrados de ID
4. Ângulo: vetor do centroide da faixa para o ponto médio dos quadrados de ID, mais um offset fino por robô em `robos.yaml`
5. ID pela combinação de cores (esquerda/direita definida pelo produto vetorial com a direção da frente)
6. Adversários: blobs da cor do outro time, só posição

**Como ficou implementado (Fase 3, `vss/visao/detector_robos.py`):**
- Os nomes das cores de ID vêm de `etiqueta: [esquerda, direita]` em `robos.yaml`; cada nome precisa de uma faixa HSV na calibração. Sem etiquetas, ou sem alguma faixa, a visão dos robôs fica desligada, o overlay mostra o motivo e a bola continua funcionando
- O HSV do quadro é calculado uma vez; as cores de ID são procuradas só em janelas em volta de cada faixa do time
- Dois quadrados da mesma cor emendados viram uma mancha dupla, separada ao longo do eixo maior
- Robôs encostados emendam as faixas do time. Uma mancha com ~2× ou ~3× a área esperada é dividida: com 2, testa o corte pelos dois eixos principais e fica com o que deixa cada metade com exatamente 2 quadrados de ID; com 3, usa k-means. **Recomendação para a etiqueta: borda preta de ≥ 5 mm em volta da faixa**
- A posição do adversário é o centroide da faixa dele, ~2 cm atrás do centro do robô
- Bola falsa: candidatos a menos de 5 cm do centro de qualquer robô (nosso, sem ID ou adversário) são descartados. Uma bola encostada na frente do robô fica a ~5,9 cm, então não é cortada
- Medido com quadro sintético 1280 × 720, 5 robôs e bola: ~9 ms por quadro (robôs ~6,4 ms). Em 1920 × 1080 passaria de 16 ms: **usar 1280 × 720**

### 5.5 Rastreamento
- Bola: `cv2.KalmanFilter` com modelo de velocidade constante (estado x, y, vx, vy). Mantém a predição por até ~0,3 s sem detecção, depois marca `visivel=False`
- Robôs: suavização exponencial da posição; ângulo suavizado com unwrap; velocidades por diferença finita filtrada
- Associar detecções por ID (aliados) e por vizinho mais próximo (adversários)
- **Implementado (`vss/visao/rastreador.py`):** Kalman com dt variável, reinicia se a medida pular mais de 30 cm (bola reposicionada pelo juiz). Robôs com suavização 0,6 na posição e no ângulo e 0,3 nas velocidades, perdidos depois de 0,3 s. Adversários associados até 20 cm, esquecidos depois de 0,5 s, com ids negativos

### 5.6 Debug e gravação
- Overlay com: polígono do campo, bola + vetor de velocidade, robôs com seta e ID, alvo de cada robô, papel, estado do jogo, fps e latência
- Teclas para alternar as máscaras de cada cor
- `ferramentas/gravar_video.py` e `FonteVideo` para gravar o campo real e desenvolver a visão offline
- **Implementado:** campo projetado, bola com seta, robôs com ID e seta, adversários, fps, latência e quadros perdidos; tecla `m` alterna entre imagem e máscaras (bola, time, IDs, adversário); clique mostra a posição em cm. **Falta** mostrar alvo, papel e estado do jogo (Fases 6 e 7). `gravar_video` salva um `.csv` com o instante de cada quadro, que a `FonteVideo` usa como relógio

### 5.7 Métricas para o relatório
Por ser trabalho de Visão Computacional, gerar números: fps, latência captura→comando, erro de posição em cm em pontos medidos no campo, erro de ângulo, taxa de detecção da bola e de cada robô, efeito da correção de paralaxe. `ferramentas/metricas.py` deve produzir isso a partir de vídeos gravados.

Por enquanto, `ferramentas/medir_bola.py` (erro nas 15 marcas pintadas, fps) e `ferramentas/medir_robos.py` (ângulo, troca de ID, bola falsa na borda, sugestão de offset) salvam CSVs em `medicoes/`. Os números sintéticos já medidos estão na seção 1.

---

## 6. Controle

### 6.1 Cinemática diferencial
```
v_esq = v - w * L / 2
v_dir = v + w * L / 2
```
`L` = distância entre as rodas (medir, por robô, em `robos.yaml`). Ao saturar, escalar os dois lados pela mesma razão para preservar a curva.

### 6.2 Ir até um ponto / uma pose
```
erro_ang = normalizar(atan2(dy, dx) - theta)
se |erro_ang| > π/2: andar de ré (robô simétrico) e corrigir erro_ang em π
v = Kv * distancia * cos(erro_ang)   (saturado, com desaceleração perto do alvo)
w = Kw * erro_ang
```
- Começar com controle P; adicionar D no ângulo se oscilar
- Zona morta do motor por robô (PWM mínimo que de fato gira a roda)
- Robôs de 500 e 1000 rpm têm ganhos e limites diferentes em `robos.yaml`
- Melhoria posterior: campo univetorial (univector field), muito usado no VSSS brasileiro, para chegar na bola já no ângulo certo e desviar de obstáculos
- **Implementado (Fase 1, `vss/controle/ir_para_pose.py`):** P em v e w, com histerese na escolha frente/ré (±20°), histerese na chegada (chega com 1,5 cm, só sai com 3 cm) e ganho angular que cai linearmente nos últimos 6 cm. Ganhos padrão kv = 3 (cm/s)/cm, kw = 6 (rad/s)/rad, v ≤ 70 cm/s, w ≤ 10 rad/s; por robô em `robos.yaml` (`ganho_v`, `ganho_w`). No simulador, com 0,3 a 0,5 cm de ruído e até 4 quadros de atraso, chega em todos os casos testados com erro < 2 cm, sem se afastar mais de 3 cm depois de chegar

---

## 7. Comunicação e firmware

**Fase 4: código escrito em 04/12/2026, não validado em hardware.** O protocolo e o `AtuadorSerial` têm testes no PC; os `.ino` não foram compilados para a placa (só checados no PC contra a lógica pura e headers falsos). Nada disto prova que o robô anda: falta a bancada. Valores que a equipe ainda precisa dar estão na seção 12 e no topo de cada `.ino`, como constantes `*_TODO = 0`; enquanto estiverem em zero a base não transmite e o robô não aciona os motores.

### 7.1 Protocolo PC → base (USB serial, 115200 baud)
```
[0xAA][0x55][seq][n] ( [id][v_esq int8][v_dir int8] ) × n [checksum XOR de seq até o último byte]
```
- Velocidades em -100..100 (% do limite do robô)
- Enviado na taxa da visão (~60 Hz), um pacote com todos os robôs
- **Implementado** em `vss/atuadores/serial_base.py`: `montar_pacote` e `AtuadorSerial`. A porta só abre em `abrir()`; a escrita tem `write_timeout` de 0,1 s (escrita travada vira erro, não congela o loop); ao encerrar a parada é enviada 3 vezes, porque o broadcast ESP-NOW não confirma recebimento (se todas se perderem, o timeout de 100 ms do robô cobre). O `main.py` manda pacotes mesmo em PARADO (zeros), o que mantém os robôs "vivos" e parados

### 7.2 Base (ESP32-C3)
- Lê a serial, valida cabeçalho e checksum, transmite o pacote inteiro por ESP-NOW em broadcast
- Canal Wi-Fi fixo, configurável
- **Implementado** em `firmware/base/base.ino`. `CANAL_ESPNOW_TODO = 0` mantém o rádio desligado até alguém definir o canal. Os avisos de erro saem por no máximo 1 por segundo, porque vão pela mesma USB que recebe os pacotes e o Python não lê essa saída: um aviso por pacote ruim poderia bloquear a base e estourar o timeout dos robôs

### 7.3 Robô (ESP32-C3)
- Recebe o broadcast e aplica só a entrada do seu ID (constante no topo do firmware)
- Converte % em PWM respeitando o limite do motor (80% ou 50%, configurável)
- **Timeout de 100 ms sem comando → para os motores**
- **Implementado** em `firmware/robo/robo.ino`, com a lógica pura em `protocolo_robo.h`. Só um pacote **válido e com o ID do robô** renova o timeout; pacote ruim ou sem o ID não renova. Constantes a preencher por robô: `ID_ROBO_TODO`, `CANAL_ESPNOW_TODO` (igual ao da base) e `LIMITE_PWM_PERCENT_TODO` (robos.yaml: `limite_pwm` × 100). Sem elas, motores desligados. Ajustes de bancada: `ZONA_MORTA_PERCENT` (0 = sem compensação), `INVERTER_ESQUERDO/DIREITO` (false) e `PWM_FREQ_HZ` (20 kHz é escolha inicial de engenharia, **não medida**). O `limite_pwm_corrida` do `robos.yaml` **não existe no protocolo**: o firmware nunca passa do limite normal. Callback de recepção no formato do core 3.x
- Constantes de pinos no topo do arquivo. **Pinos: a confirmar com a equipe. Não inventar; deixar como TODO e perguntar**
- Usar o core Arduino-ESP32 3.x e conferir a API atual do ESP-NOW (a assinatura dos callbacks mudou entre versões)

### 7.4 Ferramentas de bancada
- `ferramentas/teste_motores.py`: manda sequências fixas (frente, ré, giro no lugar, curva) para validar firmware e sentido dos motores, sem visão
- Teleoperação por teclado só como ferramenta de bancada em script separado, fora do jogo. **Nunca no `main.py`**

### 7.5 O que validar na bancada (riscos conhecidos, nada disto foi testado)
- Abrir a porta de um ESP32-C3 com USB nativo pode resetá-lo por DTR/RTS; ver se a base reinicia ao iniciar o `main.py` e se a porta COM some e volta
- Tempo real entre cortar os comandos (Ctrl+C, USB desconectada) e as rodas pararem; o aceite da Fase 4 pede ≤ 100 ms
- Sentido de cada motor (`teste_motores.py`), zona morta e frequência de PWM
- Perda de pacotes no broadcast e o canal Wi-Fi no local da apresentação (interferência)
- O firmware não confere o número de sequência: pacote repetido ou fora de ordem é aplicado como chegar
- Os pinos do TB6612 ficam flutuando por instantes ao ligar o ESP32; se os motores tremerem na partida, pensar em resistores de pull-down (hardware)

---

## 8. Estratégia

**Fase 6 implementada no simulador; Fase 7 ainda não iniciada.** Para a apresentação (2 × 2) bastam goleiro e atacante, com papéis fixos em `geral.yaml` (`time.papeis`; hoje robô 1 goleiro e robô 3 atacante, a confirmar).

### 8.1 Estado do jogo (`vss/jogo.py`)
Estados: `PARADO`, `POSICIONANDO(tipo)`, `JOGANDO`. Tipos de bola parada: início/reinício (ataque ou defesa), tiro livre, pênalti (cobrando ou defendendo), tiro de meta, bola livre. A máquina completa continua na Fase 7. Para testar a estratégia, o simulador aceita `j` para `JOGANDO` e `p` para `PARADO`. Na câmera e no vídeo (`vss/jogo.py`, `SeletorEstadoJogo`) o estado **começa em PARADO** e o início tem duas etapas: `j` arma, Enter confirma em até 3 s, só depois da autorização do juiz; `p` volta a PARADO na hora, sem confirmação. Sem a janela de overlay (`visao.mostrar_overlay: false`) não há teclas e o estado fica em PARADO. São trocas de estado, nunca comandos de movimento. Em `POSICIONANDO` e `PARADO`, todos os comandos são zero.

### 8.2 Papéis
- **Goleiro:** fica numa linha à frente do gol, acompanha o y previsto da bola, limitado à largura do gol; com a bola parada na própria área (mesmo longe dele), inicia a retirada após 1 s, ou 3 s se houver adversário disputando (limite da regra: 10 s)
- **Atacante:** dois estados. *Posicionar*: ir até `P = bola - k * unitario(gol_adversario - bola)`, atrás da bola. *Atacar*: quando perto de P e alinhado, avançar pela bola em direção ao gol. Nunca empurrar a bola estando entre ela e o gol adversário (evita gol contra)
- **Zagueiro:** fica entre a bola e o próprio gol, fora da área
- Atribuição dinâmica por distância/posição, com histerese para não trocar papel a cada frame

**Como ficou implementado (03/12/2026, `vss/estrategia/conducao.py`, usado por atacante e goleiro):**
- *Trava da primeira versão:* o ponto de desvio ficava na frente da bola; o robô chegava nele e mandava zero para sempre (40 de 40 partidas simuladas). Regra para não repetir: **nenhum alvo pode ser um ponto onde o robô "chega" sem mudar de fase** (o `IrParaPose` para a até 3 cm do alvo)
- *Contorno:* o alvo anda 60° adiante num círculo de 10 cm em volta da bola até o ponto de trás, pelo lado que não tem parede
- *Direção do empurrão:* a melhor entre 37 candidatas em que o robô cabe atrás da bola; bola na parede é levada ao longo dela. Direções que levam à boca do próprio gol, direto ou pela parede de fundo, são proibidas
- *Cantos:* sem bom empurrão, encosta na bola e gira. *Destravar:* robô parado 1 s recua; bola parada 2,5 s perto dele, gira
- *De quem é a bola (`dupla.py`):* do goleiro na própria área, e em volta dela quando o atacante só empurraria bem entrando na área. O goleiro só larga depois de a bola andar 8 cm (o ruído fazia os dois desistirem em turnos)
- *Limites:* os adversários do simulador não atacam; robôs não desviam uns dos outros; manobras de giro e ré não foram testadas em robô real. Os cantos do ataque ainda são lentos (bola parada por até ~14 s em 40 partidas, medido antes do último ajuste)

### 8.3 Restrições
- Só o goleiro entra na própria área
- No máximo 1 robô na área adversária
- Detector de travamento: robô comandado a andar mas parado por > 1 s → manobra de ré
- Evitar paredes perto dos triângulos dos cantos

---

## 9. Simulador (Fase 1, concluída)

Adaptar o código pygame atual para:
- Campo oficial em cm (150 × 130, gols 40 × 10 abertos, áreas, triângulos dos cantos), renderizado com escala configurável
- Robô quadrado de 7,5 cm, tração diferencial, recebendo `ComandoRoda` via `AtuadorSimulador`
- **Sem chute:** só empurrão
- Até 3 aliados + 3 adversários (adversários parados ou com comportamento simples)
- Detecção de gol (bola inteira além da linha) e placar
- Ruído e atraso configuráveis na "visão simulada" que alimenta `FonteSimulador`
- Opcional: renderizar um frame sintético de cima com as etiquetas coloridas, para testar o pipeline de visão sem câmera
- FIRASim/VSSReferee: não agora (pesado de instalar). Considerar depois se sobrar tempo

**Como ficou implementado (Fase 1):**
- `simulador/fisica.py`, sem pygame (testável): campo com o contorno interno das paredes, bocas dos gols e triângulos dos cantos; motor com atraso de 1ª ordem (`constante_tempo_motor_s`); bola com atrito exponencial e quique; robô x bola por impulso na normal da face que encosta (robô de massa infinita, restituição `restituicao_robo`): empurra pela frente, não lança a bola de lado; gol quando a bola passa inteira, placar, pausa de 1 s e bola ao centro
- Simplificações: robô x robô com círculos de 7,5 cm; robô x parede empurra os cantos de volta sem girar o robô
- Adversários: `parado` ou `goleiro` (segue o y da bola na frente do gol, usando o mesmo `IrParaPose`), configurados em `geral.yaml`
- Visão simulada: ruído gaussiano na posição e no ângulo e atraso em quadros (`geral.yaml`, seção `simulador`)
- Velocidade da roda com comando 1,0: medida (`velocidade_max_roda_cm_s` em `robos.yaml`) ou estimada por rpm × limite de PWM × 7,4 V / 6 V × π × Ø / 60 (robô 1 ≈ 88 cm/s, robô 3 ≈ 110 cm/s, sem carga). **Medir na Fase 5**
- Cliques no campo ficam numa fila da sessão, usada só por ferramentas de bancada; o `main.py` não lê cliques

---

## 10. Fases e critérios de aceite

Cada fase termina com um comando para rodar e um critério verificável.

| Fase | Entrega | Aceite | Situação (04/12/2026) |
|---|---|---|---|
| 0 | Reorganizar repo na estrutura alvo, mover o código atual para `simulador/`, `requirements.txt`, configs, dataclasses, `main.py` com `--fonte` e `--atuador` | `python main.py --fonte sim --atuador sim` abre o simulador sem erro; `pytest` passa | Concluída |
| 1 | Simulador adaptado (seção 9) + `cinematica.py` + `ir_para_pose.py` | Clicar na tela do simulador e o robô ir até o ponto sem oscilar | Concluída no simulador (`tests/test_ir_para_pose.py`, `ferramentas/teste_controle.py`) |
| 2 | Captura + calibração + bola | Posição da bola em cm na tela, erro < 1,5 cm em pontos medidos, ≥ 60 fps de processamento | Código pronto; falta o aceite com a câmera no campo |
| 3 | Robôs: pose + ID + rastreamento | IDs estáveis, erro de ângulo < 5°, robôs na borda sem gerar bola falsa | Código pronto; faltam as cores das etiquetas e o aceite no campo |
| 4 | Firmware robô + base + protocolo + `teste_motores.py` | Robô executa as sequências; para em ≤ 100 ms se a USB for desconectada | Código escrito; aceite na bancada pendente |
| 5 | Malha fechada real | Clicar no overlay e o robô real ir até o ponto | Não iniciada |
| 6 | Atacante + goleiro no simulador, depois no campo | Atacante faz gol no simulador sem gol contra; goleiro defende chutes retos | Estratégia e aceite automatizado no simulador concluídos; campo real pendente |
| 7 | 3 robôs, papéis dinâmicos, bolas paradas, restrições de área | Posicionamento automático de cada bola parada; regras da seção 8.3 respeitadas | Não iniciada; só a troca PARADO/JOGANDO existe (simulador, câmera e vídeo) |
| 8 | Métricas e refino | `metricas.py` gera os números da seção 5.7 a partir de vídeo gravado | Não iniciada |

Paralelismo possível na equipe: Fases 2–3 (visão) andam com a câmera mesmo sem robô pronto; Fase 4 anda com o robô na bancada; Fases 1 e 6 andam só no simulador.

---

## 11. Como trabalhar (regras para o Claude Code)

1. **Uma fase por vez.** Ao terminar, mostrar o que mudou, o comando para testar e o critério de aceite. Esperar o OK da equipe antes de seguir
2. **Não inventar dados de hardware ou calibração:** pinos, IDs, cores das etiquetas, resolução e modelo da câmera, distância entre rodas. Deixar em config com `TODO` e perguntar
3. Python 3.11+, `opencv-python`, `numpy`, `pyserial`, `pygame`, `pyyaml`, `pytest`. Nenhuma dependência de deep learning
4. Nomes em português, seguindo o código existente. Type hints e docstrings curtas
5. Testes `pytest` para o que é puro e fácil de quebrar: normalização de ângulo, espelhamento de lado, cinemática e saturação, homografia (pontos conhecidos), montagem e checksum do pacote serial, detecção em imagens sintéticas
6. Nada de controle manual de robô no `main.py` (regra da competição)
7. Toda conversão de unidade ou de sistema de coordenadas passa por `geometria.py` ou pela homografia, nunca espalhada pelo código
8. Logar o tempo de cada etapa do loop (captura, visão, estratégia, envio) e expor no overlay
9. Commits pequenos, um por fase ou subtarefa, com mensagem clara
10. Rodar `pytest` antes de cada commit. Os testes usam imagens e vídeos sintéticos e o simulador sem janela; não precisam de câmera nem de robô. Visão nova: testar com quadro sintético (`tests/conftest.py` tem calibração, bola e etiquetas sintéticas)
11. Ao terminar uma fase, atualizar a tabela da seção 1 e a coluna de situação da seção 10
12. No Windows, rodar tudo com `.\.venv\Scripts\python.exe` (ou com a venv ativada)

---

## 12. A confirmar com a equipe

Respostas recebidas em 28/11/2026. `[x]` = respondido. `[ ]` = em aberto, com o que ainda falta. A etiqueta diz quando a resposta passa a ser necessária.

**Respondido**
- [x] Sistema operacional do notebook: **Windows** (câmera por DirectShow/MSMF). Python **3.12.5**
- [x] Campo da apresentação: **oficial, 150 × 130 cm**
- [x] Robôs na apresentação: **2 contra 2**, cada time com 1 goleiro e 1 jogador de linha (sem zagueiro). O goleiro anda de lado na frente do gol seguindo a bola; o atacante conduz a bola até o gol adversário
- [x] Prazo de entrega: **29/11/2026** (um dia depois das respostas)
- [x] Rodas: Ø **3,4 cm** (paquímetro) e **6,4 cm** entre rodas, medidos pelo operador em 02/12/2026 (`robos.yaml`)
- [x] *[Fase 4]* Pinos do ESP32-C3 no TB6612FNG: PWMA = GPIO0, AIN1 = GPIO1, AIN2 = GPIO3, PWMB = GPIO4, BIN1 = GPIO5, BIN2 = GPIO6. VCC e STBY no 3V3. **Pinagem confirmada pelo operador em 02/12/2026.**

**Respondido em parte**
- [ ] *[Fase 2]* Câmera: **Intelbras WCI 1080p**. Pela ficha da Intelbras, 1080p a 60 fps; a variante "WCI 1080p Lite" é 30 fps. Lojas informam ângulo de 70,6° (não está na ficha oficial). Falta: confirmar que não é a Lite, medir o fps real em MJPG no notebook (1280 × 720 e 1920 × 1080), altura de montagem e se o campo inteiro (≈ 180 × 135 com paredes) cabe na imagem. Em 28/11/2026 a Intelbras **não estava conectada**: `ferramentas/sondar_camera.py` achou o índice 0 = "Integrated Camera" (YUY2, ~9 fps naquela luz) e o índice 1 = "OBS Virtual Camera" (NV12, câmera virtual). Ligada a Intelbras, o índice dela provavelmente muda: rodar o sondar de novo
- [ ] *[Fase 5]* Confirmar que o diâmetro de 3,4 cm já inclui o o-ring (pneu) e que os 6,4 cm são de centro a centro da banda de rodagem (é o `L` da cinemática)
- [ ] *[agora]* Prazo e avaliação: o que exatamente é apresentado e avaliado em 29/11 (jogo autônomo no campo real, demonstração da visão, relatório)? Peso da parte de visão?

**Em aberto**
- [ ] *[antes de validar a estratégia no 2 × 2 real]* Adversário: são os 4 robôs da equipe divididos em dois times (o software controla azul e amarelo ao mesmo tempo, com uma câmera só) ou outra equipe com sistema próprio?
- [ ] *[antes da configuração real do time]* Quais robôs jogam no nosso time. Hoje `geral.yaml` usa a sugestão: robô 1 (500 rpm) no gol e robô 3 (1000 rpm) na linha
- [ ] *[Fase 3]* Cores de ID das etiquetas (com 2 robôs por time bastam 2 combinações). **Layout confirmado em 28/11/2026**: faixa do time atrás, dois quadrados de 30 × 30 mm na frente, fundo preto (seção 5.4). As cores de exemplo (verde/rosa) foram descartadas: a equipe escolhe outras quando os robôs estiverem prontos e ela mesma escreve em `etiqueta` no `robos.yaml`. Depois: calibrar as cores e medir com `ferramentas/medir_robos.py`. Não preencher cores por conta própria
- [ ] *[Fase 2]* Cor da face interna das paredes: branca (texto e figura da Série B 2021) ou preta (texto da Série A 2023, segundo o projeto de construção)?
- [ ] *[agora]* Data da apresentação e da avaliação: a registrada (29/11/2026) já passou
- [ ] *[Fase 4, antes de gravar o firmware]* Canal Wi-Fi do ESP-NOW (1 a 13), o mesmo na base e nos robôs
- [ ] *[Fase 4, antes de gravar o firmware]* ID e limite de PWM de cada robô (hoje `robos.yaml`: robôs 1 e 2 com 0,80; robôs 3 e 4 com 0,50). E como o `limite_pwm_corrida` (0,80) dos robôs 3 e 4 deve chegar ao robô, já que o protocolo não tem campo para isso
- [ ] *[Fase 4]* Porta serial da base (por exemplo COM3) em `serial.porta` do `geral.yaml`. Hoje `null`, e o `main.py` recusa `--atuador serial` por isso
- [ ] *[Fase 4, bancada]* Sentido de cada motor, zona morta e frequência de PWM (o firmware usa 20 kHz como ponto de partida, não medido); depois copiar os valores para o `robos.yaml` e para os `.ino`
- [ ] *[Fase 4]* Versão do core Arduino-ESP32 instalada (o código assume 3.x) e se o firmware compila na placa
- [ ] *[Fase 7]* Versão das regras (Série B 2021 ou Série A 2023) e regras extras do professor para o 2 × 2
