#include "board.hpp"

#include <algorithm>
#include <vector>

namespace sea {
bool inside(Coord cell) {
    return cell.row >= 1 && cell.row <= BS_SIDE && cell.col >= 1 && cell.col <= BS_SIDE;
}

int index(Coord cell) {
    return (cell.row - 1) * BS_SIDE + cell.col - 1;
}

Coord Ship::cell(int offset) const {
    return direction == BS_HORIZONTAL ? Coord{start.row, start.col + offset}
                                      : Coord{start.row + offset, start.col};
}

bool Ship::isSunk(const Shots& shots) const {
    for (int i = 0; i < length; ++i) {
        if (!shots[index(cell(i))]) return false;
    }
    return true;
}

Board::Board() {
    shipAt_.fill(-1);
}

bool Board::fits(const Ship& ship, int ignoreSlot) const {
    if (!inside(ship.start) || !inside(ship.cell(ship.length - 1))) return false;
    for (int i = 0; i < ship.length; ++i) {
        const auto cell = ship.cell(i);
        for (int row = cell.row - 1; row <= cell.row + 1; ++row) {
            for (int col = cell.col - 1; col <= cell.col + 1; ++col) {
                if (!inside({row, col})) continue;
                const int occupant = shipAt_[index({row, col})];
                if (occupant >= 0 && occupant != ignoreSlot) return false;
            }
        }
    }
    return true;
}

void Board::insert(int slot, const Ship& ship) {
    ships_[slot] = ship;
    for (int i = 0; i < ship.length; ++i) shipAt_[index(ship.cell(i))] = slot;
}

void Board::erase(int slot) {
    const Ship& ship = *ships_[slot];
    for (int i = 0; i < ship.length; ++i) shipAt_[index(ship.cell(i))] = -1;
    ships_[slot].reset();
}

int Board::place(int length, Coord start, int direction) {
    if (length < 1 || length > 4 || (direction != BS_HORIZONTAL && direction != BS_VERTICAL))
        return BS_INVALID_ARGUMENT;
    for (int slot = 0; slot < static_cast<int>(fleet.size()); ++slot) {
        if (fleet[slot] != length || ships_[slot]) continue;
        const Ship ship{start, length, direction};
        if (!fits(ship, -1)) return BS_ILLEGAL_PLACEMENT;
        insert(slot, ship);
        return BS_OK;
    }
    return BS_NO_SHIP_AVAILABLE;
}

int Board::move(Coord from, Coord start, int direction) {
    if (!inside(from) || (direction != BS_HORIZONTAL && direction != BS_VERTICAL))
        return BS_INVALID_ARGUMENT;
    const int slot = shipAt_[index(from)];
    if (slot < 0) return BS_NO_SHIP;
    const Ship moved{start, ships_[slot]->length, direction};
    if (!fits(moved, slot)) return BS_ILLEGAL_PLACEMENT;
    erase(slot);
    insert(slot, moved);
    return BS_OK;
}

int Board::remove(Coord from) {
    if (!inside(from)) return BS_INVALID_ARGUMENT;
    const int slot = shipAt_[index(from)];
    if (slot < 0) return BS_NO_SHIP;
    erase(slot);
    return BS_OK;
}

bool Board::fill(int slot, std::mt19937& rng) {
    if (slot == static_cast<int>(fleet.size())) return true;
    std::vector<Ship> candidates;
    const int length = fleet[slot];
    for (int row = 1; row <= BS_SIDE; ++row) {
        for (int col = 1; col <= BS_SIDE; ++col) {
            for (int direction : {BS_HORIZONTAL, BS_VERTICAL}) {
                if (length == 1 && direction == BS_VERTICAL) continue;
                Ship ship{{row, col}, length, direction};
                if (fits(ship, -1)) candidates.push_back(ship);
            }
        }
    }
    std::shuffle(candidates.begin(), candidates.end(), rng);
    for (const Ship& ship : candidates) {
        insert(slot, ship);
        if (fill(slot + 1, rng)) return true;
        erase(slot);
    }
    return false;
}

bool Board::autoPlace(std::mt19937& rng) {
    Board next;
    if (!next.fill(0, rng)) return false;
    *this = next;
    return true;
}

bool Board::complete() const {
    return std::all_of(ships_.begin(), ships_.end(), [](const auto& s) { return s.has_value(); });
}

bool Board::fleetSunk() const {
    return std::all_of(ships_.begin(), ships_.end(),
                       [this](const auto& s) { return s && s->isSunk(shots_); });
}

int Board::fire(Coord target) {
    if (!inside(target)) return BS_INVALID_ARGUMENT;
    const int pos = index(target);
    if (shots_[pos]) return BS_ALREADY_SHOT;
    shots_.set(pos);
    const int slot = shipAt_[pos];
    if (slot < 0) return BS_MISS;
    return ships_[slot]->isSunk(shots_) ? BS_SUNK : BS_HIT;
}

TargetView Board::view(bool own) const {
    TargetView cells{};
    for (int pos = 0; pos < BS_CELLS; ++pos) {
        const int slot = shipAt_[pos];
        if (!shots_[pos]) {
            cells[pos] = own ? (slot < 0 ? BS_WATER : BS_SHIP) : BS_UNKNOWN;
        } else if (slot < 0) {
            cells[pos] = BS_MISS_CELL;
        } else {
            cells[pos] = ships_[slot]->isSunk(shots_) ? BS_SUNK_CELL : BS_HIT_CELL;
        }
    }
    return cells;
}
} // namespace sea
