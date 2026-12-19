"""Drawing and hit testing for one visible 10 by 10 grid."""
import tkinter as tk
from engine import Cell

PAPER = "#F4F5EF"
CARD = "#FFFFFF"
INK = "#16343E"
MUTED = "#45636A"
TEAL = "#00645F"
GRID = "#B9CEC9"
WATER = "#EFF7F4"
SHIP = "#39766F"
HIT = "#F2B76B"
SUNK = "#913E2C"
FLEET = {4: 1, 3: 2, 2: 3, 1: 4}


def ship_group(cells, start):
    """Trace one visible ship for selection and the placement inventory."""
    todo = [start]
    group = set()
    while todo:
        row, col = todo.pop()
        if not (1 <= row <= 10 and 1 <= col <= 10) or (row, col) in group:
            continue
        if cells[(row - 1) * 10 + col - 1] == Cell.SHIP:
            group.add((row, col))
            todo.extend([(row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)])
    return group


def remaining(cells):
    counts = FLEET.copy()
    seen = set()
    for pos, value in enumerate(cells):
        cell = (pos // 10 + 1, pos % 10 + 1)
        if value == Cell.SHIP and cell not in seen:
            group = ship_group(cells, cell)
            counts[len(group)] -= 1
            seen.update(group)
    return counts


class BoardView(tk.Canvas):
    def __init__(self, parent, cells, font, action=None, selected=()):
        super().__init__(parent, bg=CARD, highlightthickness=0, width=120, height=120)
        self.cells = tuple(cells)
        self.face = font
        self.action = action
        self.selected = set(selected)
        self.hovered_cell = None
        self.origin = (0, 0)
        self.step = 0
        self.bind("<Configure>", self.draw)
        self.configure(cursor="hand2" if action else "arrow")
        self.bind("<Button-1>", self.click)
        self.bind("<Motion>", self.hover)
        self.bind("<Leave>", lambda _event: self.show_hover(None))

    def set_action(self, action):
        if self.action != action:
            self.action = action
            self.configure(cursor="hand2" if action else "arrow")
            self.show_hover(None)

    def set_cells(self, cells, selected=()):
        previous, self.cells = self.cells, tuple(cells)
        previous_selection, self.selected = self.selected, set(selected)
        if self.step < 2:
            return
        changed = {i for i, (old, new) in enumerate(zip(previous, self.cells)) if old != new}
        for row, col in previous_selection ^ self.selected:
            changed.add((row-1)*10 + col-1)
        for i in changed:
            self.delete(f"cell-{i}")
            self.draw_cell(i)
        if changed:
            self.tag_raise("hover")

    def position(self, cell):
        row, col = cell
        x, y = self.origin
        return x + (col - 0.5) * self.step, y + (row - 0.5) * self.step

    def cell_at(self, event):
        x, y = self.origin
        if self.step <= 0:
            return None
        col = (event.x - x) // self.step + 1
        row = (event.y - y) // self.step + 1
        if 1 <= row <= 10 and 1 <= col <= 10:
            return int(row), int(col)
        return None

    def click(self, event):
        cell = self.cell_at(event)
        if cell and self.action:
            self.action(cell)

    def hover(self, event):
        self.show_hover(self.cell_at(event) if self.action else None)

    def show_hover(self, cell):
        if cell == self.hovered_cell:
            return
        self.hovered_cell = cell
        self.delete("hover")
        if cell is None:
            return
        x, y = self.position(cell)
        d = self.step / 2 - 1
        self.create_rectangle(x-d, y-d, x+d, y+d, outline=TEAL, width=2, tags="hover")
        ox, oy = self.origin
        r = min(10, self.step / 2 - 1)
        for cx, cy, number in [(ox-14, y, cell[0]), (x, oy-12, cell[1])]:
            self.create_oval(cx-r, cy-r, cx+r, cy+r, fill=TEAL, outline="", tags="hover")
            self.create_text(cx, cy, text=str(number), fill=CARD, font=self.axis_font, tags="hover")

    def draw(self, _event=None):
        self.delete("all")
        self.hovered_cell = None
        width, height = self.winfo_width(), self.winfo_height()
        margin = 25
        s = (min(width, height) - margin - 8) // 10
        self.step = s
        if s < 2:
            return
        ox = (width - (10*s + margin)) // 2 + margin
        oy = (height - (10*s + margin)) // 2 + margin
        self.origin = (ox, oy)
        self.create_rectangle(ox, oy, ox+10*s, oy+10*s, fill=WATER, outline=GRID)
        for i in range(11):
            line_color = "#89AEA6" if i in (0, 5, 10) else GRID
            self.create_line(ox+i*s, oy, ox+i*s, oy+10*s, fill=line_color)
            self.create_line(ox, oy+i*s, ox+10*s, oy+i*s, fill=line_color)
        self.axis_font = (self.face, -max(10, min(14, s//2)), "bold")
        for i in range(10):
            self.create_text(ox+(i+0.5)*s, oy-12, text=str(i+1), fill=MUTED, font=self.axis_font)
            self.create_text(ox-14, oy+(i+0.5)*s, text=str(i+1), fill=MUTED, font=self.axis_font)
        for i in range(len(self.cells)):
            self.draw_cell(i)

    def draw_cell(self, i):
        s = self.step
        cell = (i//10+1, i%10+1)
        x, y = self.position(cell)
        value = self.cells[i]
        tag = f"cell-{i}"
        if value == Cell.MISS:
            r = max(2, s//10)
            self.create_oval(x-r, y-r, x+r, y+r, fill=MUTED, outline="", tags=tag)
        elif value in (Cell.SHIP, Cell.HIT, Cell.SUNK):
            color = {Cell.SHIP: SHIP, Cell.HIT: HIT, Cell.SUNK: SUNK}[value]
            pad = max(2, s//10)
            edge = s/2-pad
            self.create_rectangle(x-edge, y-edge, x+edge, y+edge, fill=color, outline="", tags=tag)
            if value == Cell.SHIP:
                self.create_line(x-edge/2, y, x+edge/2, y, fill="#CCE2CD", width=2, tags=tag)
            else:
                mark = INK if value == Cell.HIT else CARD
                arm = max(3, s//5)
                self.create_line(x-arm, y-arm, x+arm, y+arm, fill=mark, width=2, tags=tag)
                self.create_line(x-arm, y+arm, x+arm, y-arm, fill=mark, width=2, tags=tag)
        if cell in self.selected:
            edge = s/2-1
            self.create_rectangle(x-edge,y-edge,x+edge,y+edge,outline="#A75A05",width=3,tags=tag)
