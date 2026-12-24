#include <cstdlib>

#include <fmt/format.h>

auto main() -> int
{
    fmt::println("Hello from a Conan recipe, built with the CMake cmakeless wrote.");
    return EXIT_SUCCESS;
}
