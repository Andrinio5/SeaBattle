#include "strategy.hpp"

#include <vector>
#include <stdexcept>

namespace sea {
namespace {
Coord pick(const std::vector<Coord>& candidates, std::mt19937& rng) {
    if (candidates.empty()) throw std::logic_error("No legal shot");
    std::uniform_int_distribution<std::size_t> select(0, candidates.size() - 1);
    return candidates[select(rng)];
}

Coord next(Coord cell, Coord delta) {
    return {cell.row + delta.row, cell.col + delta.col};
}

bool isHit(const TargetView& view, Coord cell) {
    return inside(cell) && view[index(cell)] == BS_HIT_CELL;
}

void excludeWaterAroundWrecks(TargetView& cells) {
    for (int pos = 0; pos < BS_CELLS; ++pos) {
        if (cells[pos] != BS_SUNK_CELL) continue;
        const Coord deck{pos / BS_SIDE + 1, pos % BS_SIDE + 1};
        for (int dr = -1; dr <= 1; ++dr) {
            for (int dc = -1; dc <= 1; ++dc) {
                const Coord neighbor{deck.row + dr, deck.col + dc};
                if (inside(neighbor) && cells[index(neighbor)] == BS_UNKNOWN)
                    cells[index(neighbor)] = BS_WATER;
            }
        }
    }
}
}

Coord RandomStrategy::choose(const TargetView& cells, std::mt19937& rng) const {
    std::vector<Coord> candidates;
    for (int pos = 0; pos < BS_CELLS; ++pos) {
        if (cells[pos] == BS_UNKNOWN) candidates.push_back({pos / BS_SIDE + 1, pos % BS_SIDE + 1});
    }
    return pick(candidates, rng);
}

Coord TargetStrategy::choose(const TargetView& visible, std::mt19937& rng) const {
    TargetView cells = visible;
    excludeWaterAroundWrecks(cells);
    constexpr Coord directions[] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    for (int pos = 0; pos < BS_CELLS; ++pos) {
        if (cells[pos] != BS_HIT_CELL) continue;
        const Coord anchor{pos / BS_SIDE + 1, pos % BS_SIDE + 1};
        const bool horizontal = isHit(cells, next(anchor, {0,-1})) || isHit(cells, next(anchor, {0,1}));
        const bool vertical = isHit(cells, next(anchor, {-1,0})) || isHit(cells, next(anchor, {1,0}));
        std::vector<Coord> candidates;
        for (Coord step : directions) {
            if ((horizontal && step.row != 0) || (vertical && step.col != 0)) continue;
            Coord edge = next(anchor, step);
            while (isHit(cells, edge)) edge = next(edge, step);
            if (inside(edge) && cells[index(edge)] == BS_UNKNOWN) candidates.push_back(edge);
        }
        if (!candidates.empty()) return pick(candidates, rng);
    }
    return RandomStrategy{}.choose(cells, rng);
}
} // namespace sea
