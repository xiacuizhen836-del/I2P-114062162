import pygame as pg
from src.utils import GameSettings
from src.scenes.scene import Scene
from typing import override
from src.sprites import BackgroundSprite
from src.sprites import Sprite

class CatchScene(Scene):
    def __init__(self, scene_manager,game_manager):
        super().__init__()
        self.scene_manager = scene_manager
        self.game_manager = game_manager
        self.background = BackgroundSprite("backgrounds/background1.png")
        self.player_hp = 100
        self.creature_hp = 50  # 野生怪血量
        self.turn = "player"

        self.catch_rate = 0.5  # 捕捉成功率
        self.item_count = 3
        self.item_heal_value = 20

        self.font = pg.font.SysFont(None, 40)
        self.button_width = 120
        self.button_height = 60
        self.cx = GameSettings.SCREEN_WIDTH // 2
        self.cy = GameSettings.SCREEN_HEIGHT * 3 // 4 + 80

        # 建立按鈕
        self.attack_rect = pg.Rect(self.cx - 240, self.cy, self.button_width, self.button_height)
        self.item_rect = pg.Rect(self.cx - 80, self.cy, self.button_width, self.button_height)
        self.catch_rect  = pg.Rect(self.cx + 80, self.cy, self.button_width, self.button_height)
        self.run_rect = pg.Rect(self.cx + 240, self.cy, self.button_width, self.button_height)



        self.player_sprite = Sprite("menu_sprites/menusprite6.png", (150, 150))
        self.enemy_sprite  = Sprite("menu_sprites/menusprite4.png", (150, 150))
        self.caught_sprite = Sprite("ingame_ui/ball.png", (150, 150))
        self.action_in_progress = False
        self.enemy_attack_delay = 500
        self.enemy_attack_timer = 0
        self.caught = False  
        self._mouse_was_down = False   # 用來偵測按下緣（edge）
        self.reset()

    #資料重設原來的狀態
    def reset(self):
        self.player_hp = 100
        self.creature_hp = 100
        self.turn = "player"
        self.action_in_progress = False
        self.enemy_attack_timer = 0
        self.item_count = 3
        self.enemy_sprite  = Sprite("menu_sprites/menusprite4.png", (150, 150))#m恢復敵人原始圖
        self.caught = False
        self._mouse_was_down = False

    def player_attack(self):
        if self.turn != "player" or self.action_in_progress:
            return
        self.creature_hp -= 15
        print(f"Creature HP: {self.creature_hp}")
        if self.creature_hp <= 0:
            print("Creature fainted!")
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

    def player_run(self): # 按 Run 立即回到 game scene
        if self.turn != "player" or self.action_in_progress:
            return
        print("Player ran away.")
        self.scene_manager.change_scene("game")

    def player_catch(self):
        if self.turn != "player" or self.action_in_progress:
            return
        if self.caught:  # 已經抓到過就不要再加
            return
        import random
        if random.random() < self.catch_rate: #判斷是否抓成功
            print("Caught the creature!")
            # 將敵人圖片換為捕捉圖
            self.enemy_sprite = self.caught_sprite
            self.caught = True # 避免重複加入

             # 把怪物加入 GameManager 的 bag
            if self.game_manager and getattr(self.game_manager, "bag", None):
                self.game_manager.bag.add_monster(
                name="Pikachu",
                level=5,
                hp=35,
                max_hp=35,
                sprite_path="menu_sprites/menusprite4.png"
                )   
            # 允許玩家按 Run 回到 game（不把 action_in_progress 鎖住太久）
            self.action_in_progress = False
            self.game_manager.save("saves/game0.json")

            # 保持玩家可以繼續操作或改成其他行為
            self.turn = "player"
        else:
            print("Catch failed!")
            self.start_enemy_turn()


    def start_enemy_turn(self):
        self.action_in_progress = True
        self.turn = "waiting"
        self.enemy_attack_timer = pg.time.get_ticks() + self.enemy_attack_delay

    def enemy_turn(self):
        if self.creature_hp <= 0:
            return
        self.player_hp -= 10
        print(f"Player HP: {self.player_hp}")
        if self.player_hp <= 0:
            print("Player defeated!")
            self.scene_manager.change_scene("game")
            return
        self.turn = "player"
        self.action_in_progress = False

    @override
    def update(self, dt: float):
        if self.action_in_progress and self.turn == "waiting":
            if pg.time.get_ticks() >= self.enemy_attack_timer:
                print("Creature attacks!")
                self.enemy_turn()

        if self.turn == "player" and not self.action_in_progress:
            mouse_pressed = pg.mouse.get_pressed()[0]
            if mouse_pressed and not self._mouse_was_down: # 只在 "剛按下" 那一刻處理一次（edge detect）
                mx, my = pg.mouse.get_pos()
                if self.attack_rect.collidepoint(mx, my):
                    self.player_attack()
                elif self.item_rect.collidepoint(mx, my):
                    self.player_item()
                elif self.catch_rect.collidepoint(mx, my):
                    self.player_catch()
                elif self.run_rect.collidepoint(mx, my):
                    self.player_run()
            self._mouse_was_down = mouse_pressed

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
        creature_text = self.font.render(f"Creature HP: {self.creature_hp}", True, (255, 255, 255))
        creature_rect = creature_text.get_rect(bottomleft=(50, GameSettings.SCREEN_HEIGHT - 100))
        screen.blit(creature_text, creature_rect)

        for rect, label in [(self.attack_rect, "ATTACK"),
                            (self.item_rect, "ITEM"),
                            (self.catch_rect, "CATCH"), 
                            (self.run_rect, "RUN")]:
            pg.draw.rect(screen, (200, 200, 200), rect)
            pg.draw.rect(screen, (255, 255, 255), rect, 3)
            text_surf = self.font.render(label, True, (0, 0, 0))
            text_rect = text_surf.get_rect(center=rect.center)
            screen.blit(text_surf, text_rect)
