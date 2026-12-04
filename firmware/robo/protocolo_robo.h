// Lógica pura do robô: validar o pacote, achar o comando do meu ID, converter
// % em duty de PWM e conferir o timeout. Não inclui Arduino.h de propósito: dá
// para compilar no PC e testar contra os pacotes de vss/atuadores/serial_base.py
// (veja firmware/testes e tests/test_firmware_protocolo.py).
//
// Protocolo (CLAUDE.md, seção 7.1):
//   [0xAA][0x55][seq][n] ( [id][esq int8][dir int8] ) x n [checksum]
//   checksum = XOR de seq até o último byte do payload (sem cabeçalho).
//   Velocidades em -100..100, em % do limite de PWM do robô.
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace vsss {

constexpr uint8_t BYTE_CABECALHO_1 = 0xAA;
constexpr uint8_t BYTE_CABECALHO_2 = 0x55;
constexpr size_t TAM_CABECALHO = 4;    // AA 55 seq n
constexpr size_t TAM_ITEM_ROBO = 3;    // id, esquerda, direita
constexpr size_t TAM_MAX_ESPNOW = 250; // payload máximo do ESP-NOW v1.0
constexpr uint32_t TIMEOUT_COMANDO_MS = 100;  // sem comando válido por este tempo: motores param

enum class Resultado : uint8_t {
  Ok = 0,
  SemEntradaParaMim,  // pacote válido, mas sem o meu ID: não renova o timeout
  TamanhoInvalido,
  CabecalhoInvalido,
  ContagemInvalida,
  ChecksumInvalido,
  IdRepetido,
  VelocidadeInvalida,
};

struct ComandoRobo {
  int8_t esquerda;
  int8_t direita;
  uint8_t sequencia;
};

inline const char* nome(Resultado r) {
  switch (r) {
    case Resultado::Ok: return "Ok";
    case Resultado::SemEntradaParaMim: return "SemEntradaParaMim";
    case Resultado::TamanhoInvalido: return "TamanhoInvalido";
    case Resultado::CabecalhoInvalido: return "CabecalhoInvalido";
    case Resultado::ContagemInvalida: return "ContagemInvalida";
    case Resultado::ChecksumInvalido: return "ChecksumInvalido";
    case Resultado::IdRepetido: return "IdRepetido";
    case Resultado::VelocidadeInvalida: return "VelocidadeInvalida";
  }
  return "?";
}

// Valida o pacote inteiro (como a base faz) e devolve o comando de `meu_id`.
// Qualquer item inválido invalida o pacote todo.
inline Resultado extrair_comando(const uint8_t* dados, size_t tamanho, uint8_t meu_id,
                                 ComandoRobo& saida) {
  if (dados == nullptr || tamanho < TAM_CABECALHO + 1 || tamanho > TAM_MAX_ESPNOW) {
    return Resultado::TamanhoInvalido;
  }
  if (dados[0] != BYTE_CABECALHO_1 || dados[1] != BYTE_CABECALHO_2) {
    return Resultado::CabecalhoInvalido;
  }
  const size_t quantidade = dados[3];
  if (tamanho != TAM_CABECALHO + quantidade * TAM_ITEM_ROBO + 1) {
    return Resultado::ContagemInvalida;
  }

  uint8_t checksum = 0;
  for (size_t i = 2; i < tamanho - 1; ++i) {
    checksum ^= dados[i];
  }
  if (checksum != dados[tamanho - 1]) {
    return Resultado::ChecksumInvalido;
  }

  bool vistos[256] = {};
  bool achou = false;
  for (size_t i = 0; i < quantidade; ++i) {
    const size_t inicio = TAM_CABECALHO + i * TAM_ITEM_ROBO;
    const uint8_t id = dados[inicio];
    const int8_t esquerda = static_cast<int8_t>(dados[inicio + 1]);
    const int8_t direita = static_cast<int8_t>(dados[inicio + 2]);
    if (vistos[id]) {
      return Resultado::IdRepetido;
    }
    if (esquerda < -100 || esquerda > 100 || direita < -100 || direita > 100) {
      return Resultado::VelocidadeInvalida;
    }
    vistos[id] = true;
    if (id == meu_id) {
      saida.esquerda = esquerda;
      saida.direita = direita;
      saida.sequencia = dados[2];
      achou = true;
    }
  }
  return achou ? Resultado::Ok : Resultado::SemEntradaParaMim;
}

// % (-100..100) -> duty de PWM, sempre >= 0 (o sinal vira direção, fora daqui).
//   |pct| = 100 chega em `limite_pct` % de `duty_max`.
//   Com zona morta z > 0, qualquer |pct| > 0 parte de z % e sobe linearmente até o limite.
//   Com z = 0 (padrão, ainda não medido) é linear de 0 até o limite.
inline uint32_t calcular_duty(int8_t percentual, uint8_t limite_pct, uint8_t zona_morta_pct,
                              uint32_t duty_max) {
  uint32_t a = percentual < 0 ? static_cast<uint32_t>(-static_cast<int>(percentual))
                              : static_cast<uint32_t>(percentual);
  if (a > 100) a = 100;
  if (a == 0 || limite_pct == 0) return 0;
  const uint32_t limite = limite_pct > 100 ? 100 : limite_pct;
  const uint32_t zona = zona_morta_pct > limite ? limite : zona_morta_pct;
  const uint32_t alvo = zona * 100 + a * (limite - zona);  // % do fundo de escala x 100
  return (alvo * duty_max + 5000) / 10000;                 // arredonda para o mais próximo
}

// Subtração sem sinal: continua certa quando millis() dá a volta (a cada ~49 dias).
inline bool comando_expirou(uint32_t agora_ms, uint32_t ultimo_ms,
                            uint32_t timeout_ms = TIMEOUT_COMANDO_MS) {
  return static_cast<uint32_t>(agora_ms - ultimo_ms) >= timeout_ms;
}

}  // namespace vsss
