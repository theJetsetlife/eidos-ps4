# Both boot harnesses take a NitroFS data directory with arm9_dec.bin
# beside it. A partial extraction is an error in the test setup.
get_filename_component(_boot_data_dir "${DATA}" ABSOLUTE)
get_filename_component(_boot_extract "${_boot_data_dir}" DIRECTORY)
set(_boot_arm9 "${_boot_extract}/arm9_dec.bin")
set(boot_has_data FALSE)
if(NOT EXISTS "${_boot_data_dir}/a" AND NOT EXISTS "${_boot_arm9}"
   AND NOT EXISTS "${_boot_extract}/header.bin")
    message("SKIPPED: no game data at ${DATA}")
    return()
endif()
if(NOT IS_DIRECTORY "${_boot_data_dir}/a" OR NOT EXISTS "${_boot_arm9}"
   OR IS_DIRECTORY "${_boot_arm9}")
    message(FATAL_ERROR "incomplete game extraction at ${DATA}")
endif()
file(SIZE "${_boot_arm9}" _boot_arm9_size)
if(_boot_arm9_size EQUAL 0)
    message(FATAL_ERROR "empty ARM9 image at ${_boot_arm9}")
endif()
set(boot_has_data TRUE)
