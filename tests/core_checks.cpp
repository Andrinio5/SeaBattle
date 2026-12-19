#include "battleship.h"
#include "strategy.hpp"

#include <algorithm>
#include <array>
#include <climits>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using namespace sea;
using Handle = std::unique_ptr<bs_game, decltype(&bs_destroy)>;

void check(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

Handle create(int mode, int strategy, unsigned seed) {
    Handle match(bs_create(mode, strategy, seed), bs_destroy);
    check(match != nullptr, "create game");
    return match;
}

bs_view snapshot(const Handle& g) {
    bs_view v{};
    check(bs_get_view(g.get(), &v) == BS_OK, "get view");
    return v;
}

void checkHidden(const Handle& g, int phase, int active) {
    const auto v = snapshot(g);
    check(v.phase == phase && v.active_player == active && v.viewer == 0, "hidden phase and recipient");
    for (int i = 0; i < BS_CELLS; ++i)
        check(v.own[i] == BS_HIDDEN && v.target[i] == BS_HIDDEN, "both grids must be hidden");
}

constexpr Ship fixture[] = {
    {{2,1},4,BS_HORIZONTAL}, {{2,6},3,BS_HORIZONTAL}, {{4,1},3,BS_HORIZONTAL},
    {{4,5},2,BS_HORIZONTAL}, {{6,1},2,BS_HORIZONTAL}, {{6,7},2,BS_HORIZONTAL},
    {{8,1},1,BS_HORIZONTAL}, {{8,3},1,BS_HORIZONTAL}, {{8,5},1,BS_HORIZONTAL},
    {{8,7},1,BS_HORIZONTAL}
};

void placeFleet(const Handle& g, int player) {
    for (const auto& s : fixture)
        check(bs_place(g.get(),player,s.length,s.start,s.direction) == BS_OK, "manual fleet");
}

void placementChecks() {
    auto g = create(BS_TWO_PLAYERS,BS_RANDOM,7);
    check(bs_confirm(g.get(),1) == BS_INCOMPLETE_FLEET, "incomplete fleet");
    check(bs_place(g.get(),2,1,{4,4},BS_HORIZONTAL) == BS_WRONG_PLAYER, "setup owner");
    check(bs_place(g.get(),1,3,{10,8},BS_HORIZONTAL) == BS_OK, "ship ending at edge");
    check(bs_place(g.get(),1,1,{9,7},BS_HORIZONTAL) == BS_ILLEGAL_PLACEMENT, "diagonal contact");
    check(bs_place(g.get(),1,1,{9,8},BS_HORIZONTAL) == BS_ILLEGAL_PLACEMENT, "side contact");
    check(bs_place(g.get(),1,1,{10,8},BS_HORIZONTAL) == BS_ILLEGAL_PLACEMENT, "overlap");
    check(bs_place(g.get(),1,3,{10,9},BS_HORIZONTAL) == BS_ILLEGAL_PLACEMENT, "overflow");
    check(bs_place(g.get(),1,4,{INT_MAX,1},BS_VERTICAL) == BS_ILLEGAL_PLACEMENT, "extreme coordinates");
    const auto before = snapshot(g);
    check(bs_move(g.get(),1,{10,9},{9,10},BS_VERTICAL) == BS_ILLEGAL_PLACEMENT, "reject bad move");
    const auto after = snapshot(g);
    check(std::equal(std::begin(before.own),std::end(before.own),after.own), "atomic placement edit");
    check(bs_move(g.get(),1,{10,9},{8,10},BS_VERTICAL) == BS_OK, "rotate with self overlap");
    check(bs_remove(g.get(),1,{9,10}) == BS_OK && bs_remove(g.get(),1,{9,10}) == BS_NO_SHIP, "remove");
    check(bs_place(g.get(),1,4,{1,1},BS_HORIZONTAL) == BS_OK, "first four deck ship");
    check(bs_place(g.get(),1,4,{3,1},BS_HORIZONTAL) == BS_NO_SHIP_AVAILABLE, "fleet quota");
    check(bs_create(99,BS_RANDOM,0) == nullptr && bs_create(BS_VS_BOT,99,0) == nullptr, "invalid config");
    check(bs_get_view(g.get(),nullptr) == BS_INVALID_ARGUMENT && bs_ready(nullptr,1) == BS_INVALID_ARGUMENT,
          "null API arguments");
}

void acceptHandoff(const Handle& g, int player) {
    checkHidden(g,BS_HANDOFF,player);
    check(bs_ready(g.get(),3-player) == BS_WRONG_PLAYER, "handoff recipient");
    check(bs_fire(g.get(),player,{1,1}) == BS_WRONG_PHASE, "shot behind curtain");
    check(bs_ready(g.get(),player) == BS_OK, "accept handoff");
    check(bs_ready(g.get(),player) == BS_WRONG_PHASE, "cannot confirm twice");
}

void localMatch() {
    auto g = create(BS_TWO_PLAYERS,BS_RANDOM,8);
    placeFleet(g,1);
    check(bs_confirm(g.get(),1) == BS_OK, "confirm first fleet");
    acceptHandoff(g,2);
    auto second = snapshot(g);
    check(std::all_of(std::begin(second.own),std::end(second.own),[](int c){ return c == BS_WATER; }),
          "second player sees their own empty grid");
    placeFleet(g,2);
    check(bs_confirm(g.get(),2) == BS_OK, "confirm second fleet");
    acceptHandoff(g,1);
    const auto start = snapshot(g);
    check(std::all_of(std::begin(start.target),std::end(start.target),[](int c){ return c == BS_UNKNOWN; }),
          "ships cannot be seen on target grid");
    check(bs_fire(g.get(),2,{1,1}) == BS_WRONG_PLAYER, "wrong player shot");
    check(bs_fire(g.get(),1,{0,1}) == BS_INVALID_ARGUMENT, "out of range shot");
    check(bs_fire(g.get(),1,{10,10}) == BS_MISS, "first player miss");
    acceptHandoff(g,2);
    check(bs_fire(g.get(),2,{10,10}) == BS_MISS, "same coordinates on distinct boards");
    acceptHandoff(g,1);
    for (const auto& s : fixture) {
        if (s.start.row == 6 && s.start.col == 7) continue;
        for (int i = 0; i < s.length; ++i) {
            int expected = i+1 == s.length ? BS_SUNK : BS_HIT;
            check(bs_fire(g.get(),1,s.cell(i)) == expected, "hit or sink gives another shot");
        }
        const auto v = snapshot(g);
        for (int i = 0; i < s.length; ++i)
            check(v.target[index(s.cell(i))] == BS_SUNK_CELL, "all sunk decks are marked");
    }
    // Reproduce Table 3.2 of the design chapter.
    check(bs_fire(g.get(),1,{6,7}) == BS_HIT, "first deck");
    check(bs_fire(g.get(),1,{6,7}) == BS_ALREADY_SHOT, "repeat shot");
    check(bs_fire(g.get(),1,{5,7}) == BS_MISS, "miss after hit");
    acceptHandoff(g,2);
    const auto visible = snapshot(g);
    check(visible.own[index({6,7})] == BS_HIT_CELL && visible.own[index({5,7})] == BS_MISS_CELL &&
          visible.target[index({6,7})] == BS_UNKNOWN, "history follows its board");
    check(bs_fire(g.get(),2,{1,1}) == BS_MISS, "second player miss");
    acceptHandoff(g,1);
    check(bs_fire(g.get(),1,{6,8}) == BS_WIN, "last deck wins immediately");
    checkHidden(g,BS_FINISHED,1);
    check(snapshot(g).winner == 1 && bs_fire(g.get(),1,{1,2}) == BS_WRONG_PHASE, "terminal state");
}

void validateFleet(const TargetView& own) {
    // Inspect the visible grid independently of Board's internal ship identifiers.
    std::array<int, BS_CELLS> component{};
    std::vector<int> lengths;
    constexpr Coord sides[] = {{-1,0},{1,0},{0,-1},{0,1}};
    for (int pos = 0; pos < BS_CELLS; ++pos) {
        if (own[pos] != BS_SHIP || component[pos] != 0) continue;
        int id = static_cast<int>(lengths.size()) + 1;
        std::vector<Coord> group{{pos / BS_SIDE + 1, pos % BS_SIDE + 1}};
        component[pos] = id;
        for (std::size_t i = 0; i < group.size(); ++i) {
            Coord at = group[i];
            for (auto d : sides) {
                Coord n{at.row+d.row,at.col+d.col};
                if (!inside(n) || own[index(n)] != BS_SHIP || component[index(n)] != 0) continue;
                component[index(n)] = id;
                group.push_back(n);
            }
            for (int dr : {-1,1}) for (int dc : {-1,1}) {
                Coord diagonal{at.row+dr,at.col+dc};
                check(!inside(diagonal) || own[index(diagonal)] != BS_SHIP, "diagonal overlap in auto fleet");
            }
        }
        lengths.push_back(static_cast<int>(group.size()));
    }
    std::sort(lengths.rbegin(),lengths.rend());
    check(std::equal(lengths.begin(),lengths.end(),fleet.begin(),fleet.end()), "fleet geometry and counts");
}

void strategyChecks() {
    TargetView v{};
    v.fill(BS_UNKNOWN);
    v[index({5,5})] = BS_HIT_CELL;
    v[index({5,6})] = BS_HIT_CELL;
    v[index({5,4})] = BS_MISS_CELL;
    TargetStrategy target;
    RandomStrategy random;
    std::mt19937 rng(100);
    auto c = target.choose(v,rng);
    check(c.row == 5 && c.col == 7,"forced horizontal extension");
    v.fill(BS_UNKNOWN);
    v[index({1,1})] = BS_HIT_CELL;
    v[index({2,1})] = BS_HIT_CELL;
    c = target.choose(v,rng);
    check(c.row == 3 && c.col == 1,"vertical extension at board edge");
    v.fill(BS_MISS_CELL);
    v[index({9,10})] = BS_SUNK_CELL;
    v[index({10,10})] = BS_UNKNOWN;
    c = random.choose(v,rng);
    check(c.row == 10 && c.col == 10,"random search still uses all unknown cells");
    v[index({9,9})] = BS_SUNK_CELL;
    v[index({8,8})] = v[index({10,8})] = v[index({9,8})] = BS_UNKNOWN;
    v[index({1,1})] = BS_UNKNOWN;
    for (unsigned repeat = 0; repeat < 32; ++repeat) {
        c = target.choose(v,rng);
        check(c.row == 1 && c.col == 1,"hunt excludes sides and corners of every sunk deck");
    }
    v.fill(BS_MISS_CELL);
    v[index({1,1})] = BS_SUNK_CELL;
    v[index({1,3})] = BS_HIT_CELL;
    v[index({1,2})] = v[index({1,4})] = BS_UNKNOWN;
    for (unsigned repeat = 0; repeat < 32; ++repeat) {
        c = target.choose(v,rng);
        check(c.row == 1 && c.col == 4,"pursuit excludes known water near a wreck");
    }
    for (unsigned seed = 1; seed <= 64; ++seed) {
        Board board;
        std::mt19937 placements(seed);
        check(board.autoPlace(placements) && board.complete(), "automatic placement");
        validateFleet(board.view(true));
        for (const ShotStrategy* bot : std::array<const ShotStrategy*,2>{&random,&target}) {
            Board copy = board;
            int count = 0;
            while (!copy.fleetSunk()) {
                check(count++ < BS_CELLS,"bounded complete search");
                auto view = copy.view(false);
                auto choice = bot->choose(view,rng);
                check(inside(choice) && view[index(choice)] == BS_UNKNOWN,"unique legal shot");
                if (bot == &target) {
                    for (int i = 0; i < BS_CELLS; ++i) {
                        if (view[i] != BS_SUNK_CELL) continue;
                        const int dr = choice.row - (i / BS_SIDE + 1);
                        const int dc = choice.col - (i % BS_SIDE + 1);
                        check(dr < -1 || dr > 1 || dc < -1 || dc > 1,
                              "target shot touches a previously sunk ship");
                    }
                }
                check(copy.fire(choice) > BS_OK,"accepted shot");
            }
            check(count >= 20,"all decks have been hit");
        }
    }
}

void botMatch(int strategy) {
    auto g = create(BS_VS_BOT,strategy,47);
    check(bs_auto_place(g.get(),1) == BS_OK && bs_confirm(g.get(),1) == BS_OK,"start bot match");
    bs_coord chosen{-1,-1};
    check(bs_bot_step(g.get(),&chosen) == BS_WRONG_PLAYER && chosen.row == -1,"bot cannot start");
    int nextHuman = 0;
    std::array<bool,BS_CELLS> used{};
    for (int turn = 0; turn <= 2*BS_CELLS; ++turn) {
        auto v = snapshot(g);
        if (v.phase == BS_FINISHED) {
            check(v.winner == 1 || v.winner == 2,"bot mode winner");
            return;
        }
        check(v.phase == BS_PLAYING && v.viewer == 1,"fixed human perspective in bot mode");
        if (v.active_player == 1) {
            check(nextHuman < BS_CELLS,"human shots bounded");
            Coord cell{nextHuman/BS_SIDE+1,nextHuman%BS_SIDE+1};
            ++nextHuman;
            check(bs_fire(g.get(),1,cell) > BS_OK,"human shot");
        } else {
            check(bs_fire(g.get(),2,{1,1}) == BS_WRONG_PLAYER,"cannot impersonate bot");
            check(bs_bot_step(g.get(),&chosen) > BS_OK && inside(chosen),"bot shot");
            check(!used[index(chosen)],"bot duplicate");
            used[index(chosen)] = true;
        }
    }
    throw std::runtime_error("bot match did not finish");
}
} // namespace

int main() {
    try {
        placementChecks();
        localMatch();
        strategyChecks();
        botMatch(BS_RANDOM);
        botMatch(BS_TARGET);
        std::cout << "PASS: placement, hidden handoffs, Table 3.2, both bot modes, "
                     "64 fleets and 128 complete searches.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
