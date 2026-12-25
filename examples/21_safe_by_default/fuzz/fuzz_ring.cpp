#include <cstddef>
#include <cstdint>
#include <span>

#include "ring/ring_buffer.hpp"

/// Replays arbitrary pushes and pops; the sanitizers judge the result.
extern "C" auto LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) -> int {
    constexpr std::size_t CAPACITY {3};
    ring::RingBuffer      buffer {CAPACITY};
    for (const std::uint8_t step : std::span {data, size}) {
        if (step % 2 == 0) {
            static_cast<void>(buffer.push(step));
        } else {
            static_cast<void>(buffer.pop());
        }
    }
    return 0;
}
