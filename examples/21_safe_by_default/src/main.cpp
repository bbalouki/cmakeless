#include <cstdlib>
#include <iostream>

#include "ring/ring_buffer.hpp"

auto main() -> int {
    constexpr std::size_t CAPACITY {8};
    ring::RingBuffer      buffer {CAPACITY};
    int                   accepted {0};
    while (buffer.push(accepted)) {
        ++accepted;
    }
    std::cout << "The buffer accepted " << accepted << " values\n";
    return EXIT_SUCCESS;
}
