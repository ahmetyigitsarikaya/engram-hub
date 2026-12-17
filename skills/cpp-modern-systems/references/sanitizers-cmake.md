# C++20/23 CMake & Sanitizer Presets Reference

```cmake
option(ENABLE_SANITIZERS "Enable ASan + UBSan on GCC/Clang" OFF)
if(ENABLE_SANITIZERS AND NOT MSVC)
  target_compile_options(my_target PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer -g)
  target_link_options(my_target PRIVATE -fsanitize=address,undefined)
endif()
```

### Static Analysis Commands
- `clang-tidy -p build src/*.cpp`
- `cppcheck --enable=warning,performance,portability --error-exitcode=1 src/`
