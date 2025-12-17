import pygame

from src.utils import GameSettings, PositionCamera
from typing import override
from .entity import Entity
from src.utils import GameSettings, Direction, PositionCamera
from src.sprites import Sprite
from src.core.services import input_manager
from src.data.bag import Bag
 
class NPC(Entity):
    interaction: str

    def __init__(
        self,
        x: float,
        y: float,
        game_manager,
        facing: Direction = Direction.DOWN,
        interaction: str = "talk",
    ):
        super().__init__(x, y, game_manager)
        self._set_direction(facing)
        self.interaction = interaction
        self.player_in_range = False
        self.inventory = Bag()  # 或你自己的背包類別

        
        

    def _set_direction(self, direction: Direction):
        self.direction = direction
        self.animation.switch(direction.name.lower())

    def _get_collision_rect(self) -> pygame.Rect:
        tile = GameSettings.TILE_SIZE
        x, y = self.position.x, self.position.y
        return pygame.Rect(x, y, tile, tile)    

    def _get_interact_rect(self) -> pygame.Rect:
        tile = GameSettings.TILE_SIZE
        x, y = self.position.x, self.position.y
        return pygame.Rect(x, y, tile, tile)
    


    # @override
    # def update(self, dt: float) -> None:
    #     self.animation.update(dt)

    #     # 距離互動
    #     player = self.game_manager.player
    #     if not player:
    #         return

    #     player_rect = pygame.Rect(
    #     player.position.x,
    #     player.position.y,
    #     GameSettings.TILE_SIZE,
    #     GameSettings.TILE_SIZE
    #     )

    @override
    def update(self, dt: float) -> None:
        self.animation.update(dt)

        player = self.game_manager.player
        if not player:
            self.player_in_range = False
            return

        player_rect = pygame.Rect(
            player.position.x,
            player.position.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE
        )

        #  用 NPC 前方黃色框（LOS）
        los_rect = self._get_los_rect()

        self.player_in_range = (
            los_rect is not None and los_rect.colliderect(player_rect)
        )


       

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
    # 先畫 NPC 本體（Sprite）
        super().draw(screen, camera)

    # Debug：畫互動 hitbox
        if GameSettings.DRAW_HITBOXES:
            los_rect = self._get_los_rect()
            if los_rect is not None:
                pygame.draw.rect(screen, (255, 255, 0), camera.transform_rect(los_rect), 1)

    def _get_los_rect(self) -> pygame.Rect | None:
       
        #建立 NPC 前方的偵測區域（Line of Sight Hitbox） 當玩家站進入這個區域，就會被偵測到。
        x, y = self.position.x, self.position.y
        tile = GameSettings.TILE_SIZE
        # 偵測區域大小
        width, height = tile, tile 
        if self.direction == Direction.UP:
            return pygame.Rect(x, y - height, width, height)
        elif self.direction == Direction.DOWN:
            return pygame.Rect(x, y + tile, width, height)
        elif self.direction == Direction.LEFT:
            return pygame.Rect(x - width, y, width, height)
        elif self.direction == Direction.RIGHT:
            return pygame.Rect(x + tile, y, width, height)
        else:         #####
            return None
    def _has_los_to_player(self) -> None:
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        los_rect = self._get_los_rect()
        if los_rect is None:
            self.detected = False
            return
       
        los_rect = self._get_los_rect()   #NPC 的視線範圍
        if not los_rect:
            self.detected = False
            return

        player_rect = pygame.Rect(   #把玩家的位置和大小做成矩形，可以和NPC做檢測
            player.position.x,
            player.position.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE
        )
        if los_rect.colliderect(player_rect):
            self.detected = True     #檢測到，在範圍內
        else:
            self.detected = False    #不在範圍內


    @classmethod
    def from_dict(cls, data: dict, game_manager):
        facing = Direction[data.get("facing", "DOWN")]
        npc = cls(
        data["x"] * GameSettings.TILE_SIZE,
        data["y"] * GameSettings.TILE_SIZE,
        game_manager,
        facing,
        data.get("interaction", "talk")
    )
    # 還原背包
        npc.inventory = Bag.from_dict(data.get("inventory", {}))
        return npc
        
    
    def to_dict(self):
        return {
            "x": self.position.x / GameSettings.TILE_SIZE,
            "y": self.position.y / GameSettings.TILE_SIZE,
            "facing": self.direction.name,
            "interaction": self.interaction,
            "inventory": self.inventory.to_dict()
        }
