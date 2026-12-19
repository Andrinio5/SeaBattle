#ifndef BATTLESHIP_H
#define BATTLESHIP_H

#include <stdint.h>

#if defined(_WIN32) && defined(BS_BUILD_DLL)
#define BS_API __declspec(dllexport)
#elif defined(_WIN32)
#define BS_API __declspec(dllimport)
#else
#define BS_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

enum { BS_SIDE = 10, BS_CELLS = 100 };
enum bs_mode { BS_VS_BOT = 0, BS_TWO_PLAYERS = 1 };
enum bs_strategy { BS_RANDOM = 0, BS_TARGET = 1 };
enum bs_direction { BS_HORIZONTAL = 0, BS_VERTICAL = 1 };
enum bs_phase { BS_PLACEMENT, BS_HANDOFF, BS_PLAYING, BS_FINISHED };
enum bs_cell { BS_HIDDEN, BS_UNKNOWN, BS_WATER, BS_SHIP, BS_MISS_CELL, BS_HIT_CELL, BS_SUNK_CELL };
enum bs_result {
    BS_OK = 0, BS_MISS, BS_HIT, BS_SUNK, BS_WIN,
    BS_INVALID_ARGUMENT = -1, BS_WRONG_PHASE = -2, BS_WRONG_PLAYER = -3,
    BS_NO_SHIP_AVAILABLE = -4, BS_ILLEGAL_PLACEMENT = -5, BS_NO_SHIP = -6,
    BS_INCOMPLETE_FLEET = -7, BS_ALREADY_SHOT = -8, BS_INTERNAL_ERROR = -9
};

typedef struct bs_game bs_game;
typedef struct bs_coord { int row, col; } bs_coord;
/* Fixed-size snapshot. Players/coordinates are 1-based. Grid index = (row-1)*10 + col-1.
   viewer is 0 while both grids are hidden. winner is 0 until the game ends. */
typedef struct bs_view {
    int phase, active_player, viewer, winner;
    int own[BS_CELLS], target[BS_CELLS];
} bs_view;

/* One handle per match. Call from a single event loop or synchronize externally.
   The seed controls reproducible placement and shots. Invalid configuration returns NULL. */
BS_API bs_game* bs_create(int mode, int strategy, uint32_t seed);
BS_API void bs_destroy(bs_game* game);
BS_API int bs_get_view(const bs_game* game, bs_view* out);
BS_API int bs_place(bs_game* game, int player, int length, bs_coord start, int direction);
BS_API int bs_move(bs_game* game, int player, bs_coord from, bs_coord start, int direction);
BS_API int bs_remove(bs_game* game, int player, bs_coord from);
BS_API int bs_auto_place(bs_game* game, int player);
BS_API int bs_confirm(bs_game* game, int player);
BS_API int bs_ready(bs_game* game, int player);
/* BS_MISS / BS_HIT / BS_SUNK / BS_WIN on success; negative code on rejection. */
BS_API int bs_fire(bs_game* game, int player, bs_coord target);
/* Executes exactly one bot shot; writes its coordinates only on success. */
BS_API int bs_bot_step(bs_game* game, bs_coord* out);

#ifdef __cplusplus
}
#endif
#endif
