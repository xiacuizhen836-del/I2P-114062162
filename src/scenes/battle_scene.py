import pygame as pg
from src.utils import GameSettings
from src.scenes.scene import Scene
from typing import override
from src.sprites import BackgroundSprite
from src.sprites import Sprite
#from src.core.services import scene_manager

class BattleScene(Scene):
    def __init__(self,scene_manager):
        super().__init__()
        self.scene_manager = scene_manager  
        #self.background_color = (50, 50, 50)
        self.background = BackgroundSprite("backgrounds/background1.png") 
        self.player_hp = 100
        self.enemy_hp = 100
        self.turn = "player"

        self.item_count = 3
        self.item_heal_value = 30

        self.font = pg.font.SysFont(None, 40)
        self.button_width = 120
        self.button_height = 60
        self.cx = GameSettings.SCREEN_WIDTH // 2
        self.cy = GameSettings.SCREEN_HEIGHT * 3 // 4

        self.attack_rect = pg.Rect(self.cx - 200, self.cy, self.button_width, self.button_height)
        self.item_rect = pg.Rect(self.cx - 50, self.cy, self.button_width, self.button_height)
        self.run_rect = pg.Rect(self.cx + 100, self.cy, self.button_width, self.button_height)

        self.player_sprite = Sprite("menu_sprites/menusprite6.png", (150, 150))
        self.enemy_sprite  = Sprite("menu_sprites/menusprite4.png", (150, 150))

        # 回合控制
        self.action_in_progress = False
        self.enemy_attack_delay = 500  # 敵人攻擊延遲（毫秒）
        self.enemy_attack_timer = 0  # 計時器

        self.reset()   #######
        # 新增 reset() 方法
    def reset(self):
        self.background_color = (50, 50, 50)
        self.player_hp = 100
        self.enemy_hp = 100
        self.turn = "player"
        self.item_count = 3
        self.item_heal_value = 30
        self.action_in_progress = False
        self.enemy_attack_timer = 0    ####

    def player_attack(self):
        if self.turn != "player" or self.action_in_progress:
            return
        self.enemy_hp -= 20
        print(f"Enemy HP: {self.enemy_hp}")

        if self.enemy_hp <= 0:
            print("Enemy defeated!")
            self.scene_manager.change_scene("game")
            return

        self.start_enemy_turn()

    def player_item(self):
        if self.turn != "player" or self.action_in_progress or self.item_count <= 0:
            return
        self.player_hp += self.item_heal_value
        if self.player_hp > 100:
            self.player_hp = 100
        self.item_count -= 1
        print(f"Player used item, HP: {self.player_hp}")

        self.start_enemy_turn()

    def player_run(self):
        if self.turn != "player" or self.action_in_progress:
            return
        print("Player ran away!")
        self.scene_manager.change_scene("game")

    # 開始敵人回合（延遲攻擊）
    def start_enemy_turn(self):
        self.action_in_progress = True
        self.turn = "waiting"
        self.enemy_attack_timer = pg.time.get_ticks() + self.enemy_attack_delay

    # 執行敵人攻擊
    def enemy_turn(self):
        if self.enemy_hp <= 0:
            return
        self.player_hp -= 15
        print(f"Player HP: {self.player_hp}")
        if self.player_hp <= 0:
            print("Player defeated!")
            self.scene_manager.change_scene("game")
            return
        self.turn = "player"
        self.action_in_progress = False

    @override
    def update(self, dt: float):
        # 檢查敵人攻擊延遲
        if self.action_in_progress and self.turn == "waiting":
            if pg.time.get_ticks() >= self.enemy_attack_timer:
                print("Enemy attacks!")
                self.enemy_turn()

        # 玩家回合點擊事件
        if self.turn == "player" and not self.action_in_progress:
            mouse_pressed = pg.mouse.get_pressed()
            if mouse_pressed[0]:
                mx, my = pg.mouse.get_pos()
                if self.attack_rect.collidepoint(mx, my):
                    self.player_attack()
                elif self.item_rect.collidepoint(mx, my):
                    self.player_item()
                elif self.run_rect.collidepoint(mx, my):
                    self.player_run()

    @override
    def draw(self, screen: pg.Surface):
        self.background.draw(screen)
      
       
        # 玩家資訊靠右
        right_x = GameSettings.SCREEN_WIDTH - 50  
        
        item_text = self.font.render(f"Items: {self.item_count}", True, (255, 255, 255))
        item_rect = item_text.get_rect(topright=(right_x, 50))
        screen.blit(item_text, item_rect) 



        player_text = self.font.render(f"Player HP: {self.player_hp}", True, (255, 255, 255))   
        player_rect = player_text.get_rect(topright=(right_x, 100))
        screen.blit(player_text, player_rect)

        screen.blit(self.player_sprite.image, (1000, GameSettings.SCREEN_HEIGHT - 500))
        screen.blit(self.enemy_sprite.image, (100, GameSettings.SCREEN_HEIGHT - 350))


        # 敵人資訊左下距離螢幕邊緣 50 pxs
        creature_text = self.font.render(f"Enemy HP: {self.enemy_hp}", True, (255, 255, 255))
        creature_rect = creature_text.get_rect(bottomleft=(50, GameSettings.SCREEN_HEIGHT - 100))
        screen.blit(creature_text, creature_rect)
      
        # player_text = self.font.render(f"Player HP: {self.player_hp}", True, (255, 255, 255))
        # enemy_text = self.font.render(f"Enemy HP: {self.enemy_hp}", True, (255, 255, 255))
        # item_text = self.font.render(f"Items: {self.item_count}", True, (255, 255, 255))
        # screen.blit(player_text, (50, 50))
        # screen.blit(enemy_text, (50, 100))
        # screen.blit(item_text, (50, 150))
        
        for rect, label in [(self.attack_rect, "ATTACK"), (self.item_rect, "ITEM"), (self.run_rect, "RUN")]:
            pg.draw.rect(screen, (200, 200, 200), rect)
            pg.draw.rect(screen, (255, 255, 255), rect, 3)
            text_surf = self.font.render(label, True, (0, 0, 0))
            text_rect = text_surf.get_rect(center=rect.center)
            screen.blit(text_surf, text_rect)

