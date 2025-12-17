'''
[TODO HACKATHON 5]
Try to mimic the menu_scene.py or game_scene.py to create this new scene
'''
import pygame as pg


# from src.interface.components import Checkbox
from src.utils import GameSettings
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, sound_manager, input_manager
from typing import override

class SettingScene(Scene):
    # Background Image
    background: BackgroundSprite
    # Buttons
    back_button: Button
    # 
    def __init__(self):
        super().__init__()
        self.background = BackgroundSprite("backgrounds/background1.png")

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        
        self.back_button = Button(
            "UI/button_back.png", "UI/button_back_hover.png",
            px - 150, py, 100, 100,
            lambda: scene_manager.change_scene("menu")
           
        )
 
        self.overlay_active = False  ####
    def _open_overlay(self):
        self.overlay_active = True

    def _close_overlay(self):
        self.overlay_active = False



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
            scene_manager.change_scene("game")
            return
        self.back_button.update(dt)
        # self.music_checkbox.update(dt)  ####
        # self.sfx_checkbox.update(dt)      ####

    @override
    def draw(self, screen: pg.Surface) -> None:
        self.background.draw(screen)
        self.back_button.draw(screen)



        dark_surface = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
        dark_surface.set_alpha(150)  # 透明度
        dark_surface.fill((0, 0, 0))
        screen.blit(dark_surface, (0, 0))


        # 畫中間的灰色視窗 overlay_box
        overlay_rect = pg.Rect(
            GameSettings.SCREEN_WIDTH // 2 - 250,    #####長
            GameSettings.SCREEN_HEIGHT // 2 - 175,   ####寬
            600, 350      ##距形的高與寬
        )
        pg.draw.rect(screen, (200, 200, 200), overlay_rect)  # 灰色底
        pg.draw.rect(screen, (255, 255, 255), overlay_rect, 4)  # 白色邊框
        #self.overlay_back_button.draw(screen)