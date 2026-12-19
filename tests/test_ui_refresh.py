"""Regression tests for in-place updates in the Windows Tk interface."""
from pathlib import Path
import sys
import time
import tkinter as tk
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import Cell, Mode, Phase, Strategy, load_library
from game import GameApp


class UIRefreshTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = GameApp(self.root, load_library())
        self.addCleanup(self.app.close)
        self.root.geometry("810x550")
        self.root.update()
        self.seed = patch("engine.randbits", return_value=47)
        self.seed.start()
        self.addCleanup(self.seed.stop)

    def click_cell(self, board, cell):
        self.root.update_idletasks()
        x, y = board.position(cell)
        board.event_generate("<Button-1>", x=round(x), y=round(y))
        self.root.update_idletasks()

    def wait_for_ui(self, condition):
        deadline = time.monotonic() + 3
        while not condition() and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.005)
        self.assertTrue(condition())

    def test_button_feedback_preserves_layout_and_release_behaviour(self):
        local = self.app.mode_buttons[Mode.LOCAL]
        bot = self.app.mode_buttons[Mode.BOT]
        positions = [b.winfo_geometry() for b in (local, bot)]
        local.event_generate("<Enter>")
        self.assertTrue(local.instate(["active"]))
        local.event_generate("<ButtonPress-1>", x=20, y=15)
        self.root.update_idletasks()
        self.assertTrue(local.instate(["pressed"]))
        self.assertEqual([b.winfo_geometry() for b in (local, bot)], positions)
        self.assertEqual(self.app.mode, Mode.BOT)

        # Dragging out and releasing cancels the original press.
        local.event_generate("<Leave>", state=0x0100)
        local.event_generate("<ButtonRelease-1>", x=-3, y=15)
        self.assertEqual(self.app.mode, Mode.BOT)
        local.event_generate("<Enter>")
        local.event_generate("<ButtonPress-1>", x=20, y=15)
        local.event_generate("<ButtonRelease-1>", x=20, y=15)
        self.assertEqual(self.app.mode, Mode.LOCAL)
        self.assertTrue(local.instate(["selected", "!pressed"]))
        bot.focus_force()
        self.root.update()
        bot.event_generate("<Tab>")
        self.root.update()
        self.assertIs(self.root.focus_get(), local)
        self.assertTrue(local.instate(["focus", "alternate"]))
        local.event_generate("<ButtonPress-1>", x=20, y=15)
        self.assertTrue(local.instate(["focus", "pressed", "!alternate"]))
        local.event_generate("<ButtonRelease-1>", x=20, y=15)
        local.event_generate("<Shift-Tab>")
        self.root.update()
        self.assertIs(self.root.focus_get(), bot)
        self.assertTrue(bot.instate(["focus", "alternate"]))
        bot.event_generate("<KeyPress-Return>")
        self.assertEqual(self.app.mode, Mode.BOT)

        self.app.start()
        self.root.update()
        confirm = self.app.confirm_button
        self.assertTrue(confirm.instate(["disabled"]))
        confirm.event_generate("<ButtonPress-1>", x=20, y=15)
        self.assertFalse(confirm.instate(["pressed"]))
        confirm.event_generate("<ButtonRelease-1>", x=20, y=15)
        self.assertEqual(self.app.state.phase, Phase.PLACEMENT)

    def test_menu_and_placement_keep_widgets_and_unchanged_cells(self):
        app = self.app
        menu = app.body
        app.mode_buttons[Mode.LOCAL].invoke()
        self.assertFalse(app.strategy_panel.winfo_manager())
        app.mode_buttons[Mode.BOT].invoke()
        app.strategy_buttons[Strategy.RANDOM].invoke()
        self.assertIs(app.body, menu)
        self.assertTrue(app.strategy_panel.winfo_manager())
        self.assertEqual(app.strategy, Strategy.RANDOM)

        app.start()
        board = app.own_board
        self.click_cell(board, (1, 1))
        hull = board.find_withtag("cell-0")
        grid = board.find_all()[0]
        self.assertTrue(hull)
        app.direction_buttons[1].invoke()
        self.click_cell(board, (4, 3))
        self.assertEqual(board.find_withtag("cell-0"), hull)
        self.click_cell(board, (4, 3))
        self.assertIn((6, 3), board.selected)
        app.choose_direction(0)
        self.click_cell(board, (7, 2))
        self.assertFalse(board.find_withtag("cell-32"))
        self.assertEqual(board.cells[61], Cell.SHIP)
        self.click_cell(board, (7, 2))
        app.remove_ship()
        self.assertFalse(board.selected)
        self.assertEqual(board.cells[61], Cell.WATER)
        app.auto_place()
        self.assertIs(app.own_board, board)
        self.assertEqual(board.find_all()[0], grid)
        self.assertEqual(str(app.confirm_button["state"]), "normal")

    def test_local_hits_keep_boards_and_handoff_removes_them(self):
        app = self.app
        app.choose_mode(Mode.LOCAL)
        app.start()
        app.auto_place()
        first_water = next((i//10+1, i%10+1) for i, cell in enumerate(app.state.own) if cell == Cell.WATER)
        app.confirm()
        app.ready()
        app.auto_place()
        cells = tuple(app.state.own)
        decks = [(i//10+1, i%10+1) for i, cell in enumerate(cells) if cell == Cell.SHIP]
        water = next((i//10+1, i%10+1) for i, cell in enumerate(cells) if cell == Cell.WATER)
        app.confirm()
        app.ready()
        board, own = app.target_board, app.own_board
        self.click_cell(board, decks[0])
        marks = board.find_all()
        self.click_cell(board, decks[0])
        self.assertTrue(app.error)
        self.assertEqual(board.find_all(), marks)
        self.assertIs(app.own_board, own)
        self.assertIs(app.target_board, board)
        fired_at = time.monotonic()
        self.click_cell(board, water)
        self.assertTrue(app.showing_miss)
        self.assertEqual(app.state.viewer, 1)
        self.assertEqual(app.state.phase, Phase.PLAYING)
        self.assertEqual(app.match.view().phase, Phase.HANDOFF)
        self.assertEqual(board.cells[(water[0]-1)*10 + water[1]-1], Cell.MISS)
        self.assertIn("Промах", app.status["text"])
        self.assertIsNone(board.action)
        before = board.cells
        self.click_cell(board, decks[1])
        self.assertEqual(board.cells, before)
        self.wait_for_ui(lambda: app.state.phase == Phase.HANDOFF)
        self.assertGreaterEqual(time.monotonic() - fired_at, .5)
        self.assertFalse(board.winfo_exists())
        self.assertFalse(own.winfo_exists())
        self.assertIsNone(app.target_board)
        self.assertEqual(set(app.state.target) | set(app.state.own), {Cell.HIDDEN})
        app.ready()
        self.assertEqual(app.state.viewer, 2)
        self.assertEqual(set(app.target_board.cells), {Cell.UNKNOWN})
        self.click_cell(app.target_board, first_water)
        self.assertEqual(app.state.viewer, 2)
        self.wait_for_ui(lambda: app.state.phase == Phase.HANDOFF)
        app.ready()
        for deck in decks[1:]:
            self.click_cell(app.target_board, deck)
        self.assertEqual(app.state.phase, Phase.FINISHED)
        self.assertEqual(app.state.winner, 1)
        app.menu(False)
        self.assertIsNone(app.state)
        self.assertTrue(app.mode_buttons[Mode.LOCAL].winfo_exists())

    def test_bot_timer_keeps_boards_and_blocks_clicks_between_turns(self):
        app = self.app
        app.start()
        app.auto_place()
        app.confirm()
        board, own = app.target_board, app.own_board
        with patch("game.BOT_DELAY", 15), patch("game.MISS_DELAY", 60):
            for i in range(100):
                self.click_cell(board, (i//10+1, i%10+1))
                if app.showing_miss:
                    break
            self.assertTrue(app.showing_miss)
            self.assertEqual(app.state.viewer, 1)
            self.assertEqual(app.subtitle["text"], "Промах")
            self.assertIn(Cell.MISS, board.cells)
            timer = app.timer
            self.assertIsNotNone(timer)
            app.render()
            self.assertEqual(app.timer, timer)
            before = tuple(app.state.target)
            self.click_cell(board, (10, 10))
            self.assertEqual(tuple(app.state.target), before)
            with patch("game.messagebox.askyesno", return_value=False):
                app.menu()
            self.assertTrue(app.showing_miss)
            self.wait_for_ui(lambda: not app.showing_miss and app.state.active_player == 1)
        self.assertEqual(app.state.active_player, 1)
        self.assertIsNone(app.timer)
        self.assertIs(app.target_board, board)
        self.assertIs(app.own_board, own)
        self.assertEqual(board.action, app.fire)
        self.assertIn(Cell.MISS, own.cells)

    def test_leaving_during_miss_cancels_the_pending_turn(self):
        app = self.app
        app.start()
        app.auto_place()
        app.confirm()
        for i in range(100):
            self.click_cell(app.target_board, (i//10+1, i%10+1))
            if app.showing_miss:
                break
        pending = app.timer
        self.assertIsNotNone(pending)
        app.menu(False)
        app.start()
        self.assertNotIn(pending, self.root.tk.call("after", "info"))
        self.assertFalse(app.showing_miss)
        self.assertEqual(app.state.phase, Phase.PLACEMENT)


if __name__ == "__main__":
    unittest.main()
