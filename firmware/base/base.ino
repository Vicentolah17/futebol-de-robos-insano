#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

// A base usa USB CDC (Serial); estes pinos só serão usados se a ligação mudar
// para UART externa. Não atribuir GPIOs sem confirmação do operador.
constexpr int PIN_UART_RX_TODO = -1;
constexpr int PIN_UART_TX_TODO = -1;

// TODO: informar o canal comum da rede ESP-NOW (1 a 13). Tem que ser o MESMO de
// CANAL_ESPNOW_TODO em firmware/robo/robo.ino. Zero é sentinela e impede
// inicializar/transmitir até o canal ser confirmado (canal 0 usa o atual).
constexpr uint8_t CANAL_ESPNOW_TODO = 0;

constexpr uint32_t BAUD_SERIAL = 115200;
// Os avisos de erro saem pela MESMA USB que recebe os pacotes do PC, e o Python não
// lê essa saída. Se a base imprimisse a cada pacote ruim (até 60 por segundo), a
// escrita poderia bloquear o loop e passar do timeout de 100 ms dos robôs.
// Por isso há no máximo um aviso por intervalo; o total de descartes vai junto.
constexpr uint32_t INTERVALO_AVISO_MS = 1000;
constexpr size_t TAM_MAX_ESPNOW = 250;  // compatível com ESP-NOW v1.0.
constexpr size_t TAM_CABECALHO = 4;     // AA 55 seq n.
constexpr size_t TAM_ITEM_ROBO = 3;     // id, velocidade esquerda, direita.
constexpr size_t MAX_ROBOS_PACOTE = (TAM_MAX_ESPNOW - TAM_CABECALHO - 1) / TAM_ITEM_ROBO;

constexpr uint8_t BYTE_CABECALHO_1 = 0xAA;
constexpr uint8_t BYTE_CABECALHO_2 = 0x55;
const uint8_t MAC_BROADCAST[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

uint8_t pacote[TAM_MAX_ESPNOW];
size_t bytes_pacote = 0;
size_t tamanho_esperado = 0;
bool radio_pronto = false;
uint32_t problemas_total = 0;
uint32_t ultimo_aviso_ms = 0;

void avisar_problema(const char* motivo) {
  ++problemas_total;
  const uint32_t agora = millis();
  if (agora - ultimo_aviso_ms >= INTERVALO_AVISO_MS) {
    ultimo_aviso_ms = agora;
    Serial.printf("%s (problemas desde o inicio: %lu)\n", motivo,
                  static_cast<unsigned long>(problemas_total));
  }
}

void reiniciar_parser() {
  bytes_pacote = 0;
  tamanho_esperado = 0;
}

bool checksum_valido(size_t tamanho) {
  uint8_t checksum = 0;
  // XOR de seq até o último byte do payload; cabeçalho e checksum ficam fora.
  for (size_t i = 2; i < tamanho - 1; ++i) {
    checksum ^= pacote[i];
  }
  return checksum == pacote[tamanho - 1];
}

bool payload_valido(size_t tamanho) {
  const uint8_t quantidade = pacote[3];
  if (tamanho != TAM_CABECALHO + quantidade * TAM_ITEM_ROBO + 1) {
    return false;
  }

  bool ids_vistos[256] = {};
  for (size_t i = 0; i < quantidade; ++i) {
    const size_t inicio = TAM_CABECALHO + i * TAM_ITEM_ROBO;
    const uint8_t id = pacote[inicio];
    const int8_t esquerda = static_cast<int8_t>(pacote[inicio + 1]);
    const int8_t direita = static_cast<int8_t>(pacote[inicio + 2]);
    if (ids_vistos[id] || esquerda < -100 || esquerda > 100 || direita < -100 || direita > 100) {
      return false;
    }
    ids_vistos[id] = true;
  }
  return checksum_valido(tamanho);
}

void repassar_pacote(size_t tamanho) {
  if (!payload_valido(tamanho)) {
    avisar_problema("Pacote serial invalido (contagem, IDs, velocidades ou checksum). Descartado.");
    return;
  }

  const esp_err_t resultado = esp_now_send(MAC_BROADCAST, pacote, tamanho);
  if (resultado != ESP_OK) {
    avisar_problema("Falha ao enfileirar pacote ESP-NOW.");
  }
}

void processar_byte(uint8_t byte_recebido) {
  if (bytes_pacote == 0) {
    if (byte_recebido == BYTE_CABECALHO_1) {
      pacote[bytes_pacote++] = byte_recebido;
    }
    return;
  }

  if (bytes_pacote == 1) {
    if (byte_recebido == BYTE_CABECALHO_2) {
      pacote[bytes_pacote++] = byte_recebido;
    } else if (byte_recebido != BYTE_CABECALHO_1) {
      reiniciar_parser();
    }
    // Se chegar outro 0xAA, ele passa a ser o primeiro byte do cabeçalho.
    if (byte_recebido == BYTE_CABECALHO_1) {
      pacote[0] = BYTE_CABECALHO_1;
      bytes_pacote = 1;
    }
    return;
  }

  if (bytes_pacote >= TAM_MAX_ESPNOW) {
    reiniciar_parser();
    return;
  }
  pacote[bytes_pacote++] = byte_recebido;

  if (bytes_pacote == TAM_CABECALHO) {
    const size_t quantidade = pacote[3];
    if (quantidade > MAX_ROBOS_PACOTE) {
      avisar_problema("Pacote serial excede o limite de tamanho ESP-NOW. Descartado.");
      reiniciar_parser();
      return;
    }
    tamanho_esperado = TAM_CABECALHO + quantidade * TAM_ITEM_ROBO + 1;
  }

  if (tamanho_esperado != 0 && bytes_pacote == tamanho_esperado) {
    repassar_pacote(bytes_pacote);
    reiniciar_parser();
  }
}

void setup() {
  Serial.begin(BAUD_SERIAL);
  delay(100);

  if (CANAL_ESPNOW_TODO == 0) {
    Serial.println("ESP-NOW desativado: defina CANAL_ESPNOW_TODO apos confirmar o canal.");
    return;
  }

  WiFi.mode(WIFI_STA);
  if (esp_wifi_set_channel(CANAL_ESPNOW_TODO, WIFI_SECOND_CHAN_NONE) != ESP_OK) {
    Serial.println("Falha ao configurar o canal ESP-NOW.");
    return;
  }
  if (esp_now_init() != ESP_OK) {
    Serial.println("Falha ao inicializar ESP-NOW.");
    return;
  }

  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, MAC_BROADCAST, sizeof(MAC_BROADCAST));
  peer.channel = CANAL_ESPNOW_TODO;
  peer.ifidx = WIFI_IF_STA;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) != ESP_OK) {
    Serial.println("Falha ao adicionar peer broadcast ESP-NOW.");
    return;
  }

  radio_pronto = true;
  Serial.println("Base pronta: validando e repassando pacotes seriais por broadcast ESP-NOW.");
}

void loop() {
  if (!radio_pronto) {
    delay(100);
    return;
  }

  while (Serial.available() > 0) {
    processar_byte(static_cast<uint8_t>(Serial.read()));
  }
}
