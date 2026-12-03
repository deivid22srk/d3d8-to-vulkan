project('d8spv', ['cpp'],
  version : '0.1.0',
  meson_version : '>= 1.0',
  default_options : [ 'cpp_std=c++17', 'warning_level=2', 'cpp_eh=none' ])

dxbc_spirv = subproject('dxbc-spirv',
  default_options : [ 'enable_sm3=true', 'enable_sm5=true' ])

dxbc_spv_dep = dxbc_spirv.get_variable('dxbc_spv_dep')

exe = executable('d8spv', 'd8spv.cpp',
  dependencies : [ dxbc_spv_dep ],
  install : true)

# Conversão programática de bytecode para validação nos testes
test_bin = executable('d8spv_selftest', 'd8spv.cpp',
  dependencies : [ dxbc_spv_dep ])
