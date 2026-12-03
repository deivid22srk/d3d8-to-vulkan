// d8spv.cpp — Conversor offline de shaders SM1 (D3D8/D3D9-style) para SPIR-V
//
// Usa a MESMA biblioteca que o DXVK usa em runtime (dxbc-spirv, módulo sm3),
// garantindo SPIR-V equivalente ao gerado durante a execução do jogo.
//
// Uso:
//   d8spv <entrada.bin> [-o saida.spv] [--name NOME] [--swvp] [--ffz] [--debug-names]
//
// Entrada: stream de DWORDs com bytecode DXSO (vs_1_x / ps_1_x), primeiro
// token = versão (0xFFFE**** vértice, 0xFFFF**** pixel).

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <optional>
#include <string>
#include <vector>

#include <sm3/sm3_converter.h>
#include <ir/ir_legalize.h>
#include <ir/passes/ir_pass_lower_io.h>
#include <spirv/spirv_builder.h>

static void printUsage() {
  std::fprintf(stderr,
    "d8spv — SM1 bytecode -> SPIR-V (dxbc-spirv/sm3)\n"
    "Uso: d8spv <shader.bin> [-o out.spv] [--name NOME] [--swvp] [--ffz] [--debug-names]\n");
}

static bool detectStage(const uint32_t* tokens, size_t count, bool& isVertex) {
  if (count < 1)
    return false;
  const uint32_t version = tokens[0];
  const uint32_t major = (version >> 8) & 0xffu;
  const uint32_t minor = version & 0xffu;
  if ((version & 0xffff0000u) == 0xfffe0000u && major >= 1 && major <= 3) {
    isVertex = true;  // vs_1_x / vs_2_x / vs_3_x
    return true;
  }
  if ((version & 0xffff0000u) == 0xffff0000u && major >= 1 && major <= 3) {
    isVertex = false; // ps_1_x / ps_2_x / ps_3_x
    return true;
  }
  return false;
}

int main(int argc, char** argv) {
  const char* inputPath = nullptr;
  const char* outputPath = nullptr;
  const char* shaderName = nullptr;
  bool swvp = false, ffz = false, debugNames = false;

  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    if (!std::strcmp(a, "-o") && i + 1 < argc)        outputPath = argv[++i];
    else if (!std::strcmp(a, "--name") && i + 1 < argc) shaderName = argv[++i];
    else if (!std::strcmp(a, "--swvp"))               swvp = true;
    else if (!std::strcmp(a, "--ffz"))                ffz = true;
    else if (!std::strcmp(a, "--debug-names"))        debugNames = true;
    else if (a[0] != '-')                             inputPath = a;
    else { printUsage(); return 2; }
  }

  if (!inputPath) { printUsage(); return 2; }

  std::ifstream in(inputPath, std::ios::binary);
  if (!in) { std::fprintf(stderr, "d8spv: nao abriu %s\n", inputPath); return 3; }
  std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
  if (bytes.empty()) { std::fprintf(stderr, "d8spv: %s vazio\n", inputPath); return 3; }

  // Alinhamos para leitura de DWORDs
  size_t dwordCount = bytes.size() / 4;
  const uint32_t* tokens = reinterpret_cast<const uint32_t*>(bytes.data());

  bool isVertex = false;
  if (!detectStage(tokens, dwordCount, isVertex)) {
    std::fprintf(stderr, "d8spv: token de versao desconhecido 0x%08X\n", tokens[0]);
    return 4;
  }
  const uint32_t version = tokens[0];
  std::fprintf(stderr, "d8spv: %s_%u.%u (%zu DWORDs)\n",
    isVertex ? "vs" : "ps", (version >> 8) & 0xffu, version & 0xffu, dwordCount);

  dxbc_spv::sm3::Converter::Options options = { };
  options.name = shaderName ? shaderName : inputPath;
  options.includeDebugNames = debugNames;
  options.isSWVP = swvp && isVertex;
  options.fastFloatEmulation = ffz && !isVertex;

  dxbc_spv::util::ByteReader reader(bytes.data(), bytes.size());
  dxbc_spv::sm3::Converter converter(reader, options);

  dxbc_spv::ir::Builder builder;
  if (!converter.convertShader(builder)) {
    std::fprintf(stderr, "d8spv: convertShader falhou (verifique o bytecode)\n");
    return 5;
  }

  // Legalização completa (mesma família de passes do runtime)
  dxbc_spv::ir::CompileOptions compileOptions = { };
  compileOptions.bufferIndexing.allowDynamicIndexing = true;
  dxbc_spv::ir::legalizeIr(builder, compileOptions);

  // Lowering dos built-ins legacy do SM1 (mesma receita do tool oficial
  // tools/dxbc_compiler.cpp do dxbc-spirv)
  {
    dxbc_spv::ir::LowerIoPass ioPass(builder);
    ioPass.lowerSampleCountToSpecConstant(0u);
    uint32_t cbv = 0u;
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyConstFloat, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyConstInt, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyConstBool, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyAlphaTest, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyFog, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyClipPlanes, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyPointArgs, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacySamplerState, 0u, cbv++);
    ioPass.lowerLegacyBuiltInToCbv(dxbc_spv::ir::BuiltIn::eLegacyTextureStage, 0u, cbv++);
  }

  dxbc_spv::spirv::BasicResourceMapping mapping;
  dxbc_spv::spirv::SpirvBuilder::Options spvOptions = { };
  spvOptions.includeDebugNames = debugNames;
  spvOptions.floatControls2 = false;
  spvOptions.supportedRoundModesF16 =
  spvOptions.supportedRoundModesF32 =
  spvOptions.supportedRoundModesF64 = dxbc_spv::ir::RoundMode::eNearestEven
                                    | dxbc_spv::ir::RoundMode::eZero;
  spvOptions.supportedDenormModesF16 =
  spvOptions.supportedDenormModesF32 =
  spvOptions.supportedDenormModesF64 = dxbc_spv::ir::DenormMode::eFlush
                                     | dxbc_spv::ir::DenormMode::ePreserve;

  dxbc_spv::spirv::SpirvBuilder spv(builder, mapping, spvOptions);
  spv.buildSpirvBinary();
  std::vector<uint32_t> spirv = spv.getSpirvBinary();
  if (spirv.empty()) { std::fprintf(stderr, "d8spv: SPIR-V vazio\n"); return 6; }

  std::string out = outputPath ? outputPath : std::string(inputPath) + ".spv";
  std::ofstream of(out, std::ios::binary | std::ios::trunc);
  if (!of) { std::fprintf(stderr, "d8spv: nao escreveu %s\n", out.c_str()); return 7; }
  of.write(reinterpret_cast<const char*>(spirv.data()), spirv.size() * 4);
  of.close();

  std::fprintf(stdout, "%s\n", out.c_str());
  std::fprintf(stderr, "d8spv: %zu bytes de SPIR-V (%zu palavras)\n", spirv.size() * 4, spirv.size());
  return 0;
}
