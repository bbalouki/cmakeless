#include <cstdlib>

#include "shapes/area.hpp"

auto main() -> int
{
    constexpr double EXPECTED_AREA{12.0};
    const bool positive_sides_multiply{shapes::rectangle_area(3.0, 4.0) == EXPECTED_AREA};
    const bool negative_sides_count_as_zero{shapes::rectangle_area(-1.0, 4.0) == 0.0};
    return positive_sides_multiply && negative_sides_count_as_zero ? EXIT_SUCCESS : EXIT_FAILURE;
}
