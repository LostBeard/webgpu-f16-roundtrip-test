#!/bin/bash
# Run in WSL (Ubuntu, Mesa lavapipe). The .spv files are made on Windows: naga.exe roundtrip.wgsl roundtrip.spv,
# naga.exe quantize.wgsl quantize.spv, python patch_spv.py roundtrip.spv
cd "$(dirname "$0")"
export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
export MESA_SHADER_CACHE_DISABLE=true
echo "mesa-vulkan-drivers: $(dpkg-query -W -f='${Version}' mesa-vulkan-drivers)"
echo "### device WITHOUT VK_KHR_shader_float_controls2"
python3 -I vkrun.py quantize.spv v_base.spv v_nc_narrow.spv v_nc_widen.spv v_nc_both.spv
echo "### device WITH VK_KHR_shader_float_controls2 + shaderFloatControls2"
python3 -I vkrun.py --fc2 quantize.spv v_base.spv v_fm_narrow.spv v_fm_widen.spv v_fm_both.spv v_nc_narrow.spv
