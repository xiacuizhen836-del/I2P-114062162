from __future__ import annotations
import pygame as pg
from typing import override
from src.sprites import Animation
from src.utils import Position, PositionCamera, Direction, GameSettings
from src.core import GameManager


class Entity:
    animation: Animation
    direction: Direction
    position: Position
    game_manager: GameManager
    
    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        # Sprite is only for debug, need to change into animations
        self.animation = Animation(
            "character/ow1.png", ["down", "left", "right", "up"], 4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )
        
        self.position = Position(x, y)
        self.direction = Direction.DOWN
        self.animation.update_pos(self.position)
        self.game_manager = game_manager

    def update(self, dt: float) -> None:
        self.animation.update_pos(self.position)
        #self.animation.update(dt)
        self.animation.set_direction(self.direction.value)#明確告訴動畫方向
        # 只有在移動時才更新動畫
        if moving:
            self.animation.update(dt)
        else:
            # 停在第一幀（idle）
            self.animation.reset_frame()
        
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        self.animation.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            self.animation.draw_hitbox(screen, camera)
        
    @staticmethod
    def _snap_to_grid(value: float) -> int:
        return round(value / GameSettings.TILE_SIZE) * GameSettings.TILE_SIZE
    
    @property
    def camera(self) -> PositionCamera:
        '''
        [TODO HACKATHON 3]
        Implement the correct algorithm of player camera
        '''
        # 讓鏡頭中心對準玩家位置
        camera_x = self.position.x - GameSettings.SCREEN_WIDTH // 2
        camera_y = self.position.y - GameSettings.SCREEN_HEIGHT // 2

        # 限制鏡頭不超出地圖邊界
        map_pixel_width = self.game_manager.current_map.pixel_width
        map_pixel_height = self.game_manager.current_map.pixel_height

        camera_x = max(0, min(camera_x, map_pixel_width - GameSettings.SCREEN_WIDTH))
        camera_y = max(0, min(camera_y, map_pixel_height - GameSettings.SCREEN_HEIGHT))


        return PositionCamera(int(self.position.x), int(self.position.y))
        
    def to_dict(self) -> dict[str, object]:
        return {
            "x": self.position.x / GameSettings.TILE_SIZE,
            "y": self.position.y / GameSettings.TILE_SIZE,
        }
        
    @classmethod
    def from_dict(cls, data: dict[str, float | int], game_manager: GameManager) -> Entity:
        x = float(data["x"])
        y = float(data["y"])
        return cls(x * gs.TILE_SIZE, y * GameSettings.TILE_SIZE, game_manager)
        