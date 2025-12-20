from __future__ import annotations
import pygame as pg
from src.utils.definition import Direction
from .entity import Entity
try:
    from src.core.services import input_manager
except ImportError:
    from src.core.managers import input_manager
from src.utils import Position, PositionCamera, GameSettings, Logger
from src.core import GameManager
import math
from typing import override
from src.core.services import scene_manager   ##新增為碰草地


class Player(Entity):
    speed: float = 4.0 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)

    @override
    def update(self, dt: float) -> None:
        moving = False
        new_direction = self.direction

        dis = Position(0, 0)
        '''
        [TODO HACKATHON 2]
        Calculate the distance change, and then normalize the distance
        


        [TODO HACKATHON 4]
        Check if there is collision, if so try to make the movement smooth
        Hint #1 : use entity.py _snap_to_grid function or create a similar function
        Hint #2 : Beware of glitchy teleportation, you must do
                    1. Update X
                    2. If collide, snap to grid
                    3. Update Y
                    4. If collide, snap to grid
                  instead of update both x, y, then snap to grid
        
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dis.x -= ...
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dis.x += ...
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dis.y -= ...
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dis.y += ...
        
        self.position = ...
        '''
        # 檢查是否按住 Ctrl 鍵
        ctrl_down = input_manager.key_down(pg.K_LCTRL) or input_manager.key_down(pg.K_RCTRL)
        move_speed = self.speed * (2.0 if ctrl_down else 1.0)
        if ctrl_down:
            Logger.debug(f"[Ctrl] Move speed: {move_speed}")

        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dis.x -= move_speed * dt
            new_direction = Direction.LEFT
            moving = True

        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dis.x += move_speed * dt
            new_direction = Direction.RIGHT
            moving = True

        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dis.y -= move_speed * dt
            new_direction = Direction.UP
            moving = True

        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dis.y += move_speed * dt
            new_direction = Direction.DOWN
            moving = True
        self.direction = new_direction #真的「更新方向」
        # Update animation direction
        self.animation.switch(self.direction.name.lower())

        # --- Online sync: send moving state ---
        if hasattr(self, 'game_manager') and hasattr(self.game_manager, 'online_manager') and self.game_manager.online_manager:
            self.game_manager.online_manager.update(
                self.position.x, 
                self.position.y, 
                self.game_manager.current_map.path_name, 
                moving,
                self.direction.name.lower()
            )

        # 如果同時按上下左右，需要做歸一化，避免斜角速度變快
        length = math.hypot(dis.x, dis.y)
        if length != 0:
            dis.x = dis.x / length * move_speed * dt
            dis.y = dis.y / length * move_speed * dt


        #（四)
       # 更新 X 方向，檢查碰撞

        # old_x = self.position.x
        self.position.x += dis.x
        self.animation.update_pos(self.position)  # 更新 rect
        if self.game_manager.current_map.check_collision(self.position):
            self.position.x = self._snap_to_grid(self.position.x)
        else:
            for fl in self.game_manager.current_enemy_trainers:
                if self.animation.rect.colliderect(fl.animation.rect):
                    self.position.x = self._snap_to_grid(self.position.x)
                    break

            # 檢查普通 NPC
            for npc in self.game_manager.current_npcs:
                if self.animation.rect.colliderect(npc._get_collision_rect()):
                    self.position.x = self._snap_to_grid(self.position.x)
                    break


#      # 更新 Y 方向，檢查碰撞
       
        self.position.y += dis.y
        self.animation.update_pos(self.position)  # 更新 rect
        if self.game_manager.current_map.check_collision(self.position):
            self.position.y = self._snap_to_grid(self.position.y)   
        else:
            for fl in self.game_manager.current_enemy_trainers:
                if self.animation.rect.colliderect(fl.animation.rect):
                    self.position.y = self._snap_to_grid(self.position.y)
                    break
    
            for npc in self.game_manager.current_npcs:
                if self.animation.rect.colliderect(npc._get_collision_rect()):
                    self.position.y = self._snap_to_grid(self.position.y)
                    break

        # Check teleportation
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            dest = tp.destination
            tile_x = int(self.position.x // GameSettings.TILE_SIZE)
            tile_y = int(self.position.y // GameSettings.TILE_SIZE)

           
            # map 到newmap
            if self.game_manager.current_map_key == "map.tmx" and dest == "newmap.tmx":
            # 多點傳送
                if tile_x == 0 and tile_y == 16:
                    exit_pos = Position(29 * GameSettings.TILE_SIZE, 6 * GameSettings.TILE_SIZE)
                elif tile_x == 0 and tile_y == 17:
                    exit_pos = Position(29 * GameSettings.TILE_SIZE, 7 * GameSettings.TILE_SIZE)
                elif tile_x == 0 and tile_y == 18:
                    exit_pos = Position(29 * GameSettings.TILE_SIZE, 8 * GameSettings.TILE_SIZE)
                self.game_manager.switch_map(dest, exit_pos)
                return

            elif self.game_manager.current_map_key == "newmap.tmx" and dest == "map.tmx":
            # 回 map 安全格
                if tile_x == 29 and tile_y == 6:
                    exit_pos = Position(1 * GameSettings.TILE_SIZE, 16 * GameSettings.TILE_SIZE)
                elif tile_x == 29 and tile_y == 7:
                    exit_pos = Position(1 * GameSettings.TILE_SIZE, 17 * GameSettings.TILE_SIZE)
                elif tile_x == 29 and tile_y == 8:
                    exit_pos = Position(1 * GameSettings.TILE_SIZE, 18 * GameSettings.TILE_SIZE)
                self.game_manager.switch_map(dest, exit_pos)
                return



            # --- 以下是原本 gym.tmx 的傳送，不要動 ---
            dest_map = self.game_manager.maps[dest]
            for t in dest_map.teleporters:
                if t.destination == self.game_manager.current_map_key:
                    exit_pos = t.pos
                    break
            else:
                exit_pos = dest_map.spawn  # fallback
            if self.game_manager.current_map_key == "map.tmx" and dest == "gym.tmx":
                exit_pos = Position(exit_pos.x + GameSettings.TILE_SIZE, exit_pos.y)
            elif self.game_manager.current_map_key == "gym.tmx" and dest == "map.tmx":
                exit_tile_x = 24  # map.tmx 的門口 x
                exit_tile_y = 24  # map.tmx 的門口 y
                exit_pos = Position(
                    exit_tile_x * GameSettings.TILE_SIZE,
                    exit_tile_y * GameSettings.TILE_SIZE
                )
            self.game_manager.switch_map(dest, exit_pos)
                
        super().update(dt)

        player_rect = pg.Rect(   ######草叢
            self.position.x,
            self.position.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE
        )

    
        
        #抓寶可夢
        if self.game_manager.current_map.check_bush(player_rect):
            if not getattr(self, "_in_bush", False):
                self._in_bush = True  # 標記
                print("⚠ 玩家踏入草叢！按 Enter 鍵進入捕捉場景")
            # 檢查是否按下 Enter 鍵
            if input_manager.key_pressed(pg.K_RETURN):
                catch_scene = scene_manager.get_scene("catch")
                if catch_scene is not None and hasattr(catch_scene, "reset"):
                    catch_scene.reset()
                scene_manager.change_scene("catch")
        else:
            self._in_bush = False    #######  草叢
  
    @override
    def draw(self, screen: pg.Surface,camera : PositionCamera) -> None:
        super().draw(screen, camera)
        
    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()
    
    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(data["x"] * GameSettings.TILE_SIZE, data["y"] * GameSettings.TILE_SIZE, game_manager)

