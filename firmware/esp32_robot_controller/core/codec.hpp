#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

#ifdef ESP_PLATFORM
#include <mbedtls/platform_util.h>
#include <sha/sha_core.h>
#else
#include <openssl/hmac.h>
#endif

namespace amr {

using Id = std::array<std::uint8_t, 16>;
using Key = std::array<std::uint8_t, 32>;
constexpr std::size_t max_packet = 1200;
constexpr std::size_t control_packet = 256;
constexpr std::size_t header_size = 24;
constexpr std::uint8_t version = 1;

enum class Kind : std::uint8_t {
    hello_init = 1,
    hello_challenge,
    hello_confirm,
    observation,
    health,
    drive_permission,
    drive,
    stop,
    ack
};

struct Packet {
    std::array<std::uint8_t, max_packet> bytes{};
    std::size_t size{};
};

struct Frame {
    Kind kind{};
    Id epoch{};
    std::uint32_t sequence{};
    const std::uint8_t *payload{};
    std::size_t size{};
};

inline std::uint64_t read_be(const std::uint8_t *src, std::size_t size) {
    std::uint64_t value = 0;
    for (std::size_t i = 0; i < size; ++i)
        value = (value << 8) | src[i];
    return value;
}

inline void write_be(std::uint8_t *out, std::size_t size, std::uint64_t value) {
    while (size) {
        out[--size] = static_cast<std::uint8_t>(value);
        value >>= 8;
    }
}

inline Id read_id(const std::uint8_t *bytes) {
    Id id{};
    std::copy_n(bytes, id.size(), id.begin());
    return id;
}

inline bool sign(Key &out, const Key &key, const std::uint8_t *data, std::size_t size) {
#ifdef ESP_PLATFORM
    // HMAC-SHA256 using ESP32-S3 hardware SHA-256 block mode with zero heap allocation.
    auto sha256_padded = [](Key &digest, const std::array<std::uint8_t, 64> &prefix, const std::uint8_t *msg,
                            std::size_t msg_size) {
        alignas(4) std::array<std::uint8_t, 64> block{};
        alignas(4) std::array<std::uint8_t, 32> state{};
        esp_sha_acquire_hardware();
        esp_sha_set_mode(SHA2_256);
        std::memcpy(block.data(), prefix.data(), block.size());
        esp_sha_block(SHA2_256, block.data(), true);
        std::size_t offset = 0;
        while (msg_size - offset >= block.size()) {
            std::memcpy(block.data(), msg + offset, block.size());
            esp_sha_block(SHA2_256, block.data(), false);
            offset += block.size();
        }
        const std::size_t rem = msg_size - offset;
        block.fill(0);
        if (rem)
            std::memcpy(block.data(), msg + offset, rem);
        block[rem] = 0x80;
        if (rem >= 56) {
            esp_sha_block(SHA2_256, block.data(), false);
            block.fill(0);
        }
        const std::uint64_t total_bits = (static_cast<std::uint64_t>(prefix.size()) + msg_size) * 8ULL;
        write_be(block.data() + 56, 8, total_bits);
        esp_sha_block(SHA2_256, block.data(), false);
        esp_sha_read_digest_state(SHA2_256, state.data());
        esp_sha_release_hardware();
        std::copy(state.begin(), state.end(), digest.begin());
        mbedtls_platform_zeroize(block.data(), block.size());
        mbedtls_platform_zeroize(state.data(), state.size());
    };
    std::array<std::uint8_t, 64> pad{};
    std::copy(key.begin(), key.end(), pad.begin());
    for (auto &byte : pad)
        byte ^= 0x36;
    Key inner{};
    sha256_padded(inner, pad, data, size);
    for (auto &byte : pad)
        byte ^= 0x36 ^ 0x5c;
    sha256_padded(out, pad, inner.data(), inner.size());
    mbedtls_platform_zeroize(inner.data(), inner.size());
    mbedtls_platform_zeroize(pad.data(), pad.size());
    return true;
#else
    return HMAC(EVP_sha256(), key.data(), key.size(), data, size, out.data(), nullptr) != nullptr;
#endif
}

inline bool inspect(Frame &out, const std::uint8_t *data, std::size_t size) {
    if (size < header_size + Key{}.size() || size > max_packet || data[0] != (version << 4))
        return false;
    const auto kind = static_cast<Kind>(data[1]);
    if (kind < Kind::hello_init || kind > Kind::ack || (kind != Kind::observation && size > control_packet))
        return false;
    const auto payload_size = static_cast<std::size_t>(read_be(data + 2, 2));
    if (size != header_size + payload_size + Key{}.size())
        return false;
    out = {kind, read_id(data + 4), static_cast<std::uint32_t>(read_be(data + 20, 4)), data + header_size,
           payload_size};
    return true;
}

inline bool decode(Frame &out, const std::uint8_t *data, std::size_t size, const Key &key) {
    Frame candidate{};
    Key tag{};
    if (!inspect(candidate, data, size) || !sign(tag, key, data, size - tag.size()))
        return false;
    const auto *received = data + size - tag.size();
    unsigned mismatch = 0;
    for (std::size_t i = 0; i < tag.size(); ++i)
        mismatch |= tag[i] ^ received[i];
    if (mismatch)
        return false;
    out = candidate;
    return true;
}

inline bool encode(Packet &out, Kind kind, const Id &epoch, std::uint32_t sequence,
                   const std::uint8_t *payload, std::size_t size, const Key &key) {
    const auto limit = kind == Kind::observation ? max_packet : control_packet;
    Key tag{};
    if (kind < Kind::hello_init || kind > Kind::ack || size > limit - header_size - tag.size())
        return false;
    auto *data = out.bytes.data();
    data[0] = version << 4;
    data[1] = static_cast<std::uint8_t>(kind);
    write_be(data + 2, 2, size);
    std::copy(epoch.begin(), epoch.end(), data + 4);
    write_be(data + 20, 4, sequence);
    if (size)
        std::copy_n(payload, size, data + header_size);
    if (!sign(tag, key, data, header_size + size))
        return false;
    std::copy(tag.begin(), tag.end(), data + header_size + size);
    out.size = header_size + size + tag.size();
    return true;
}

inline bool derive_key(Key &out, const Key &psk, const Id &connection, const Id &controller,
                       const Id &laptop_nonce, const Id &controller_nonce) {
    constexpr std::array<std::uint8_t, 10> context{'c', '3', '-', 's', 'e', 's', 's', '-', 'v', '1'};
    std::array<std::uint8_t, context.size() + 4 * Id{}.size()> input{};
    auto write = std::copy(context.begin(), context.end(), input.begin());
    for (const auto *id : {&connection, &controller, &laptop_nonce, &controller_nonce})
        write = std::copy(id->begin(), id->end(), write);
    return sign(out, psk, input.data(), input.size());
}

} // namespace amr
