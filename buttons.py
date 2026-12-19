"""State-dependent button faces with a fixed Tk hit area."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from boards import CARD, INK


def install_button_styles(root, face, dark):
    style = ttk.Style(root)
    atlas = tk.PhotoImage(master=root, file=str(Path(__file__).with_name("button_faces.png")))
    # Each 32px tile contains a face and its surrounding space. Only the centre
    # stretches, so the corners, shadow and insets keep their size.
    images = []
    for row, (name, background) in enumerate((("SeaCard", CARD), ("SeaDark", dark))):
        tiles = []
        for column in range(7):
            tile = tk.PhotoImage(master=root, width=32, height=32)
            x, y = column*32, row*32
            root.tk.call(tile, "copy", atlas, "-from", x, y, x+32, y+32)
            tiles.append(tile)
        images.extend(tiles)
        rest, hover, down, chosen, chosen_hover, chosen_down, disabled = tiles
        surface = name + ".surface"
        style.element_create(surface, "image", rest, ("disabled", disabled),
                             ("selected", "pressed", chosen_down), ("pressed", down),
                             ("selected", "active", chosen_hover), ("active", hover),
                             ("selected", chosen), border=12, padding=0, sticky="nsew")
        button_style = name + ".TButton"
        label = ("Button.label", {"sticky": ""})
        padding = ("Button.padding", {"children": [label], "sticky": "nsew"})
        style.layout(button_style, [(surface, {"children": [padding], "sticky": "nsew"})])
        style.configure(button_style, font=(face, -15, "bold"), width=0, anchor="center",
                        background=background, foreground=INK,
                        padding=(12, 9, 12, 9))
        style.map(button_style,
                  font=[("!disabled", "focus", "alternate", (face, -15, "bold underline"))],
                  foreground=[("disabled", "#65756F"), ("selected", CARD), ("!disabled", INK)],
                  padding=[("pressed", "!disabled", (12, 11, 12, 7))])
    return images
