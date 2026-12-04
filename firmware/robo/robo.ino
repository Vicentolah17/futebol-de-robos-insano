// Firmware do robô VSSS: ESP32-C3 SuperMini + TB6612FNG.
//
// Recebe por ESP-NOW (broadcast) o pacote da base, aplica só a entrada do seu
// ID e PARA os motores se passarem 100 ms sem comando válido para ele.
// Protocolo: CLAUDE.md seção 7.1 e vss/atuadores/serial_base.py.
//
// Requer o core Arduino-ESP32 3.x (callback de recepção com esp_now_recv_info_t,
// ledcAttach/ledcWrite por pino). Não foi compilado para a placa durante o
// desenvolvimento: compile e confira na bancada antes de qualquer teste no campo.
//
// SEM CONFIGURAR OS TODO ABAIXO O ROBÔ NÃO ACIONA OS MOTORES (só imprime o que falta).

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

#include "protocolo_robo.h"

// Pinagem do TB6612FNG, confirmada pelo operador em 02/12/2026.
constexpr uint8_t PIN_PWMA = 0;  // GPIO0
constexpr uint8_t PIN_AIN1 = 1;  // GPIO1
constexpr uint8_t PIN_AIN2 = 3;  // GPIO3
constexpr uint8_t PIN_PWMB = 4;  // GPIO4
constexpr uint8_t PIN_BIN1 = 5;  // GPIO5
constexpr uint8_t PIN_BIN2 = 6;  // GPIO6

// VCC e STBY do TB6612FNG são ligados ao 3V3; STBY não usa GPIO.
// Motor A = esquerdo, motor B = direito (projeto de construção).

// ---------------------------------------------------------------------------
// TODO: valores que dependem de confirmação da equipe. Zero = "não configurado".
// ---------------------------------------------------------------------------

// ID deste robô (1 a 4 em config/robos.yaml). Um valor por robô gravado.
constexpr uint8_t ID_ROBO_TODO = 0;

// Canal Wi-Fi do ESP-NOW (1 a 13). Tem que ser o MESMO da base (CANAL_ESPNOW_TODO
// em firmware/base/base.ino).
constexpr uint8_t CANAL_ESPNOW_TODO = 0;

// Limite de PWM deste robô, em % (config/robos.yaml: limite_pwm x 100). Um comando
// de 100 % do protocolo vira este duty. Seria 80 nos robôs de 500 rpm e 50 nos de
// 1000 rpm, mas confirme antes de gravar. limite_pwm_corrida do robos.yaml não
// existe no protocolo: este firmware nunca passa do limite normal.
constexpr uint8_t LIMITE_PWM_PERCENT_TODO = 0;

// ---------------------------------------------------------------------------
// Ajustes a conferir na bancada (Fase 4). Os valores abaixo são o ponto de partida.
// ---------------------------------------------------------------------------

// Zona morta em % do duty (robos.yaml: zona_morta, ainda null). 0 = sem compensação.
// Medir o PWM mínimo que gira a roda antes de usar.
constexpr uint8_t ZONA_MORTA_PERCENT = 0;

// Sentido dos motores. Com false, comando positivo = IN1 em HIGH e IN2 em LOW.
// robos.yaml (inverter_esquerdo/direito) ainda é TODO: rode
// ferramentas/teste_motores.py e inverta aqui o lado que girar ao contrário.
constexpr bool INVERTER_ESQUERDO = false;
constexpr bool INVERTER_DIREITO = false;

// Escolha inicial de engenharia, NÃO medida: 20 kHz fica acima da faixa audível.
// Se o motor ficar fraco em velocidade baixa ou esquentar, teste outras frequências.
constexpr uint32_t PWM_FREQ_HZ = 20000;
constexpr uint8_t PWM_RESOLUCAO_BITS = 8;
constexpr uint32_t DUTY_MAX = (1u << PWM_RESOLUCAO_BITS) - 1;

constexpr uint32_t INTERVALO_AVISO_MS = 5000;

struct Motor {
  uint8_t pwm;
  uint8_t in1;
  uint8_t in2;
  bool inverter;
};

constexpr Motor MOTOR_ESQUERDO = {PIN_PWMA, PIN_AIN1, PIN_AIN2, INVERTER_ESQUERDO};
constexpr Motor MOTOR_DIREITO = {PIN_PWMB, PIN_BIN1, PIN_BIN2, INVERTER_DIREITO};

portMUX_TYPE trava_rx = portMUX_INITIALIZER_UNLOCKED;
uint8_t buffer_rx[vsss::TAM_MAX_ESPNOW];
size_t tamanho_rx = 0;
bool pacote_novo = false;

bool configurado = false;
bool radio_pronto = false;
bool tem_comando = false;
uint32_t ultimo_comando_ms = 0;
uint32_t ultimo_aviso_ms = 0;

bool configuracao_valida() {
  return ID_ROBO_TODO != 0 && CANAL_ESPNOW_TODO >= 1 && CANAL_ESPNOW_TODO <= 13 &&
         LIMITE_PWM_PERCENT_TODO >= 1 && LIMITE_PWM_PERCENT_TODO <= 100 &&
         ZONA_MORTA_PERCENT < LIMITE_PWM_PERCENT_TODO;
}

void imprimir_pendencias() {
  Serial.println("Firmware NAO configurado: motores desligados. Pendente:");
  if (ID_ROBO_TODO == 0) Serial.println(" - ID_ROBO_TODO (1 a 4)");
  if (CANAL_ESPNOW_TODO < 1 || CANAL_ESPNOW_TODO > 13) Serial.println(" - CANAL_ESPNOW_TODO (1 a 13, igual ao da base)");
  if (LIMITE_PWM_PERCENT_TODO < 1 || LIMITE_PWM_PERCENT_TODO > 100) Serial.println(" - LIMITE_PWM_PERCENT_TODO (1 a 100)");
  if (ZONA_MORTA_PERCENT >= LIMITE_PWM_PERCENT_TODO && LIMITE_PWM_PERCENT_TODO != 0) Serial.println(" - ZONA_MORTA_PERCENT precisa ser menor que o limite");
}

// Parado = PWM 0 e as duas entradas de direção em LOW (TB6612: L/L = parada).
void aplicar_motor(const Motor& motor, int8_t percentual) {
  int sentido = (percentual > 0) - (percentual < 0);
  if (motor.inverter) sentido = -sentido;
  const uint32_t duty =
      vsss::calcular_duty(percentual, LIMITE_PWM_PERCENT_TODO, ZONA_MORTA_PERCENT, DUTY_MAX);

  if (sentido == 0 || duty == 0) {
    ledcWrite(motor.pwm, 0);
    digitalWrite(motor.in1, LOW);
    digitalWrite(motor.in2, LOW);
    return;
  }
  digitalWrite(motor.in1, sentido > 0 ? HIGH : LOW);
  digitalWrite(motor.in2, sentido > 0 ? LOW : HIGH);
  ledcWrite(motor.pwm, duty);
}

void parar_motores() {
  aplicar_motor(MOTOR_ESQUERDO, 0);
  aplicar_motor(MOTOR_DIREITO, 0);
}

// Roda na task do Wi-Fi: só copia o pacote. A validação e os motores ficam no loop().
void ao_receber(const esp_now_recv_info_t* /*info*/, const uint8_t* dados, int tamanho) {
  if (dados == nullptr || tamanho <= 0 || tamanho > static_cast<int>(vsss::TAM_MAX_ESPNOW)) {
    return;
  }
  portENTER_CRITICAL(&trava_rx);
  memcpy(buffer_rx, dados, tamanho);
  tamanho_rx = static_cast<size_t>(tamanho);
  pacote_novo = true;
  portEXIT_CRITICAL(&trava_rx);
}

void configurar_pinos_seguros() {
  // Tudo em LOW antes de qualquer outra coisa, para o robô não andar ao ligar.
  const uint8_t pinos[] = {PIN_PWMA, PIN_AIN1, PIN_AIN2, PIN_PWMB, PIN_BIN1, PIN_BIN2};
  for (uint8_t pino : pinos) {
    pinMode(pino, OUTPUT);
    digitalWrite(pino, LOW);
  }
}

bool iniciar_radio() {
  WiFi.mode(WIFI_STA);
  esp_wifi_set_ps(WIFI_PS_NONE);  // sem economia de energia: não perder broadcast
  if (esp_wifi_set_channel(CANAL_ESPNOW_TODO, WIFI_SECOND_CHAN_NONE) != ESP_OK) {
    Serial.println("Falha ao configurar o canal ESP-NOW.");
    return false;
  }
  if (esp_now_init() != ESP_OK) {
    Serial.println("Falha ao inicializar ESP-NOW.");
    return false;
  }
  if (esp_now_register_recv_cb(ao_receber) != ESP_OK) {
    Serial.println("Falha ao registrar o callback de recepcao.");
    return false;
  }
  return true;
}

void setup() {
  configurar_pinos_seguros();
  Serial.begin(115200);
  delay(100);

  configurado = configuracao_valida();
  if (!configurado) {
    imprimir_pendencias();
    return;
  }

  if (!ledcAttach(PIN_PWMA, PWM_FREQ_HZ, PWM_RESOLUCAO_BITS) ||
      !ledcAttach(PIN_PWMB, PWM_FREQ_HZ, PWM_RESOLUCAO_BITS)) {
    Serial.println("Falha ao configurar o PWM. Motores desligados.");
    configurado = false;
    return;
  }
  parar_motores();

  radio_pronto = iniciar_radio();
  if (radio_pronto) {
    Serial.printf("Robo %u pronto: canal %u, limite PWM %u%%, timeout %u ms.\n", ID_ROBO_TODO,
                  CANAL_ESPNOW_TODO, LIMITE_PWM_PERCENT_TODO,
                  static_cast<unsigned>(vsss::TIMEOUT_COMANDO_MS));
  }
}

void loop() {
  if (!configurado || !radio_pronto) {
    // Motores desligados. Aviso raro, para a serial não bloquear nada.
    const uint32_t agora = millis();
    if (agora - ultimo_aviso_ms >= INTERVALO_AVISO_MS) {
      ultimo_aviso_ms = agora;
      Serial.println(configurado ? "Radio nao iniciou: motores desligados." : "Firmware nao configurado: motores desligados.");
    }
    delay(50);
    return;
  }

  uint8_t copia[vsss::TAM_MAX_ESPNOW];
  size_t tamanho = 0;
  portENTER_CRITICAL(&trava_rx);
  if (pacote_novo) {
    tamanho = tamanho_rx;
    memcpy(copia, buffer_rx, tamanho);
    pacote_novo = false;
  }
  portEXIT_CRITICAL(&trava_rx);

  if (tamanho > 0) {
    vsss::ComandoRobo comando = {0, 0, 0};
    // Só um pacote válido COM o meu ID renova o timeout.
    if (vsss::extrair_comando(copia, tamanho, ID_ROBO_TODO, comando) == vsss::Resultado::Ok) {
      aplicar_motor(MOTOR_ESQUERDO, comando.esquerda);
      aplicar_motor(MOTOR_DIREITO, comando.direita);
      ultimo_comando_ms = millis();
      tem_comando = true;
    }
  }

  if (tem_comando && vsss::comando_expirou(millis(), ultimo_comando_ms)) {
    parar_motores();
    tem_comando = false;
  }
}
