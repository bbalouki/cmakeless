#pragma once

#include <cstddef>
#include <mutex>
#include <optional>
#include <vector>

namespace ring {

/// A bounded first-in, first-out queue that several threads may share.
class RingBuffer {
   public:
    /// Creates an empty buffer.
    /// @param capacity The most values it can hold.
    explicit RingBuffer(std::size_t capacity);

    /// Adds a value at the back.
    /// @param value The value to add.
    /// @return False, leaving the buffer unchanged, when it is full.
    [[nodiscard]] auto push(int value) -> bool;

    /// Removes the value at the front.
    /// @return The oldest value, or nothing when the buffer is empty.
    [[nodiscard]] auto pop() -> std::optional<int>;

   private:
    std::mutex       m_mutex;
    std::vector<int> m_slots;
    std::size_t      m_head {0};
    std::size_t      m_size {0};
};

}  // namespace ring
