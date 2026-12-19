#pragma once
#include "board.hpp"

namespace sea {
class ShotStrategy {
public:
    virtual ~ShotStrategy() = default;
    virtual Coord choose(const TargetView& cells, std::mt19937& rng) const = 0;
};

class RandomStrategy final : public ShotStrategy {
public:
    Coord choose(const TargetView& cells, std::mt19937& rng) const override;
};

class TargetStrategy final : public ShotStrategy {
public:
    Coord choose(const TargetView& cells, std::mt19937& rng) const override;
};
} // namespace sea
