import pygame as pg
from src.core.services import sound_manager

class Checkbox:
    def __init__(self, x, y, label, checked=False, callback=None):
        self.x = x
        self.y = y
        self.size = 30
        self.label = label
        self.checked = checked
        self.callback = callback
        self.font = pg.font.SysFont(None, 24)
        self._was_pressed = False  # 記錄上一幀是否按下滑鼠

    def update(self, dt):
        mouse_pressed = pg.mouse.get_pressed()[0]  # 左鍵
        mouse_pos = pg.mouse.get_pos()
        rect = pg.Rect(self.x, self.y, self.size, self.size)
        if mouse_pressed and not self._was_pressed and rect.collidepoint(mouse_pos):
            self.checked = not self.checked
            if self.callback:
                self.callback(self.checked)
        self._was_pressed = mouse_pressed

    def draw(self, screen):
        if "Sound" in self.label and sound_manager.current_bgm:
            color = (0, 200, 0) if sound_manager.current_bgm.get_volume() > 0 else (200, 0, 0)
        else:
            color = (0, 200, 0) if self.checked else (200, 0, 0)
        pg.draw.rect(screen, color, (self.x, self.y, self.size, self.size))
        text_surf = self.font.render(self.label, True, (0, 0, 0))
        screen.blit(text_surf, (self.x + self.size + 5, self.y))

class Slider:
    def __init__(self, x, y, width, min_val=0, max_val=100, initial_val=100, callback=None):
        self.x = x
        self.y = y
        self.width = width
        self.height = 20
        self.min_val = min_val
        self.max_val = max_val
        self.value = initial_val
        self.callback = callback
        self._was_pressed = False

    def update(self, dt):
        mouse_pressed = pg.mouse.get_pressed()[0]
        mouse_pos = pg.mouse.get_pos()
        rect = pg.Rect(self.x, self.y, self.width, self.height)
        if mouse_pressed and rect.collidepoint(mouse_pos):
            relative_x = max(0, min(self.width, mouse_pos[0] - self.x))
            self.value = int(relative_x / self.width * (self.max_val - self.min_val) + self.min_val)
            if self.callback:
                self.callback(self.value)
        self._was_pressed = mouse_pressed

    def draw(self, screen):
        pg.draw.rect(screen, (150, 150, 150), (self.x, self.y + self.height//2 - 2, self.width, 4))
        knob_x = self.x + (self.value - self.min_val) / (self.max_val - self.min_val) * self.width
        pg.draw.circle(screen, (0, 200, 0), (int(knob_x), self.y + self.height//2), 10)
        font = pg.font.SysFont(None, 24)
        text_surf = font.render(f"{self.value}", True, (0, 0, 0))
        screen.blit(text_surf, (self.x + self.width + 10, self.y))
