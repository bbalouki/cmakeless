#include "ring/ring_buffer.hpp"

#include <cstdlib>
#include <thread>

namespace {

constexpr std::size_t CAPACITY {4};
constexpr int         VALUES {1000};

auto keeps_order_and_refuses_overflow() -> bool {
    ring::RingBuffer buffer {2};
    return buffer.push(1) && buffer.push(2) && !buffer.push(3) && buffer.pop() == 1 &&
           buffer.pop() == 2 && !buffer.pop().has_value();
}

auto moves_every_value_between_threads() -> bool {
    ring::RingBuffer buffer {CAPACITY};
    std::thread      producer {[&buffer] {
        for (int value {0}; value < VALUES;) {
            if (buffer.push(value)) {
                ++value;
            } else {
                std::this_thread::yield();
            }
        }
    }};
    bool             ordered {true};
    for (int expected {0}; expected < VALUES;) {
        if (const auto value = buffer.pop(); value.has_value()) {
            ordered = ordered && *value == expected;
            ++expected;
        } else {
            std::this_thread::yield();
        }
    }
    producer.join();
    return ordered;
}

}  // namespace

auto main() -> int {
    const bool passed {keeps_order_and_refuses_overflow() && moves_every_value_between_threads()};
    return passed ? EXIT_SUCCESS : EXIT_FAILURE;
}
