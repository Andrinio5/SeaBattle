#include "game.hpp"
#include <algorithm>

namespace sea {
Game::Game(int mode, int strategy, std::uint32_t seed)
    : layoutRng_(seed), shotRng_(seed ^ 0x9e3779b9u) {
    if (mode == BS_VS_BOT) {
        if (strategy == BS_TARGET) bot_ = std::make_unique<TargetStrategy>();
        else bot_ = std::make_unique<RandomStrategy>();
    }
}

int Game::access(int expectedPhase, int player) const {
    if (phase_ != expectedPhase) return BS_WRONG_PHASE;
    if (player != active_) return BS_WRONG_PLAYER;
    return BS_OK;
}

int Game::place(int player, int length, Coord start, int direction) {
    const int status = access(BS_PLACEMENT, player);
    if (status != BS_OK) return status;
    return boards_[player - 1].place(length, start, direction);
}

int Game::move(int player, Coord from, Coord start, int direction) {
    const int status = access(BS_PLACEMENT, player);
    if (status != BS_OK) return status;
    return boards_[player - 1].move(from, start, direction);
}

int Game::remove(int player, Coord from) {
    const int status = access(BS_PLACEMENT, player);
    if (status != BS_OK) return status;
    return boards_[player - 1].remove(from);
}

int Game::autoPlace(int player) {
    const int status = access(BS_PLACEMENT, player);
    if (status != BS_OK) return status;
    return boards_[player - 1].autoPlace(layoutRng_) ? BS_OK : BS_INTERNAL_ERROR;
}

void Game::handoff(int recipient, int nextPhase) {
    active_ = recipient;
    afterHandoff_ = nextPhase;
    phase_ = BS_HANDOFF;
}

int Game::confirm(int player) {
    const int status = access(BS_PLACEMENT, player);
    if (status != BS_OK) return status;
    if (!boards_[player - 1].complete()) return BS_INCOMPLETE_FLEET;
    if (bot_) {
        if (!boards_[1].autoPlace(layoutRng_)) return BS_INTERNAL_ERROR;
        phase_ = BS_PLAYING;
    } else if (player == 1) {
        handoff(2, BS_PLACEMENT);
    } else {
        handoff(1, BS_PLAYING);
    }
    return BS_OK;
}

int Game::ready(int player) {
    const int status = access(BS_HANDOFF, player);
    if (status != BS_OK) return status;
    phase_ = afterHandoff_;
    return BS_OK;
}

int Game::resolveShot(Coord target) {
    Board& defender = boards_[2 - active_];
    const int result = defender.fire(target);
    if (result == BS_SUNK && defender.fleetSunk()) {
        phase_ = BS_FINISHED;
        winner_ = active_;
        return BS_WIN;
    }
    if (result == BS_MISS) {
        const int opponent = 3 - active_;
        if (bot_) active_ = opponent;
        else handoff(opponent, BS_PLAYING);
    }
    return result;
}

int Game::fire(int player, Coord target) {
    const int status = access(BS_PLAYING, player);
    if (status != BS_OK) return status;
    if (bot_ && player == 2) return BS_WRONG_PLAYER;
    return resolveShot(target);
}

int Game::botStep(Coord& target) {
    const int status = access(BS_PLAYING, 2);
    if (status != BS_OK) return status;
    if (!bot_) return BS_WRONG_PLAYER;
    const Coord choice = bot_->choose(boards_[0].view(false), shotRng_);
    const int result = resolveShot(choice);
    if (result > BS_OK) target = choice;
    return result;
}

bs_view Game::view() const {
    bs_view result{}; // BS_HIDDEN is zero, including every cell during a handoff.
    result.phase = phase_;
    result.active_player = active_;
    result.winner = winner_;
    if (phase_ == BS_HANDOFF || phase_ == BS_FINISHED) return result;
    result.viewer = bot_ ? 1 : active_;
    const auto own = boards_[result.viewer - 1].view(true);
    std::copy(own.begin(), own.end(), result.own);
    if (phase_ == BS_PLAYING) {
        const auto targets = boards_[2 - result.viewer].view(false);
        std::copy(targets.begin(), targets.end(), result.target);
    }
    return result;
}
} // namespace sea
