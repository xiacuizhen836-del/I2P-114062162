import pygame as pg

from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager
from typing import override

class MenuScene(Scene):
    # Background Image
    background: BackgroundSprite
    # Buttons
    play_button: Button
    setting_button:Button #
    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        self.play_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            px + 50, py, 100, 100,
            lambda: scene_manager.start_center_open_transition("game", duration=2.0)
        )
        self.setting_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            px - 150, py, 100, 100,
            lambda: scene_manager.change_scene("setting")
        )
        
    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 101 Opening (Part 1).ogg")
        pass

    @override
    def exit(self) -> None:
        pass

    @override
    def update(self, dt: float) -> None:
        if input_manager.key_pressed(pg.K_SPACE):
            scene_manager.start_center_open_transition("game", duration=2.0)
            return
        self.play_button.update(dt)
        self.setting_button.update(dt)
    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)
        # 在畫面中央橫向排列三張精靈圖
        try:
            sprite_names = ["menusprite3.png", "menusprite9.png", "menusprite14.png"]
            sprites = [pg.image.load(f"assets/images/menu_sprites/{name}").convert_alpha() for name in sprite_names]
            sprite_size = (120, 120)
            sprites = [pg.transform.scale(s, sprite_size) for s in sprites]
            total_width = sprite_size[0] * 3 + 40 * 2  # 兩個間距 40px
            start_x = (GameSettings.SCREEN_WIDTH - total_width) // 2
            y = GameSettings.SCREEN_HEIGHT // 2 - sprite_size[1] // 2
            for i, s in enumerate(sprites):
                x = start_x + i * (sprite_size[0] + 40)
                screen.blit(s, (x, y))
        except Exception:
            pass
        # 畫 Banner 圖片於中上方（修正路徑）
        try:
            banner_img = pg.image.load("assets/images/UI/UI_Flat_Banner02a.png").convert_alpha()
            # 將 Banner 寬度再加長（例如 1000 像素）
            banner_img = pg.transform.scale(banner_img, (1000, 120))
            banner_rect = banner_img.get_rect(midtop=(GameSettings.SCREEN_WIDTH // 2, 60))
            screen.blit(banner_img, banner_rect)
            # 在 Banner 上畫字，改用 Comic Sans MS 字型，並確保字母間距正常
            font = pg.font.SysFont("Comic Sans MS", 44, bold=True)
            text_str = "welcome to the momster world!"
            text = font.render(text_str, True, (40, 40, 40))
            text_rect = text.get_rect(center=(banner_rect.centerx, banner_rect.centery - 5))
            # 若文字寬度大於圖片，則縮小字型
            if text_rect.width > banner_rect.width - 60:
                font_small = pg.font.SysFont("Comic Sans MS", 34, bold=True)
                text = font_small.render(text_str, True, (40, 40, 40))
                text_rect = text.get_rect(center=(banner_rect.centerx, banner_rect.centery - 5))
            screen.blit(text, text_rect)
        except Exception:
            pass
        self.play_button.draw(screen)
        self.setting_button.draw(screen)
