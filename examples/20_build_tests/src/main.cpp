#include <cstdlib>
#include <iostream>

#include "shapes/area.hpp"

auto main() -> int
{
    constexpr double WIDTH{3.0};
    constexpr double HEIGHT{4.0};
    std::cout << "A " << WIDTH << " by " << HEIGHT << " rectangle covers "
              << shapes::rectangle_area(WIDTH, HEIGHT) << " square units\n";
    return EXIT_SUCCESS;
}
