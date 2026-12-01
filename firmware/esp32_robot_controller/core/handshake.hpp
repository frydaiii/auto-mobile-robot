#pragma once

#include "codec.hpp"

namespace amr {

class ServerHandshake {
public:
    ServerHandshake(Key psk, Id peer, Id controller) : psk_(psk), peer_(peer),
        controller_(controller) {}

    bool challenge(const std::uint8_t* wire, std::size_t size, const Id& nonce,
                   std::uint64_t now, Packet& result) {
        Frame frame{};
        if (!decode(frame, wire, size, psk_) || frame.kind != Kind::hello_init ||
            frame.epoch != Id{} || frame.sequence != 0 || frame.size != 34 ||
            read_id(frame.payload) != peer_ || !(read_be(frame.payload + 16, 2) & version) ||
            nonce == Id{}) return false;
        const auto laptop = read_id(frame.payload + 18);
        if (now >= pending_until_ || laptop != laptop_nonce_) {
            laptop_nonce_ = laptop;
            controller_nonce_ = nonce;
            pending_until_ = now + 5000;
        }
        std::array<std::uint8_t, 49> payload{};
        payload[0] = version;
        std::copy(controller_.begin(), controller_.end(), payload.begin() + 1);
        std::copy(controller_nonce_.begin(), controller_nonce_.end(), payload.begin() + 17);
        std::copy(laptop_nonce_.begin(), laptop_nonce_.end(), payload.begin() + 33);
        return encode(result, Kind::hello_challenge, {}, 0, payload.data(), payload.size(), psk_);
    }

    bool confirm(const std::uint8_t* wire, std::size_t size, std::uint64_t now) {
        Frame frame{};
        Key candidate{};
        if (now >= pending_until_ || !inspect(frame, wire, size) ||
            frame.kind != Kind::hello_confirm || frame.sequence != 0 || frame.size != 32 ||
            frame.epoch == Id{} || frame.epoch == epoch_ ||
            !derive_key(candidate, psk_, frame.epoch, controller_, laptop_nonce_, controller_nonce_) ||
            !decode(frame, wire, size, candidate) ||
            read_id(frame.payload) != frame.epoch ||
            read_id(frame.payload + 16) != controller_nonce_) return false;
        epoch_ = frame.epoch;
        key_ = candidate;
        pending_until_ = 0;
        return true;
    }

    const Id& epoch() const { return epoch_; }
    const Id& controller() const { return controller_; }
    const Key& key() const { return key_; }

private:
    Key psk_{};
    Key key_{};
    Id peer_{};
    Id controller_{};
    Id epoch_{};
    Id laptop_nonce_{};
    Id controller_nonce_{};
    std::uint64_t pending_until_{};
};

}  // namespace amr
