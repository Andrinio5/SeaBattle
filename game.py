"""Український віконний інтерфейс гри «Морський бій»."""
import ctypes
import sys
import tkinter as tk
from tkinter import font as tkfont, messagebox, ttk
from functools import partial
from pathlib import Path

from boards import BoardView, remaining, ship_group, FLEET, PAPER, CARD, INK, MUTED, TEAL, SHIP, SUNK
from buttons import install_button_styles
from engine import Cell, GameError, Match, Mode, Phase, Shot, Strategy, load_library

DARK = "#173D45"
LIGHT = "#BEDED1"
EDGE = "#CFDED9"
RESULT = {Shot.MISS: "Промах", Shot.HIT: "Влучання", Shot.SUNK: "Корабель потоплено",
          Shot.WIN: "Флот суперника потоплено"}
BOT_DELAY = 650
MISS_DELAY = 750


class GameApp:
    def __init__(self, root, dll):
        self.root = root
        self.dll = dll
        families = set(tkfont.families(root))
        self.face = next((f for f in ("Roboto", "Inter", "Segoe UI") if f in families), "TkDefaultFont")
        self.button_faces = install_button_styles(root, self.face, DARK)
        self.match = None
        self.state = None
        self.mode = Mode.BOT
        self.strategy = Strategy.TARGET
        self.length = 4
        self.direction = 0
        self.source = None
        self.notice = ""
        self.error = False
        self.timer = None
        self.showing_miss = False
        self.body = None
        self.own_board = self.target_board = None
        root.title("Морський бій")
        root.iconbitmap(str(Path(__file__).with_name("paper-boat.ico")))
        root.configure(bg=PAPER)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{min(1000, sw-24)}x{min(680, sh-85)}")
        root.minsize(min(740, sw-24), min(535, sh-85))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.build_header()
        self.render()

    def frame(self, parent, bg=CARD, **kwargs):
        return tk.Frame(parent, bg=bg, **kwargs)

    def label(self, parent, text, size=15, color=INK, bold=False, **kwargs):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=(self.face, -size, "bold" if bold else "normal"),
                        bd=0, anchor="w", justify="left", **kwargs)

    def button(self, parent, text, command, primary=False):
        style = "SeaDark.TButton" if parent.cget("bg") == DARK else "SeaCard.TButton"
        b = ttk.Button(parent, text=text, command=command, style=style, cursor="hand2")
        self.set_button_state(b, primary)
        # Reserve the alternate state for the keyboard navigation cue.
        b.bind("<<TraverseIn>>", lambda event: b.state(("alternate",)))
        b.bind("<ButtonPress-1>", lambda event: b.state(("!alternate",)))
        def activate(_event):
            b.event_generate("<<Invoke>>")
            return "break"
        b.bind("<Return>", activate)
        return b

    def set_button_state(self, button, selected=False, enabled=True):
        button.configure(state="normal" if enabled else "disabled",
                         cursor="hand2" if enabled else "arrow", takefocus=enabled)
        button.state(("selected" if selected else "!selected",))

    def stop_timer(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def close(self):
        self.stop_timer()
        if self.match:
            self.match.close()
        self.root.destroy()

    def menu(self, confirm=True):
        self.stop_timer()
        if self.match and confirm and self.state.phase != Phase.FINISHED:
            if not messagebox.askyesno("Вийти з партії?", "Повернутися до меню та завершити цю партію?",
                                       parent=self.root):
                self.render()
                return
        if self.match:
            self.match.close()
        self.match = self.source = None
        self.showing_miss = False
        self.notice, self.error = "", False
        self.render()

    def start(self):
        try:
            self.match = Match(self.dll, self.mode, self.strategy)
        except GameError as exc:
            messagebox.showerror("Морський бій", str(exc), parent=self.root)
            return
        self.length, self.direction, self.source = 4, 0, None
        self.notice, self.error = "", False
        self.render()

    def choose_mode(self, mode):
        self.mode = mode
        self.render()

    def choose_strategy(self, strategy):
        self.strategy = strategy
        self.render()

    def build_header(self):
        bar = self.frame(self.root, DARK)
        bar.pack(fill="x")
        mark = tk.Canvas(bar, width=46, height=30, bg=DARK, highlightthickness=0)
        mark.pack(side="left", padx=(23,7), pady=11)
        for y in (10,18):
            mark.create_line(2,y,12,y+4,22,y-1,32,y+3,42,y-2, fill=LIGHT, width=3)
        self.label(bar,"Морський бій",22,CARD,True).pack(side="left")
        self.match_controls = self.frame(bar,DARK)
        self.button(self.match_controls,"До меню",self.menu).pack(side="right",padx=18,pady=7)
        self.mode_label = self.label(self.match_controls,"",15,LIGHT)
        self.mode_label.pack(side="right",padx=5)

    def render(self):
        previous_phase = self.state.phase if self.state is not None else None
        if not self.showing_miss:
            self.state = self.match.view() if self.match else None
        phase = self.state.phase if self.state is not None else None
        if self.body is None or phase != previous_phase:
            self.stop_timer()
            if self.body is not None:
                self.body.destroy()
            self.own_board = self.target_board = None
            self.body = self.frame(self.root,PAPER)
            self.body.pack(fill="both", expand=True, padx=22, pady=14)
            if phase is None:
                self.match_controls.pack_forget()
                self.menu_screen()
            elif phase == Phase.PLACEMENT:
                self.mode_label.configure(text="Проти бота" if self.mode == Mode.BOT else "Двоє за комп’ютером")
                self.match_controls.pack(side="right")
                self.placement()
            elif phase == Phase.PLAYING:
                self.playing()
            else:
                self.gate(phase == Phase.FINISHED)

        if phase is None:
            self.update_menu()
        elif phase == Phase.PLACEMENT:
            self.update_placement()
        elif phase == Phase.PLAYING:
            self.update_playing()

    def menu_screen(self):
        left = self.frame(self.body,CARD,padx=24,pady=20,highlightthickness=1,highlightbackground=EDGE)
        right = self.frame(self.body,DARK,padx=24,pady=20)
        left.place(relwidth=.52,relheight=1)
        right.place(relx=.535,relwidth=.465,relheight=1)
        self.label(left,"Нова партія",34,bold=True).pack(anchor="w",pady=(0,16))
        self.label(left,"Суперник",17,bold=True).pack(anchor="w",pady=(0,5))
        self.mode_buttons = {}
        for mode, title in [(Mode.BOT,"Комп’ютер"),(Mode.LOCAL,"Другий гравець")]:
            b = self.button(left,title,partial(self.choose_mode,mode))
            b.pack(fill="x",pady=2)
            self.mode_buttons[mode] = b
        self.strategy_panel = self.frame(left)
        self.label(self.strategy_panel,"Стратегія бота",17,bold=True).pack(anchor="w",pady=(16,5))
        self.strategy_buttons = {}
        for choice,title in [(Strategy.RANDOM,"Випадкова"),(Strategy.TARGET,"Прицільна")]:
            b = self.button(self.strategy_panel,title,partial(self.choose_strategy,choice))
            b.pack(side="left",padx=(0,6))
            self.strategy_buttons[choice] = b
        self.menu_hint = self.label(left,"",15,MUTED,wraplength=280)
        self.menu_hint.pack(anchor="w",pady=(13,0))
        self.button(left,"Розставити флот",self.start,primary=True).pack(side="bottom",fill="x",pady=(8,0))
        self.label(right,"Склад флоту",27,CARD,True).pack(anchor="w")
        self.label(right,"10 кораблів на полі 10 × 10",15,LIGHT).pack(anchor="w",pady=(4,12))
        fleet=tk.Canvas(right,bg=DARK,highlightthickness=0,width=120,height=120)
        fleet.pack(fill="both",expand=True)
        fleet.bind("<Configure>",lambda _e:self.draw_fleet(fleet))
        self.label(right,"Кораблі не торкаються навіть кутами.",14,LIGHT,wraplength=255).pack(anchor="w",pady=(8,0))

    def update_menu(self):
        for mode, button in self.mode_buttons.items():
            self.set_button_state(button, mode == self.mode)
        if self.mode == Mode.BOT:
            if not self.strategy_panel.winfo_manager():
                self.strategy_panel.pack(fill="x", before=self.menu_hint)
            for strategy, button in self.strategy_buttons.items():
                self.set_button_state(button, strategy == self.strategy)
            hint = ("Бот добиває поранені кораблі й оминає воду навколо потоплених."
                    if self.strategy == Strategy.TARGET else "Бот обирає серед клітинок, у які ще не стріляв.")
        else:
            self.strategy_panel.pack_forget()
            hint = "Гравці по черзі користуються одним екраном. Перед передачею ходу обидва поля ховаються."
        self.menu_hint.configure(text=hint)

    def draw_fleet(self, canvas):
        canvas.delete("all")
        w,h=canvas.winfo_width(),canvas.winfo_height()
        step=min(40,(w-62)//4)
        for i, (length, count) in enumerate(FLEET.items()):
            y=(i+.5)*h/4
            end=9+length*step
            if i:
                canvas.create_line(7, i*h/4, w-4, i*h/4, fill="#305258")
            canvas.create_polygon(8,y-6,13,y-10,end-9,y-10,end+3,y,end-9,y+10,
                                  13,y+10,8,y+6,fill="#A5CDC2",outline="")
            for k in range(length):
                x=15+k*step
                canvas.create_rectangle(x,y-3,x+max(4,step//3),y+3,fill=DARK,outline="")
            canvas.create_text(w-2,y,text=f"× {count}",anchor="e",fill=CARD,
                               font=(self.face,-20,"bold"))

    def heading(self,title,subtitle):
        top=self.frame(self.body,PAPER)
        top.pack(fill="x",pady=(0,8))
        self.label(top,title,26,bold=True).pack(side="left")
        self.subtitle = self.label(top,subtitle,15,MUTED)
        self.subtitle.configure(bg="#E0EDE6", fg=TEAL, padx=10, pady=3)
        self.subtitle.pack(side="right",padx=2)

    def status_bar(self):
        self.status=self.label(self.body,"",15,INK,bold=True,
                               wraplength=max(580,self.root.winfo_width()-80))
        self.status.pack(side="bottom",anchor="w",pady=(6,0))

    def update_status(self, prompt):
        self.status.configure(text=self.notice or prompt, fg="#903D24" if self.error else INK)

    def player_name(self,player):
        if self.mode==Mode.BOT:
            return "Ви" if player==1 else "Бот"
        return f"Гравець {player}"

    def placement(self):
        p=self.state.active_player
        self.heading("Розстановка флоту",self.player_name(p))
        self.status_bar()
        row=self.frame(self.body,PAPER)
        row.pack(fill="both",expand=True)
        grid=self.frame(row,CARD,padx=8,pady=8,highlightthickness=1,highlightbackground=EDGE)
        grid.place(relwidth=.53,relheight=1)
        panel=self.frame(row,CARD,padx=15,pady=10,highlightthickness=1,highlightbackground=EDGE)
        panel.place(relx=.545,relwidth=.455,relheight=1)
        self.label(grid,"Ваше поле",18,bold=True).pack(anchor="w",padx=8)
        self.own_board=BoardView(grid,self.state.own,self.face,self.place_click)
        self.own_board.pack(fill="both",expand=True)
        self.fleet_count = self.label(panel,"",18,bold=True)
        self.fleet_count.pack(anchor="w")
        self.label(panel,"Довжина корабля · залишок",14,MUTED).pack(anchor="w",pady=(6,2))
        buttons=self.frame(panel)
        buttons.pack(fill="x")
        self.length_buttons = {}
        for i,length in enumerate(FLEET):
            b=self.button(buttons,"",partial(self.choose_length,length))
            b.grid(row=i//2,column=i%2,sticky="ew",padx=(0,4),pady=2)
            buttons.columnconfigure(i%2,weight=1)
            self.length_buttons[length] = b
        self.label(panel,"Напрямок",14,MUTED).pack(anchor="w",pady=(6,2))
        dirs=self.frame(panel)
        dirs.pack(fill="x")
        self.direction_buttons = []
        for i,title in enumerate(("Горизонтально","Вертикально")):
            b=self.button(dirs,title,partial(self.choose_direction,i))
            b.pack(side="left",fill="x",expand=True,padx=(0,4))
            self.direction_buttons.append(b)
        options = self.frame(panel)
        options.pack(fill="x",pady=(6,0))
        self.edit_buttons = self.frame(options)
        self.button(self.edit_buttons,"Скасувати",self.cancel_selection).pack(side="left",padx=(0,4))
        self.button(self.edit_buttons,"Зняти корабель",self.remove_ship).pack(side="left")
        self.place_hint = self.label(options,"Натисніть корабель на полі, щоб перенести або зняти його.",
                                     14,MUTED,wraplength=260)
        self.confirm_button = self.button(panel,"Підтвердити флот",self.confirm,primary=True)
        self.confirm_button.pack(side="bottom",fill="x",pady=(5,0))
        self.button(panel,"Автоматична розстановка",self.auto_place).pack(side="bottom",fill="x",pady=(5,0))

    def update_placement(self):
        counts = remaining(self.state.own)
        unplaced = sum(counts.values())
        group = ship_group(self.state.own,self.source) if self.source else ()
        self.own_board.set_cells(self.state.own, group)
        self.fleet_count.configure(text=f"Кораблі на полі   {10-unplaced} / 10")
        for length, button in self.length_buttons.items():
            button.configure(text=f"{length} пал.  ·  {counts[length]}")
            self.set_button_state(button, self.source is None and self.length == length, counts[length] > 0)
        for i, button in enumerate(self.direction_buttons):
            self.set_button_state(button, self.direction == i)
        if self.source:
            self.place_hint.pack_forget()
            self.edit_buttons.pack(fill="x")
        else:
            self.edit_buttons.pack_forget()
            self.place_hint.pack(anchor="w")
        self.set_button_state(self.confirm_button, selected=True, enabled=unplaced == 0)
        self.update_status("Оберіть клітинку, з якої починатиметься корабель.")

    def choose_length(self,length):
        self.source=None
        self.length=length
        self.notice,self.error="",False
        self.render()

    def choose_direction(self,direction):
        self.direction=direction
        self.render()

    def cancel_selection(self):
        self.source=None
        self.notice,self.error="",False
        self.render()

    def place_click(self,cell):
        p=self.state.active_player
        try:
            if self.source is not None:
                self.match.move(p,self.source,cell,self.direction)
                self.source=None
                self.notice="Корабель перенесено."
            elif self.state.own[(cell[0]-1)*10+cell[1]-1]==Cell.SHIP:
                group=ship_group(self.state.own,cell)
                self.source=cell
                self.direction=int(len({r for r,_ in group})>1)
                self.notice="Оберіть напрямок і початкову клітинку нового положення."
            else:
                self.match.place(p,self.length,cell,self.direction)
                counts=remaining(self.match.view().own)
                if counts[self.length]==0:
                    self.length=next((n for n in FLEET if counts[n]),self.length)
                self.notice="Корабель розміщено."
            self.error=False
        except GameError as exc:
            self.notice,self.error=str(exc),True
        self.render()

    def remove_ship(self):
        self.length=len(ship_group(self.state.own,self.source))
        self.match.remove(self.state.active_player,self.source)
        self.source=None
        self.notice,self.error="Корабель знято з поля.",False
        self.render()

    def auto_place(self):
        self.match.auto_place(self.state.active_player)
        self.source=None
        self.notice,self.error="Усі кораблі розставлено. Можна підтвердити флот.",False
        self.render()

    def confirm(self):
        self.match.confirm(self.state.active_player)
        self.length,self.direction,self.source=4,0,None
        self.notice,self.error="",False
        self.render()

    def gate(self,finished):
        panel=self.frame(self.body,DARK)
        panel.pack(fill="both",expand=True)
        center=self.frame(panel,DARK)
        center.place(relx=.5,rely=.5,anchor="center")
        if finished:
            title = ("Ви перемогли!" if self.state.winner==1 else "Бот переміг") if self.mode==Mode.BOT else f"Гравець {self.state.winner} переміг!"
            self.label(center,title,34,CARD,True).pack()
            self.label(center,"Потоплено останній корабель суперника.",17,LIGHT).pack(pady=(8,22))
            self.button(center,"Нова гра",lambda:self.menu(False),primary=True).pack(ipadx=24)
        else:
            self.label(center,f"Передайте хід гравцеві {self.state.active_player}",32,CARD,True).pack()
            prompt = ("Промах. Обидва поля приховано." if self.notice else "Обидва поля приховано.")
            self.label(center,prompt+" Прийміть хід, коли екран буде у вас.",16,LIGHT,
                       wraplength=450).pack(pady=(9,22))
            self.button(center,"Готовий",self.ready,primary=True).pack(ipadx=35)

    def ready(self):
        self.match.ready(self.state.active_player)
        self.notice,self.error="",False
        self.render()

    def playing(self):
        self.heading("Перебіг партії","")
        self.status_bar()
        legend=self.frame(self.body,PAPER)
        legend.pack(side="bottom",fill="x",pady=(8,0))
        for mark,label,color in [("━","Корабель",SHIP),("•","Промах",MUTED),("×","Влучання","#945B12"),("■","Потоплено",SUNK)]:
            self.label(legend,mark,18,color,True).pack(side="left",padx=(4,3))
            self.label(legend,label,14,MUTED).pack(side="left",padx=(0,12))
        row=self.frame(self.body,PAPER)
        row.pack(fill="both",expand=True)
        for i,(title,cells) in enumerate([("Ваше поле",self.state.own), ("Поле суперника",self.state.target)]):
            pane=self.frame(row,CARD,padx=8,pady=8,highlightthickness=1,highlightbackground=EDGE)
            pane.place(relx=.51*i,relwidth=.49,relheight=1)
            self.label(pane,title,19,bold=True).pack(anchor="w",padx=8)
            board=BoardView(pane,cells,self.face)
            board.pack(fill="both",expand=True)
            if i: self.target_board=board
            else: self.own_board=board

    def update_playing(self):
        if self.showing_miss:
            self.subtitle.configure(text="Промах")
            self.update_status("")
            self.target_board.set_action(None)
            self.target_board.set_cells(self.state.target)
            if self.timer is None:
                self.timer = self.root.after(MISS_DELAY, self.finish_miss)
            return
        bot_turn = self.mode == Mode.BOT and self.state.active_player == 2
        subtitle = f"Хід гравця {self.state.active_player}"
        if self.mode == Mode.BOT:
            subtitle = "Хід бота" if bot_turn else "Ваш хід"
        self.subtitle.configure(text=subtitle)
        self.update_status("Оберіть клітинку на полі суперника.")
        self.own_board.set_cells(self.state.own)
        self.target_board.set_cells(self.state.target)
        self.target_board.set_action(None if bot_turn else self.fire)
        if bot_turn and self.timer is None:
            self.timer = self.root.after(BOT_DELAY,self.bot_turn)

    def fire(self,cell):
        if self.showing_miss:
            return
        try:
            result=self.match.fire(self.state.active_player,cell)
            self.notice=f"{RESULT[result]} · рядок {cell[0]}, стовпець {cell[1]}."
            self.error=False
            if result == Shot.MISS:
                # The core already passed the turn. Keep only the shooter's view
                # on screen until they have seen the confirmed miss.
                row, col = cell
                self.state.target[(row-1)*10 + col-1] = Cell.MISS
                self.showing_miss = True
        except GameError as exc:
            self.notice,self.error=str(exc),True
        self.render()

    def finish_miss(self):
        self.timer = None
        self.showing_miss = False
        if self.mode == Mode.BOT:
            self.bot_turn()
        else:
            self.render()

    def bot_turn(self):
        self.timer=None
        result,cell=self.match.bot_step()
        self.notice=f"Бот · {RESULT[result].lower()} · рядок {cell[0]}, стовпець {cell[1]}."
        self.error=False
        self.render()


def main():
    if sys.platform == "win32":
        # Give Explorer the game's identity before Tk creates its first window.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Coursework.SeaBattle")
    root=tk.Tk()
    root.withdraw()
    try:
        dll=load_library()
    except (GameError,AttributeError) as exc:
        messagebox.showerror("Морський бій",str(exc),parent=root)
        root.destroy()
        return
    GameApp(root,dll)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
