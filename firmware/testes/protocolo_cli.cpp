// Ferramenta de teste no PC para firmware/robo/protocolo_robo.h.
// Usada por tests/test_firmware_protocolo.py; não vai para a placa.
//
//   protocolo_cli extrair <meu_id> <pacote em hex>   -> "<Resultado> <esq> <dir> <seq>"
//   protocolo_cli duty <pct> <limite> <zona> <duty_max> -> duty
//   protocolo_cli expira <agora_ms> <ultimo_ms>      -> 1 se expirou (timeout de 100 ms), senão 0
//
// Compilar: g++ -std=c++17 -Wall -Wextra -o protocolo_cli firmware/testes/protocolo_cli.cpp
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "../robo/protocolo_robo.h"

static bool ler_hex(const char* texto, std::vector<uint8_t>& saida) {
  const size_t n = std::strlen(texto);
  if (n % 2 != 0) return false;
  for (size_t i = 0; i < n; i += 2) {
    char par[3] = {texto[i], texto[i + 1], 0};
    char* fim = nullptr;
    const long v = std::strtol(par, &fim, 16);
    if (*fim != 0) return false;
    saida.push_back(static_cast<uint8_t>(v));
  }
  return true;
}

int main(int argc, char** argv) {
  if (argc >= 4 && std::strcmp(argv[1], "extrair") == 0) {
    std::vector<uint8_t> dados;
    if (!ler_hex(argv[3], dados)) return 2;
    vsss::ComandoRobo c = {0, 0, 0};
    const vsss::Resultado r =
        vsss::extrair_comando(dados.data(), dados.size(), static_cast<uint8_t>(std::atoi(argv[2])), c);
    std::printf("%s %d %d %d\n", vsss::nome(r), c.esquerda, c.direita, c.sequencia);
    return 0;
  }
  if (argc == 6 && std::strcmp(argv[1], "duty") == 0) {
    std::printf("%u\n", static_cast<unsigned>(vsss::calcular_duty(
                             static_cast<int8_t>(std::atoi(argv[2])), static_cast<uint8_t>(std::atoi(argv[3])),
                             static_cast<uint8_t>(std::atoi(argv[4])), static_cast<uint32_t>(std::atoi(argv[5])))));
    return 0;
  }
  if (argc == 4 && std::strcmp(argv[1], "expira") == 0) {
    std::printf("%d\n", vsss::comando_expirou(static_cast<uint32_t>(std::strtoul(argv[2], nullptr, 10)),
                                              static_cast<uint32_t>(std::strtoul(argv[3], nullptr, 10))) ? 1 : 0);
    return 0;
  }
  std::fprintf(stderr, "uso: veja o cabecalho do arquivo\n");
  return 2;
}
