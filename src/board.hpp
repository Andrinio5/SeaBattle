#pragma once
#include "battleship.h"

#include <array>
#include <bitset>
#include <optional>
#include <random>

namespace sea {
using Coord = bs_coord;
using TargetView = std::array<int, BS_CELLS>;
using Shots = std::bitset<BS_CELLS>;
inline constexpr std::array<int, 10> fleet{4, 3, 3, 2, 2, 2, 1, 1, 1, 1};

bool inside(Coord cell);
int index(Coord cell);  // Only for validated coordinates.

struct Ship {
    Coord start;
    int length;
    int direction;
    Coord cell(int offset) const;
    bool isSunk(const Shots& shots) const;
};

class Board {
public:
    Board();
    int place(int length, Coord start, int direction);
    int move(Coord from, Coord start, int direction);
    int remove(Coord from);
    bool autoPlace(std::mt19937& rng);
    bool complete() const;
    bool fleetSunk() const;
    int fire(Coord target);
    TargetView view(bool own) const;

private:
    std::array<int, BS_CELLS> shipAt_;
    Shots shots_;
    std::array<std::optional<Ship>, fleet.size()> ships_{};

    bool fits(const Ship& ship, int ignoreSlot) const;
    void insert(int slot, const Ship& ship);
    void erase(int slot);
    bool fill(int slot, std::mt19937& rng);
};
} // namespace sea
