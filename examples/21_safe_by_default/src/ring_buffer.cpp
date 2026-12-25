#include "ring/ring_buffer.hpp"

namespace ring {

RingBuffer::RingBuffer(std::size_t capacity) : m_slots(capacity) {}

auto RingBuffer::push(int value) -> bool {
    const std::scoped_lock lock {m_mutex};
    if (m_size == m_slots.size()) {
        return false;
    }
    m_slots[(m_head + m_size) % m_slots.size()] = value;
    ++m_size;
    return true;
}

auto RingBuffer::pop() -> std::optional<int> {
    const std::scoped_lock lock {m_mutex};
    if (m_size == 0) {
        return std::nullopt;
    }
    const int value {m_slots[m_head]};
    m_head = (m_head + 1) % m_slots.size();
    --m_size;
    return value;
}

}  // namespace ring
