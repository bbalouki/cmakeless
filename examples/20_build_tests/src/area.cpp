#include "shapes/area.hpp"

#include <algorithm>

namespace shapes {

auto rectangle_area(double width, double height) noexcept -> double
{
    return std::max(width, 0.0) * std::max(height, 0.0);
}

}  // namespace shapes
