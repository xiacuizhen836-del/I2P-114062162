import pygame as pg
import pytmx

from src.utils import load_tmx, Position, GameSettings, PositionCamera, Teleport

class Map:
   
    # Map Properties
    path_name: str
    tmxdata: pytmx.TiledMap
    # Position Argument
    spawn: Position
    teleporters: list[Teleport]
    # Rendering Properties
    _surface: pg.Surface
    _collision_map: list[pg.Rect]
    _bush_map: list[pg.Rect]     #######bush
    MINIMAP_SCALE = 0.08  # 迷你地圖縮放比例
    MINIMAP_OFFSET = (10, 10)  # 左上角位置

    def __init__(self, path: str, tp: list[Teleport], spawn: Position):
        self.path_name = path
        self.tmxdata = load_tmx(path)
        self.spawn = spawn
        self.teleporters = tp

        pixel_w = self.tmxdata.width * GameSettings.TILE_SIZE
        pixel_h = self.tmxdata.height * GameSettings.TILE_SIZE

        # Prebake the map
        self._surface = pg.Surface((pixel_w, pixel_h), pg.SRCALPHA)
        self._render_all_layers(self._surface)
        # Prebake the collision map
        self._collision_map = self._create_collision_map()

        # Prebake the bush map
        self._bush_map = self._create_bush_map()   #######bush
        self._can_teleport = True

        mini_w = int(self._surface.get_width() * self.MINIMAP_SCALE)
        mini_h = int(self._surface.get_height() * self.MINIMAP_SCALE)

        self._minimap_surface = pg.transform.smoothscale(
            self._surface,
            (mini_w, mini_h)
        )

    

    def update(self, dt: float):
        return

    def draw(self, screen: pg.Surface, camera: PositionCamera):
        screen.blit(self._surface, camera.transform_position(Position(0, 0)))
        
        # Draw the hitboxes collision map
        if GameSettings.DRAW_HITBOXES:
            for rect in self._collision_map:
                pg.draw.rect(screen, (255, 0, 0), camera.transform_rect(rect), 1)

            for rect in self._bush_map:  ########bush
                    pg.draw.rect(screen, (0, 255, 0), camera.transform_rect(rect), 1)

            
        
    def check_collision(self, rect: pg.Rect) -> bool:
        '''
        [TODO HACKATHON 4]
        Return True if collide if rect param collide with self._collision_map
        Hint: use API colliderect and iterate each rectangle to check
        '''
        
        
        
       
        if isinstance(rect, Position):
            player_rect = pg.Rect(
            rect.x,
            rect.y,
            GameSettings.TILE_SIZE,
            GameSettings.TILE_SIZE
        )
        elif isinstance(rect, pg.Rect):
            player_rect = rect
        else:
            raise TypeError("check_collision expects a Position or pygame.Rect")

    # 檢查是否與地圖碰撞矩形重疊
        for collision_rect in self._collision_map:
            if player_rect.colliderect(collision_rect):
                return True
        return False   
    def check_teleport(self, pos: Position) -> Teleport | None:
        '''[TODO HACKATHON 6] 
        Teleportation: Player can enter a building by walking into certain tiles defined inside saves/*.json, and the map will be changed
        Hint: Maybe there is an way to switch the map using something from src/core/managers/game_manager.py called switch_... 
        '''

        for tp in self.teleporters:
            if (tp.pos.x <= pos.x < tp.pos.x + GameSettings.TILE_SIZE and
                tp.pos.y <= pos.y < tp.pos.y + GameSettings.TILE_SIZE):
                return tp
        return None
    
    def check_bush(self, rect: pg.Rect) -> bool:  ##「檢查草叢  
        for bush_rect in self._bush_map:
            if rect.colliderect(bush_rect):
                return True
        return False

        

    def _render_all_layers(self, target: pg.Surface) -> None:
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):
                self._render_tile_layer(target, layer)
            # elif isinstance(layer, pytmx.TiledImageLayer) and layer.image:
            #     target.blit(layer.image, (layer.x or 0, layer.y or 0))
 
    def _render_tile_layer(self, target: pg.Surface, layer: pytmx.TiledTileLayer) -> None:
        for x, y, gid in layer:
            if gid == 0:
                continue
            image = self.tmxdata.get_tile_image_by_gid(gid)
            if image is None:
                continue

            image = pg.transform.scale(image, (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))
            target.blit(image, (x * GameSettings.TILE_SIZE, y * GameSettings.TILE_SIZE))
    
    def _create_collision_map(self) -> list[pg.Rect]:
        rects = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and ("collision" in layer.name.lower() or "house" in layer.name.lower()):
                for x, y, gid in layer:
                    if gid != 0:
                        '''
                        [TODO HACKATHON 4]
                        rects.append(pg.Rect(...))
                        Append the collision rectangle to the rects[] array
                        Remember scale the rectangle with the TILE_SIZE from settings
                        '''


                        rects.append(pg.Rect(
                        x * GameSettings.TILE_SIZE,
                        y * GameSettings.TILE_SIZE,
                        GameSettings.TILE_SIZE,
                        GameSettings.TILE_SIZE
                    ))
                        pass
        return rects
    
    def _create_bush_map(self) -> list[pg.Rect]:
        #生成草叢矩形列表
        rects = []
        for layer in self.tmxdata.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and "pokemonbush" in layer.name.lower():
                for x, y, gid in layer:
                    if gid != 0:
                        rects.append(pg.Rect(
                            x * GameSettings.TILE_SIZE,
                            y * GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE,
                            GameSettings.TILE_SIZE
                        ))
        return rects
    
    def draw_minimap(self, screen: pg.Surface, player_pos: Position):
        x, y = self.MINIMAP_OFFSET

        # 背景框
        bg = pg.Surface(
            (self._minimap_surface.get_width() + 6,
            self._minimap_surface.get_height() + 6)
        )
        bg.fill((30, 30, 30))
        screen.blit(bg, (x - 3, y - 3))

        # 地圖
        screen.blit(self._minimap_surface, (x, y))

        # 玩家點
        px = int(player_pos.x * self.MINIMAP_SCALE)
        py = int(player_pos.y * self.MINIMAP_SCALE)

        pg.draw.circle(
            screen,
            (255, 0, 0),
            (x + px, y + py),
            3
        )

        # 邊框
        pg.draw.rect(
            screen,
            (255, 255, 255),
            (x, y,
            self._minimap_surface.get_width(),
            self._minimap_surface.get_height()),
            2
    )

    @classmethod
    def from_dict(cls, data: dict) -> "Map":
        tp = [Teleport.from_dict(t) for t in data["teleport"]]
        pos = Position(data["player"]["x"] * GameSettings.TILE_SIZE, data["player"]["y"] * GameSettings.TILE_SIZE)
        return cls(data["path"], tp, pos)

    def to_dict(self):
        return {
            "path": self.path_name,
            "teleport": [t.to_dict() for t in self.teleporters],
            "player": {
                "x": self.spawn.x // GameSettings.TILE_SIZE,
                "y": self.spawn.y // GameSettings.TILE_SIZE,
            }
        }
