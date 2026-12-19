#include "game.hpp"

struct bs_game {
    sea::Game match;
    bs_game(int mode, int strategy, std::uint32_t seed) : match(mode, strategy, seed) {}
};

namespace {
// No C++ exception may cross the public C / ctypes boundary.
template<class Action>
int command(bs_game* game, Action action) noexcept {
    if (!game) return BS_INVALID_ARGUMENT;
    try {
        return action(game->match);
    } catch (...) {
        return BS_INTERNAL_ERROR;
    }
}
}

extern "C" {
bs_game* bs_create(int mode, int strategy, std::uint32_t seed) {
    if ((mode != BS_VS_BOT && mode != BS_TWO_PLAYERS) ||
        (strategy != BS_RANDOM && strategy != BS_TARGET)) return nullptr;
    try {
        return new bs_game(mode, strategy, seed);
    } catch (...) {
        return nullptr;
    }
}

void bs_destroy(bs_game* game) {
    delete game;
}

int bs_get_view(const bs_game* game, bs_view* out) {
    if (!game || !out) return BS_INVALID_ARGUMENT;
    *out = game->match.view();
    return BS_OK;
}

int bs_place(bs_game* game, int player, int length, bs_coord start, int direction) {
    return command(game, [&](sea::Game& g) { return g.place(player, length, start, direction); });
}

int bs_move(bs_game* game, int player, bs_coord from, bs_coord start, int direction) {
    return command(game, [&](sea::Game& g) { return g.move(player, from, start, direction); });
}

int bs_remove(bs_game* game, int player, bs_coord from) {
    return command(game, [&](sea::Game& g) { return g.remove(player, from); });
}

int bs_auto_place(bs_game* game, int player) {
    return command(game, [&](sea::Game& g) { return g.autoPlace(player); });
}

int bs_confirm(bs_game* game, int player) {
    return command(game, [&](sea::Game& g) { return g.confirm(player); });
}

int bs_ready(bs_game* game, int player) {
    return command(game, [&](sea::Game& g) { return g.ready(player); });
}

int bs_fire(bs_game* game, int player, bs_coord target) {
    return command(game, [&](sea::Game& g) { return g.fire(player, target); });
}

int bs_bot_step(bs_game* game, bs_coord* out) {
    if (!out) return BS_INVALID_ARGUMENT;
    return command(game, [&](sea::Game& g) { return g.botStep(*out); });
}
}
