#include "board.hpp"
#include "strategy.hpp"

#include <cstdint>
#include <exception>
#include <iostream>
#include <stdexcept>

namespace {
constexpr std::uint32_t layouts = 100;
constexpr std::uint32_t repetitions = 20;

int shotsToSink(sea::Board board, const sea::ShotStrategy& strategy, std::uint32_t seed) {
    std::mt19937 rng(seed);
    for (int shots = 1; shots <= BS_CELLS; ++shots) {
        const auto visible = board.view(false);
        const auto choice = strategy.choose(visible, rng);
        if (!sea::inside(choice) || visible[sea::index(choice)] != BS_UNKNOWN)
            throw std::runtime_error("Repeated or out-of-range shot");
        if (board.fire(choice) <= BS_OK)
            throw std::runtime_error("Board rejected shot");
        if (board.fleetSunk())
            return shots;
    }
    throw std::runtime_error("Fleet still afloat after 100 shots");
}
}

int main() {
    try {
        sea::RandomStrategy random;
        sea::TargetStrategy target;
        std::cout << "layout_seed,repeat,shot_seed,random_shots,target_shots\n";
        for (std::uint32_t layout = 1; layout <= layouts; ++layout) {
            std::mt19937 layoutRng(layout);
            sea::Board original;
            if (!original.autoPlace(layoutRng) || !original.complete())
                throw std::runtime_error("Incomplete initial fleet");
            for (std::uint32_t repeat = 1; repeat <= repetitions; ++repeat) {
                const auto seed = 100000u + (layout - 1) * repetitions + repeat;
                const int randomShots = shotsToSink(original, random, seed);
                const int targetShots = shotsToSink(original, target, seed);
                std::cout << layout << ',' << repeat << ',' << seed << ','
                          << randomShots << ',' << targetShots << '\n';
            }
        }
        return std::cout.flush() ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
