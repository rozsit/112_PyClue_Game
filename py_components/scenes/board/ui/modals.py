
import pygame
from ....utils import render_text
from ....models import Category, Card, Suspect, Weapon, Room


# ---------- Shared UI helpers ----------

def _draw_panel(screen, rect, title:str):
    """Draw centered modal panel with backdrop and soft shadow."""
    sw, sh = screen.get_size()
    # Backdrop (lighter dim so HUD stays readable)
    dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 140))
    screen.blit(dim, (0, 0))

    # Soft shadow
    shadow = rect.inflate(12, 12)
    pygame.draw.rect(screen, (0, 0, 0, 60), shadow, border_radius=12)

    # Panel
    pygame.draw.rect(screen, (34, 37, 45), rect, border_radius=12)
    pygame.draw.rect(screen, (150, 150, 170), rect, width=2, border_radius=12)

    # Title
    title_surf = render_text(title, font_size=26)
    screen.blit(title_surf, title_surf.get_rect(midtop=(rect.centerx, rect.top + 14)))


def _draw_button(screen, rect: pygame.Rect, label: str, base=(100,170,120), enabled=True):
    col = base if enabled else (85, 95, 100)
    pygame.draw.rect(screen, col, rect, border_radius=10)
    pygame.draw.rect(screen, (35, 37, 44), rect, width=2, border_radius=10)
    txt = render_text(label, font_size=20)
    screen.blit(txt, txt.get_rect(center=rect.center))


def _draw_label_value_row(screen, x, y, label: str, value: str, w, label_w=140):
    lab = render_text(label, font_size=20, color=(200, 205, 215))
    val = render_text(value, font_size=22)
    screen.blit(lab, (x, y))
    screen.blit(val, (x + label_w, y))
    return max(lab.get_height(), val.get_height())


# ---------- Suggestion Modal ----------

class SuggestionModal:
    """Pick suspect + weapon; room is locked to current room."""
    def __init__(self):
        self.visible = False
        self.rect = pygame.Rect(0, 0, 560, 320)
        self.btn_ok = pygame.Rect(0, 0, 120, 40)
        self.btn_cancel = pygame.Rect(0, 0, 120, 40)
        self.current_room = "Room"
        # selections
        self.sel_s_idx = 0
        self.sel_w_idx = 0
        # nav buttons
        self.btn_prev_s = pygame.Rect(0, 0, 36, 36)
        self.btn_next_s = pygame.Rect(0, 0, 36, 36)
        self.btn_prev_w = pygame.Rect(0, 0, 36, 36)
        self.btn_next_w = pygame.Rect(0, 0, 36, 36)

    def open(self, screen_size, current_room_name:str="Room"):
        sw, sh = screen_size
        self.rect.center = (sw//2, sh//2)
        self.current_room = current_room_name
        self.visible = True

    def close(self):
        self.visible = False

    def _layout(self):
        x, y, w, h = self.rect
        pad = 20
        row_y = y + 60

        # Suspect row, with prev/next
        name_w = w - pad*2 - 100
        self.btn_prev_s.topleft = (x + pad, row_y)
        self.btn_prev_s.size = (36, 36)
        self.btn_next_s.topright = (x + w - pad, row_y)
        self.btn_next_s.size = (36, 36)
        self._suspect_name_pos = (x + pad + 44, row_y + 6)

        row_y += 48

        # Weapon row
        self.btn_prev_w.topleft = (x + pad, row_y)
        self.btn_prev_w.size = (36, 36)
        self.btn_next_w.topright = (x + w - pad, row_y)
        self.btn_next_w.size = (36, 36)
        self._weapon_name_pos = (x + pad + 44, row_y + 6)

        row_y += 56

        # Room row (locked)
        self._room_label_pos = (x + pad, row_y + 6)
        self._room_value_pos = (x + 140, row_y + 4)

        # Buttons
        self.btn_ok.center = (x + w//2 - 80, y + h - 50)
        self.btn_cancel.center = (x + w//2 + 80, y + h - 50)

    def handle_event(self, event):
        if not self.visible:
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if self.btn_prev_s.collidepoint(mx, my):
                self.sel_s_idx = (self.sel_s_idx - 1) % len(Suspect)
            elif self.btn_next_s.collidepoint(mx, my):
                self.sel_s_idx = (self.sel_s_idx + 1) % len(Suspect)
            elif self.btn_prev_w.collidepoint(mx, my):
                self.sel_w_idx = (self.sel_w_idx - 1) % len(Weapon)
            elif self.btn_next_w.collidepoint(mx, my):
                self.sel_w_idx = (self.sel_w_idx + 1) % len(Weapon)
            elif self.btn_ok.collidepoint(mx, my):
                return "ok"
            elif self.btn_cancel.collidepoint(mx, my):
                return "cancel"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "ok"
            if event.key == pygame.K_ESCAPE:
                return "cancel"
        return None

    def get_cards(self):
        s = list(Suspect)[self.sel_s_idx]
        w = list(Weapon)[self.sel_w_idx]
        r = next((r for r in Room if r.value == self.current_room), None)
        # Fallback if current room label doesn't match Enum value
        if r is None:
            try:
                r = Room[self.current_room.replace(" ", "_").upper()]
            except Exception:
                r = list(Room)[0]
        return Card(Category.SUSPECT, s.value), Card(Category.WEAPON, w.value), Card(Category.ROOM, r.value)

    def draw(self, screen):
        if not self.visible:
            return
        self._layout()
        _draw_panel(screen, self.rect, "Make Suggestion")

        # Labels
        x, y, w, h = self.rect
        pad = 20
        # Suspect row
        _draw_button(screen, self.btn_prev_s, "<", base=(120,130,150))
        _draw_button(screen, self.btn_next_s, ">", base=(120,130,150))
        sus_name = render_text(list(Suspect)[self.sel_s_idx].value, font_size=22)
        screen.blit(sus_name, self._suspect_name_pos)

        # Weapon row
        _draw_button(screen, self.btn_prev_w, "<", base=(120,130,150))
        _draw_button(screen, self.btn_next_w, ">", base=(120,130,150))
        wep_name = render_text(list(Weapon)[self.sel_w_idx].value, font_size=22)
        screen.blit(wep_name, self._weapon_name_pos)

        # Room (locked to current)
        lab = render_text("Room:", font_size=20, color=(200,205,215))
        room_s = render_text(self.current_room, font_size=22)
        screen.blit(lab, self._room_label_pos)
        screen.blit(room_s, self._room_value_pos)

        # Buttons
        _draw_button(screen, self.btn_ok, "OK", base=(100, 170, 120))
        _draw_button(screen, self.btn_cancel, "Cancel", base=(180, 100, 100))


# ---------- Accusation Modal ----------

class AccusationModal:
    """Pick suspect + weapon + room."""
    def __init__(self):
        self.visible = False
        self.rect = pygame.Rect(0, 0, 600, 380)
        self.btn_ok = pygame.Rect(0, 0, 120, 40)
        self.btn_cancel = pygame.Rect(0, 0, 120, 40)

        # selections
        self.sel_s_idx = 0
        self.sel_w_idx = 0
        self.sel_r_idx = 0

        # nav buttons
        self.btn_prev_s = pygame.Rect(0, 0, 36, 36)
        self.btn_next_s = pygame.Rect(0, 0, 36, 36)
        self.btn_prev_w = pygame.Rect(0, 0, 36, 36)
        self.btn_next_w = pygame.Rect(0, 0, 36, 36)
        self.btn_prev_r = pygame.Rect(0, 0, 36, 36)
        self.btn_next_r = pygame.Rect(0, 0, 36, 36)

    def open(self, screen_size):
        sw, sh = screen_size
        self.rect.center = (sw//2, sh//2)
        self.visible = True

    def close(self):
        self.visible = False

    def _layout(self):
        x, y, w, h = self.rect
        pad = 20
        row_y = y + 60

        # Suspect row
        self.btn_prev_s.topleft = (x + pad, row_y)
        self.btn_prev_s.size = (36, 36)
        self.btn_next_s.topright = (x + w - pad, row_y)
        self.btn_next_s.size = (36, 36)
        self._suspect_name_pos = (x + pad + 44, row_y + 6)

        row_y += 56

        # Weapon row
        self.btn_prev_w.topleft = (x + pad, row_y)
        self.btn_prev_w.size = (36, 36)
        self.btn_next_w.topright = (x + w - pad, row_y)
        self.btn_next_w.size = (36, 36)
        self._weapon_name_pos = (x + pad + 44, row_y + 6)

        row_y += 56

        # Room row
        self.btn_prev_r.topleft = (x + pad, row_y)
        self.btn_prev_r.size = (36, 36)
        self.btn_next_r.topright = (x + w - pad, row_y)
        self.btn_next_r.size = (36, 36)
        self._room_name_pos = (x + pad + 44, row_y + 6)

        # Buttons
        self.btn_ok.center = (x + w//2 - 80, y + h - 56)
        self.btn_cancel.center = (x + w//2 + 80, y + h - 56)

    def handle_event(self, event):
        if not self.visible:
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if self.btn_prev_s.collidepoint(mx, my):
                self.sel_s_idx = (self.sel_s_idx - 1) % len(Suspect)
            elif self.btn_next_s.collidepoint(mx, my):
                self.sel_s_idx = (self.sel_s_idx + 1) % len(Suspect)
            elif self.btn_prev_w.collidepoint(mx, my):
                self.sel_w_idx = (self.sel_w_idx - 1) % len(Weapon)
            elif self.btn_next_w.collidepoint(mx, my):
                self.sel_w_idx = (self.sel_w_idx + 1) % len(Weapon)
            elif self.btn_prev_r.collidepoint(mx, my):
                self.sel_r_idx = (self.sel_r_idx - 1) % len(Room)
            elif self.btn_next_r.collidepoint(mx, my):
                self.sel_r_idx = (self.sel_r_idx + 1) % len(Room)
            elif self.btn_ok.collidepoint(mx, my):
                return "ok"
            elif self.btn_cancel.collidepoint(mx, my):
                return "cancel"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "ok"
            if event.key == pygame.K_ESCAPE:
                return "cancel"
        return None

    def get_cards(self):
        s = list(Suspect)[self.sel_s_idx]
        w = list(Weapon)[self.sel_w_idx]
        r = list(Room)[self.sel_r_idx]
        return Card(Category.SUSPECT, s.value), Card(Category.WEAPON, w.value), Card(Category.ROOM, r.value)

    def draw(self, screen):
        if not self.visible:
            return
        self._layout()
        _draw_panel(screen, self.rect, "Make Accusation")

        # Rows
        sus_name = render_text(list(Suspect)[self.sel_s_idx].value, font_size=22)
        wep_name = render_text(list(Weapon)[self.sel_w_idx].value, font_size=22)
        room_name = render_text(list(Room)[self.sel_r_idx].value, font_size=22)

        _draw_button(screen, self.btn_prev_s, "<", base=(120,130,150))
        _draw_button(screen, self.btn_next_s, ">", base=(120,130,150))
        screen.blit(sus_name, self._suspect_name_pos)

        _draw_button(screen, self.btn_prev_w, "<", base=(120,130,150))
        _draw_button(screen, self.btn_next_w, ">", base=(120,130,150))
        screen.blit(wep_name, self._weapon_name_pos)

        _draw_button(screen, self.btn_prev_r, "<", base=(120,130,150))
        _draw_button(screen, self.btn_next_r, ">", base=(120,130,150))
        screen.blit(room_name, self._room_name_pos)

        _draw_button(screen, self.btn_ok, "OK", base=(100, 170, 120))
        _draw_button(screen, self.btn_cancel, "Cancel", base=(180, 100, 100))


# ---------- Disprove Modal ----------

class DisproveModal:
    """Shown to human disprover. Presents list of candidate card names to show."""
    def __init__(self):
        self.visible = False
        self.rect = pygame.Rect(0, 0, 560, 360)
        self.btn_show = pygame.Rect(0, 0, 140, 40)
        self.btn_cancel = pygame.Rect(0, 0, 120, 40)
        self.options: list[str] = []
        self.sel_idx = 0

    def open_for(self, options: list[str], screen_size):
        self.options = list(options) if options else []
        self.sel_idx = 0
        sw, sh = screen_size
        self.rect.center = (sw//2, sh//2)
        self.visible = True

    def close(self):
        self.visible = False

    def selected(self) -> str | None:
        if 0 <= self.sel_idx < len(self.options):
            return self.options[self.sel_idx]
        return None

    def handle_event(self, event):
        if not self.visible:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                return "show"
            if event.key == pygame.K_ESCAPE:
                return "cancel"
            if event.key in (pygame.K_UP, pygame.K_w):
                self.sel_idx = (self.sel_idx - 1) % max(1, len(self.options))
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.sel_idx = (self.sel_idx + 1) % max(1, len(self.options))
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            # Click on item
            x, y, w, h = self.rect
            list_top = y + 70
            line_h = 28
            if x + 20 <= mx <= x + w - 20:
                if list_top <= my <= list_top + line_h * len(self.options):
                    idx = (my - list_top) // line_h
                    idx = int(idx)
                    if 0 <= idx < len(self.options):
                        self.sel_idx = idx
                        return None
            if self.btn_show.collidepoint(mx, my):
                return "show"
            if self.btn_cancel.collidepoint(mx, my):
                return "cancel"
        return None

    def draw(self, screen, disprover_name: str = "Player"):
        if not self.visible:
            return
        _draw_panel(screen, self.rect, f"Disprove ({disprover_name})")
        x, y, w, h = self.rect

        # Instructions
        info = render_text("Choose one card to show:", font_size=20, color=(200,205,215))
        screen.blit(info, (x + 20, y + 54))

        # List box
        list_rect = pygame.Rect(x + 16, y + 70, w - 32, h - 150)
        pygame.draw.rect(screen, (40, 44, 54), list_rect, border_radius=8)
        pygame.draw.rect(screen, (120, 125, 140), list_rect, width=2, border_radius=8)

        # Items
        line_h = 28
        draw_y = list_rect.top + 8
        for i, name in enumerate(self.options):
            is_sel = (i == self.sel_idx)
            if is_sel:
                pygame.draw.rect(screen, (75, 90, 115), (list_rect.left+4, draw_y-2, list_rect.w-8, line_h), border_radius=6)
            txt = render_text(name, font_size=20)
            screen.blit(txt, (list_rect.left + 10, draw_y))
            draw_y += line_h

        # Buttons
        self.btn_show.center = (x + w//2 - 90, y + h - 56)
        self.btn_show.size = (140, 40)
        self.btn_cancel.center = (x + w//2 + 90, y + h - 56)
        self.btn_cancel.size = (120, 40)

        _draw_button(screen, self.btn_show, "Show Card", base=(100,170,120), enabled=len(self.options) > 0)
        _draw_button(screen, self.btn_cancel, "Cancel", base=(180,100,100))


# ---------- Human Eliminated Modal ----------

class HumanEliminatedModal:
    """Ask whether to return to main menu or let CPUs finish the game."""
    def __init__(self):
        self.visible = False
        self.rect = pygame.Rect(0, 0, 600, 280)
        self.btn_menu = pygame.Rect(0, 0, 200, 44)
        self.btn_auto = pygame.Rect(0, 0, 260, 44)
        self.msg_lines = [
            "You made a wrong accusation and have been eliminated.",
            "What would you like to do next?"
        ]

    def open(self, screen_size):
        sw, sh = screen_size
        self.rect.center = (sw//2, sh//2)
        self.visible = True

    def close(self):
        self.visible = False

    def handle_event(self, event):
        if not self.visible:
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if self.btn_menu.collidepoint(mx, my):
                return "menu"
            if self.btn_auto.collidepoint(mx, my):
                return "autoplay"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_1:
                return "menu"
            if event.key == pygame.K_2:
                return "autoplay"
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                # default to menu on return/esc
                return "menu"
        return None

    def draw(self, screen):
        if not self.visible:
            return
        _draw_panel(screen, self.rect, "Eliminated")

        x, y, w, h = self.rect
        # Message
        y_text = y + 68
        for line in self.msg_lines:
            surf = render_text(line, font_size=20)
            screen.blit(surf, surf.get_rect(centerx=x + w//2, top=y_text))
            y_text += 26

        # Buttons centered
        self.btn_menu.center = (x + w//2 - 140, y + h - 60)
        self.btn_auto.center = (x + w//2 + 130, y + h - 60)

        _draw_button(screen, self.btn_menu, "Return to Main Menu", base=(180, 100, 100))
        _draw_button(screen, self.btn_auto, "Let CPUs Finish the Game", base=(100,170,120))
