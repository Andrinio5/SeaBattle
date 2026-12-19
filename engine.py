"""Python bindings for the local SeaBattle C ABI (include/battleship.h)."""
import ctypes as ct
from enum import IntEnum
from pathlib import Path
from secrets import randbits


class Mode(IntEnum):
    BOT = 0
    LOCAL = 1


class Strategy(IntEnum):
    RANDOM = 0
    TARGET = 1


class Phase(IntEnum):
    PLACEMENT = 0
    HANDOFF = 1
    PLAYING = 2
    FINISHED = 3


class Cell(IntEnum):
    HIDDEN = 0
    UNKNOWN = 1
    WATER = 2
    SHIP = 3
    MISS = 4
    HIT = 5
    SUNK = 6


class Shot(IntEnum):
    MISS = 1
    HIT = 2
    SUNK = 3
    WIN = 4


class Coord(ct.Structure):
    _fields_ = [("row", ct.c_int), ("col", ct.c_int)]


class View(ct.Structure):
    _fields_ = [
        ("phase", ct.c_int), ("active_player", ct.c_int),
        ("viewer", ct.c_int), ("winner", ct.c_int),
        ("own", ct.c_int * 100), ("target", ct.c_int * 100),
    ]


class GameError(Exception):
    pass


ERRORS = {
    -1: "Перевірте координати або напрямок корабля.",
    -2: "Ця дія зараз недоступна.",
    -3: "Зараз хід іншого учасника.",
    -4: "Усі кораблі цієї довжини вже на полі.",
    -5: "Корабель виходить за поле або торкається іншого корабля.",
    -6: "У вибраній клітинці немає корабля.",
    -7: "Для початку потрібні всі десять кораблів.",
    -8: "У цю клітинку вже стріляли. Оберіть іншу.",
    -9: "Ядро гри не змогло виконати команду.",
}


def load_library():
    if ct.sizeof(ct.c_void_p) != 8:
        raise GameError("Для цієї збірки потрібен 64-бітний Python.")
    path = Path(__file__).resolve().parent / "bin" / "battleship.dll"
    try:
        dll = ct.CDLL(str(path))
    except OSError as exc:
        raise GameError(f"Не вдалося відкрити бібліотеку {path.name}. "
                        "Перевірте папку bin або запустіть build.cmd.") from exc
    handle, integer = ct.c_void_p, ct.c_int
    signatures = {
        "bs_create": (handle, [integer, integer, ct.c_uint32]),
        "bs_destroy": (None, [handle]),
        "bs_get_view": (integer, [handle, ct.POINTER(View)]),
        "bs_place": (integer, [handle, integer, integer, Coord, integer]),
        "bs_move": (integer, [handle, integer, Coord, Coord, integer]),
        "bs_remove": (integer, [handle, integer, Coord]),
        "bs_auto_place": (integer, [handle, integer]),
        "bs_confirm": (integer, [handle, integer]),
        "bs_ready": (integer, [handle, integer]),
        "bs_fire": (integer, [handle, integer, Coord]),
        "bs_bot_step": (integer, [handle, ct.POINTER(Coord)]),
    }
    for name, (result, args) in signatures.items():
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
    return dll


def checked(result):
    if result < 0:
        raise GameError(ERRORS.get(result, f"Помилка ядра ({result})."))
    return result


class Match:
    def __init__(self, dll, mode, strategy, seed=None):
        self.dll = dll
        self.mode = mode
        self.handle = dll.bs_create(mode, strategy, randbits(32) if seed is None else seed)
        if not self.handle:
            raise GameError("Не вдалося створити нову партію.")

    def close(self):
        if self.handle:
            self.dll.bs_destroy(self.handle)
            self.handle = None

    def view(self):
        result = View()
        checked(self.dll.bs_get_view(self.handle, ct.byref(result)))
        return result

    def place(self, player, length, start, direction):
        checked(self.dll.bs_place(self.handle, player, length, Coord(*start), direction))

    def move(self, player, source, start, direction):
        checked(self.dll.bs_move(self.handle, player, Coord(*source), Coord(*start), direction))

    def remove(self, player, source):
        checked(self.dll.bs_remove(self.handle, player, Coord(*source)))

    def auto_place(self, player):
        checked(self.dll.bs_auto_place(self.handle, player))

    def confirm(self, player):
        checked(self.dll.bs_confirm(self.handle, player))

    def ready(self, player):
        checked(self.dll.bs_ready(self.handle, player))

    def fire(self, player, cell):
        return Shot(checked(self.dll.bs_fire(self.handle, player, Coord(*cell))))

    def bot_step(self):
        cell = Coord()
        result = checked(self.dll.bs_bot_step(self.handle, ct.byref(cell)))
        return Shot(result), (cell.row, cell.col)
