#pragma once
#include "strategy.hpp"

#include <cstdint>
#include <memory>

namespace sea {
class Game {
public:
    Game(int mode, int strategy, std::uint32_t seed);
    bs_view view() const;
    int place(int player, int length, Coord start, int direction);
    int move(int player, Coord from, Coord start, int direction);
    int remove(int player, Coord from);
    int autoPlace(int player);
    int confirm(int player);
    int ready(int player);
    int fire(int player, Coord target);
    int botStep(Coord& target);

private:
    std::array<Board, 2> boards_;
    int phase_ = BS_PLACEMENT;
    int active_ = 1;
    int afterHandoff_ = BS_PLACEMENT;
    int winner_ = 0;
    std::mt19937 layoutRng_;
    std::mt19937 shotRng_;
    std::unique_ptr<ShotStrategy> bot_;
    int access(int expectedPhase, int player) const;
    void handoff(int recipient, int nextPhase);
    int resolveShot(Coord target);
};
} // namespace sea
