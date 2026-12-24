#pragma once

namespace shapes {

/// Area of an axis-aligned rectangle; negative sides are treated as zero.
[[nodiscard]] auto rectangle_area(double width, double height) noexcept -> double;

}  // namespace shapes
