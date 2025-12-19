from __future__ import annotations
import pygame as pg
from typing import Optional, Callable, List, Dict
from .component import UIComponent
from src.core.services import input_manager
from src.utils import Logger


class ChatOverlay(UIComponent):
    """Lightweight chat UI similar to Minecraft: toggle with a key, type, press Enter to send."""
    is_open: bool
    _input_text: str
    _cursor_timer: float
    _cursor_visible: bool
    _just_opened: bool
    _send_callback: Callable[[str], bool] | None    #  NOTE: This is a callable function, you need to give it a function that sends the message
    _get_messages: Callable[[int], list[dict]] | None # NOTE: This is a callable function, you need to give it a function that gets the messages
    _font_msg: pg.font.Font
    _font_input: pg.font.Font

    def __init__(
        self,
        send_callback: Callable[[str], bool] | None = None,
        get_messages: Callable[[int], list[dict]] | None = None,
        *,
        font_path: str = "assets/fonts/Minecraft.ttf"
    ) -> None:
        self.is_open = False
        self._input_text = ""
        self._cursor_timer = 0.0
        self._cursor_visible = True
        self._just_opened = False
        self._send_callback = send_callback
        self._get_messages = get_messages
        # Initialize fonts with fallback
        try:
            self._font_msg = pg.font.Font(font_path, 16)
            self._font_input = pg.font.Font(font_path, 18)
        except Exception:
            self._font_msg = pg.font.SysFont(None, 16)
            self._font_input = pg.font.SysFont(None, 18)

    def open(self) -> None:
        if not self.is_open:
            self.is_open = True
            self._cursor_timer = 0.0
            self._cursor_visible = True
            self._just_opened = True

    def close(self) -> None:
        self.is_open = False

    def _handle_typing(self) -> None:
        """
        # TODO TEXT INPUT HANDLING
        
        The goal of this section is simple:
        # Turn keyboard keys into characters that appear inside the chat box.

        ex: 
        # Letters
        shift = input_manager.key_down(pg.K_LSHIFT) or input_manager.key_down(pg.K_RSHIFT)
        for k in range(pg.K_a, pg.K_z + 1):
            if input_manager.key_pressed(k):
                ch = chr(ord('a') + (k - pg.K_a))
                self._input_text += (ch.upper() if shift else ch)

        # TODO
        # Enter to send. You can use the below code, just fill in the blanks.
        if input_manager.key_pressed(...) or input_manager.key_pressed(...):
            txt = self._input_text.strip()
            if txt and self._____:
                ok = False
                try:
                    ok = self.______(...) <- over here we need to send chat message, what function should we call?
                except Exception:
                    ok = False
                if ok:
                    self._input_text = ""
        """
        im = input_manager
        # Close on Escape
        if im.key_pressed(pg.K_ESCAPE):
            self.close()
            return

        # Backspace
        if im.key_pressed(pg.K_BACKSPACE):
            if self._input_text:
                self._input_text = self._input_text[:-1]
            return

        # Enter: send message
        if im.key_pressed(pg.K_RETURN):
            txt = self._input_text.strip()
            if txt and self._send_callback:
                try:
                    ok = self._send_callback(txt)
                except Exception:
                    ok = False
                if ok:
                    self._input_text = ""
            return

        # Letters
        shift = im.key_down(pg.K_LSHIFT) or im.key_down(pg.K_RSHIFT)
        for k in range(pg.K_a, pg.K_z + 1):
            if im.key_pressed(k):
                ch = chr(ord('a') + (k - pg.K_a))
                self._input_text += (ch.upper() if shift else ch)
                return

        # Numbers and common punctuation
        for k, ch in [
            (pg.K_0, '0'), (pg.K_1, '1'), (pg.K_2, '2'), (pg.K_3, '3'), (pg.K_4, '4'),
            (pg.K_5, '5'), (pg.K_6, '6'), (pg.K_7, '7'), (pg.K_8, '8'), (pg.K_9, '9'),
            (pg.K_SPACE, ' '), (pg.K_COMMA, ','), (pg.K_PERIOD, '.'), (pg.K_MINUS, '-'),
        ]:
            try:
                if im.key_pressed(k):
                    self._input_text += ch
                    return
            except Exception:
                continue

    def update(self, dt: float) -> None:
        if not self.is_open:
            return
        """
        # TODO
        # Close on Escape
        # if input_manager.key_pressed(...):
        #     self.close()
        #     return
        """
        # Typing
        if self._just_opened:
            self._just_opened = False
        else:
            self._handle_typing()
        # Cursor blink
        self._cursor_timer += dt
        if self._cursor_timer >= 0.5:
            self._cursor_timer = 0.0
            self._cursor_visible = not self._cursor_visible

    def draw(self, screen: pg.Surface) -> None:
        # 只在 is_open 時顯示聊天內容和輸入框
        if not self.is_open:
            return
        msgs = self._get_messages(8) if self._get_messages else []
        sw, sh = screen.get_size()
        # 聊天框左下角，寬度更大，高度更高
        x = 10
        y = sh - 220  # 提高聊天框高度
        container_w = max(400, int((sw - 40) * 0.7))  # 更寬
        container_h = 180  # 更高
        # Draw background for messages
        if msgs:
            bg = pg.Surface((container_w, container_h), pg.SRCALPHA)
            bg.fill((0, 0, 0, 90))
            _ = screen.blit(bg, (x, y))
            # Render last messages
            lines = list(msgs)[-10:]
            draw_y = y + 12
            for m in lines:
                sender = str(m.get("from", ""))
                text = str(m.get("text", ""))
                surf = self._font_msg.render(f"{sender}: {text}", True, (255, 255, 255))
                _ = screen.blit(surf, (x + 16, draw_y))
                draw_y += surf.get_height() + 6
        # Input box
        box_h = 38  # 更高
        box_w = container_w  # 跟聊天框一樣寬
        box_y = y + container_h - box_h - 8
        # Background box
        bg2 = pg.Surface((box_w, box_h), pg.SRCALPHA)
        bg2.fill((0, 0, 0, 180))
        _ = screen.blit(bg2, (x, box_y))
        # Text
        txt = self._input_text
        try:
            text_surf = self._font_input.render(txt, True, (255, 255, 255))
        except Exception:
            text_surf = pg.Surface((0, 0))
        _ = screen.blit(text_surf, (x + 14, box_y + 8))
        # Caret
        if self._cursor_visible:
            cx = x + 14 + text_surf.get_width() + 2
            cy = box_y + 10
            pg.draw.rect(screen, (255, 255, 255), pg.Rect(cx, cy, 2, box_h - 18))