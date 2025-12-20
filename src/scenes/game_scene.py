import pygame as pg
import threading
import time
import os


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets", "images")
from src.interface.components import Button    #######匯入
from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, scene_manager, input_manager  #######匯入
from src.sprites import Sprite
from typing import override
from src.sprites.animation import Animation
from src.interface.components.checkbox_slider import Checkbox, Slider
from src.interface.components.chat_overlay import ChatOverlay

class GameScene(Scene):
    # 花瓣/雪花動畫資料
    _flower_particles: list = None
    _snow_particles: list = None

    def _init_flower_particles(self):
        import random
        self._flower_particles = []
        for _ in range(30):
            x = random.randint(0, GameSettings.SCREEN_WIDTH)
            y = random.randint(-100, GameSettings.SCREEN_HEIGHT)
            speed = random.uniform(0.5, 1.5)
            drift = random.uniform(-0.5, 0.5)
            self._flower_particles.append({'x': x, 'y': y, 'speed': speed, 'drift': drift})

    def _init_snow_particles(self):
        import random
        self._snow_particles = []
        for _ in range(30):
            x = random.randint(0, GameSettings.SCREEN_WIDTH)
            y = random.randint(-100, GameSettings.SCREEN_HEIGHT)
            speed = random.uniform(0.5, 1.2)
            drift = random.uniform(-0.3, 0.3)
            self._snow_particles.append({'x': x, 'y': y, 'speed': speed, 'drift': drift})

    def _draw_flower_effect(self, screen: pg.Surface):
        import random
        if self._flower_particles is None:
            self._init_flower_particles()
        for p in self._flower_particles:
            p['y'] += p['speed']
            p['x'] += p['drift']
            if p['y'] > GameSettings.SCREEN_HEIGHT:
                p['y'] = random.randint(-40, -10)
                p['x'] = random.randint(0, GameSettings.SCREEN_WIDTH)
            pg.draw.ellipse(screen, (255, 192, 203), (int(p['x']), int(p['y']), 16, 8))

    def _draw_snow_effect(self, screen: pg.Surface):
        import random
        if self._snow_particles is None:
            self._init_snow_particles()
        for p in self._snow_particles:
            p['y'] += p['speed']
            p['x'] += p['drift']
            if p['y'] > GameSettings.SCREEN_HEIGHT:
                p['y'] = random.randint(-40, -10)
                p['x'] = random.randint(0, GameSettings.SCREEN_WIDTH)
            pg.draw.circle(screen, (220, 220, 255), (int(p['x']), int(p['y'])), 6)

    def start_flower_effect(self):
        self._falling_flower = True
        self._falling_snow = False
        self._flower_particles = None

    def start_snow_effect(self):
        self._falling_snow = True
        self._falling_flower = False
        self._snow_particles = None

    # 新增花/雪效果 flag
    _falling_flower: bool = False
    _falling_snow: bool = False

    def start_flower_effect(self):
        self._falling_flower = True
        self._falling_snow = False

    def start_snow_effect(self):
        self._falling_snow = True
        self._falling_flower = False

    def _replenish_npc_items(self):
        if not self.current_shop_npc:
            return
        items = self.current_shop_npc.inventory._items_data
        for it in items:
            if it['count'] <= 0:
                it['count'] = 10

    game_manager: GameManager
    online_manager: OnlineManager | None
    online_animations: dict
    setting_button: Button   #######提示用
    _dt: float  # Store dt for use in draw method
    _chat_overlay: ChatOverlay | None
    _chat_bubbles: dict
    _last_chat_id_seen: int

    def _toggle_chat_overlay(self):
        if self._chat_overlay:
            if self._chat_overlay.is_open:
                self._chat_overlay.close()
                # 清空聊天內容
                if hasattr(self.online_manager, '_chat_messages'):
                    with self.online_manager._lock:
                        self.online_manager._chat_messages.clear()
            else:
                self._chat_overlay.open()


    def __init__(self):
        super().__init__()
        self._dt = 0.0  # Initialize dt
        self._zoom_out = 0.7  # 控制世界縮放比例
        # navigation overlay 專用按鈕
        self.to_gym_button = Button(
            "UI/UI_Flat_IconArrow01b.png",
            "UI/UI_Flat_IconArrow01a.png",
            0, 0, 48, 48,  # 位置稍後在 draw 設定
            lambda: self._on_navigation_target("gym")
        )
        self.to_shop_button = Button(
            "UI/UI_Flat_IconArrow01b.png",
            "UI/UI_Flat_IconArrow01a.png",
            0, 0, 48, 48,
            lambda: self._on_navigation_target("shop")
        )
        #Shop Overlay 狀態 
        self.shop_overlay_active = False

        self.backpack_frame = pg.image.load(
            os.path.join(ASSETS_DIR, "UI", "UI_Flat_Frame03a.png")
        ).convert_alpha()
        
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager

        # === Gym 門口左側按鈕設定 ===
        self.gym_door_button_pos = None
        self.gym_door_button_img_default = None
        self.gym_door_button_img_hover = None
        self.gym_door_overlay_active = False  # 是否套用整個 gym 的透明黑色遮罩
        self._gym_button_was_pressed = False  # 記錄上一幀滑鼠左鍵狀態

        try:
            gym_map = self.game_manager.maps.get("gym.tmx")
        except Exception:
            gym_map = None

        if gym_map and getattr(gym_map, "teleporters", None):
            gym_tps = [tp for tp in gym_map.teleporters if tp.destination == "map.tmx"]
            if gym_tps:
                # 找到最左邊的門口傳送點，按鈕畫在它左邊一格
                left_tp = min(gym_tps, key=lambda tp: tp.pos.x)
                tile_size = GameSettings.TILE_SIZE
                from src.utils import Position as _Pos
                self.gym_door_button_pos = _Pos(left_tp.pos.x - tile_size, left_tp.pos.y)

                try:
                    base_img = pg.image.load(os.path.join(ASSETS_DIR, "UI", "button_play.png")).convert_alpha()
                    hover_img = pg.image.load(os.path.join(ASSETS_DIR, "UI", "button_play_hover.png")).convert_alpha()
                    # 調小一點：按鈕大小約一個 tile
                    size = (tile_size, tile_size)
                    self.gym_door_button_img_default = pg.transform.smoothscale(base_img, size)
                    self.gym_door_button_img_hover = pg.transform.smoothscale(hover_img, size)
                except Exception as e:
                    Logger.warning(f"Failed to load gym door button images: {e}")

        
        # Online Manager
        # if GameSettings.IS_ONLINE:
        #     self.online_manager = OnlineManager()
        # else:
        #     self.online_manager = None
        # Online Manager
        if GameSettings.IS_ONLINE and self.game_manager.player:
            self.online_manager = OnlineManager()
            # 清空舊聊天紀錄
            if hasattr(self.online_manager, '_chat_messages'):
                with self.online_manager._lock:
                    self.online_manager._chat_messages.clear()
                    if hasattr(self.online_manager, '_last_chat_id'):
                        self.online_manager._last_chat_id = 0
            # Create ChatOverlay UI and wire to OnlineManager chat API
            self._chat_overlay = ChatOverlay(
                send_callback=self._send_chat_message if hasattr(self, '_send_chat_message') else None,
                get_messages=self._get_recent_chat_messages if hasattr(self, '_get_recent_chat_messages') else None,
            )
            # Set online_manager on game_manager so Player can access it
            self.game_manager.online_manager = self.online_manager
            # 將 player_id 設給本地 player 物件，讓自己能看到自己的泡泡
            def set_player_id_when_ready():
                import threading
                def wait_and_set():
                    while self.online_manager.player_id == -1:
                        time.sleep(0.05)
                    if hasattr(self.game_manager.player, 'player_id'):
                        self.game_manager.player.player_id = self.online_manager.player_id
                    else:
                        setattr(self.game_manager.player, 'player_id', self.online_manager.player_id)
                threading.Thread(target=wait_and_set, daemon=True).start()
            set_player_id_when_ready()
            # Chat bubble state: map player_id -> (text, expire_timestamp)
            self._chat_bubbles = {}
            self._last_chat_id_seen = 0
        else:
            self.online_manager = None
            self.game_manager.online_manager = None
            self._chat_overlay = None
            self._chat_bubbles = {}
            self._last_chat_id_seen = 0


        from src.sprites.animation import Animation
        self.online_animations = {}
        
        # 右上角 Setting Button
        self.setting_button = Button(     ##########
            "UI/button_setting.png", 
            "UI/button_setting_hover.png",
            GameSettings.SCREEN_WIDTH - 60, 20,  # 右上角位置
            50, 50,
            lambda: self._open_overlay()# 點擊切換場景  #########
        )
        self.overlay_active = False

        
        self.backpack_button = Button(
            "UI/button_backpack.png",
            "UI/button_backpack_hover.png",
            GameSettings.SCREEN_WIDTH - 120, 20,
            50, 50,
            lambda: self._open_backpack_overlay()
        )
        # 右上角一排按鈕（由右到左：setting, backpack, back_to_menu, shop, navigation）
        # === Shop Button（右上角） ===
        self.shop_button = Button(
            "UI/button_shop.png",          # 普通圖
            "UI/button_shop_hover.png",    # hover 圖
            GameSettings.SCREEN_WIDTH - 240, 20, # 比 back_to_menu 再左一點
            50,50,
            self._open_shop_overlay
        )
             
        self.show_shop_button = False
        self.current_shop_npc = None

        self.navigation_button = Button(
            "UI/UI_Flat_Button02a_4.png",
            "UI/UI_Flat_Button02a_1.png",
            GameSettings.SCREEN_WIDTH - 180, 20,
            50, 50,
            lambda: self._open_navigation_overlay()
        )



        self.shop_close_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            GameSettings.SCREEN_WIDTH // 2 + 300 ,  # 右上角
            GameSettings.SCREEN_HEIGHT // 2 - 235 ,
            40, 40,
            self._close_shop_overlay
        )

        
        self.shop_buttons_initialized = False  # 標記是否已經初始化位置
        # Shop BUY / SELL 按鈕（一開始先給假位置）
        self.buy_button = Button(
            "UI/button_buy.png",   # 普通
            "UI/button_buy_hover.png",   # hover
            GameSettings.SCREEN_WIDTH // 2 - 150,
            GameSettings.SCREEN_HEIGHT // 2 -235,
            120, 50,
            self._on_buy_mode  # <--- 這裡
        )

        self.sell_button = Button(
            "UI/button_sell.png",
            "UI/button_sell_hover.png",
            GameSettings.SCREEN_WIDTH // 2 - 8,
            GameSettings.SCREEN_HEIGHT // 2-235,
            120, 50,
            self._on_sell_mode  # <--- 這裡
        )

        # 返回按鈕setting_backbutton（只有的overlay 開啟時才會出現）
        self.back_button = Button(
            "UI/button_back.png",
            "UI/button_back_hover.png",
            GameSettings.SCREEN_WIDTH // 2 -50,
            GameSettings.SCREEN_HEIGHT // 2 + 40,
            80, 50,
            lambda: self._close_overlay()
        )


        self.backpack_back_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            GameSettings.SCREEN_WIDTH // 2 + 270 ,  # overlay 右上角
            GameSettings.SCREEN_HEIGHT // 2 - 210 ,
            40, 40,
            lambda: self._close_backpack_overlay()
            )

        self.backpack_overlay_active = False


        # 在 overlay 裡的 checkbox
        self.chk_sound = Checkbox(
            GameSettings.SCREEN_WIDTH // 2 - 200,
            GameSettings.SCREEN_HEIGHT // 2 - 100,
            "Sound ON/OFF",
            checked=(sound_manager.current_bgm is not None and sound_manager.current_bgm.get_volume() > 0),
            callback=self.toggle_mute
        )

        self.volume_slider = Slider(
            GameSettings.SCREEN_WIDTH // 2 - 200,
            GameSettings.SCREEN_HEIGHT // 2 - 50,
            300,
            0, 100,
            initial_val=100,
            callback=lambda val: sound_manager.current_bgm.set_volume(val / 100) if sound_manager.current_bgm else None
        )

        self.save_button = Button(
            "UI/button_save.png",             # 普通狀態圖片
            "UI/button_save_hover.png",       # 滑鼠懸停圖片
            GameSettings.SCREEN_WIDTH // 2 - 100,  # X 位置
            GameSettings.SCREEN_HEIGHT // 2 + 120, # Y 位置
            80, 40,   
            # lambda: self._save_game()   #   
            self._save_game                                         # 寬高
            
        )

        self.load_button = Button(
            "UI/button_load.png",
            "UI/button_load_hover.png",
            GameSettings.SCREEN_WIDTH // 2 + 20,
            GameSettings.SCREEN_HEIGHT // 2 + 120,
            80, 40,
        #    lambda: self._load_game()   # 直接傳位置參數
             self._load_game  
        )

        self.mute_checkbox = Checkbox(
            x=100, y=100, label="Mute Sound", checked=False, callback=self.toggle_mute
        )

        self.shop_item_buttons = []   #管理 shop 物品按鈕
        self.shop_mode = "buy"  # "buy" or "sell"

        # 導航相關
        self.navigation_overlay_active = False
        self.navigation_target = None  # 目標位置
        self.path_to_target = []  # 路徑點
        self.path_index = 0  # 當前路徑點索引

        self.navigation_close_button = Button(
            "UI/button_x.png",
            "UI/button_x_hover.png",
            (GameSettings.SCREEN_WIDTH + 600) // 2 - 50,  # overlay_x + overlay_w - 50
            (GameSettings.SCREEN_HEIGHT - 350) // 2 - 1, # overlay_y - 10
            40, 40,
            self._close_navigation_overlay
        )
        
    # --- Chat helpers: send/get chat via OnlineManager ---
    def _send_chat_message(self, text: str) -> bool:
        """Send chat message using OnlineManager; returns True on queued send. Bubble will show when server echoes message."""
        if self.online_manager:
            try:
                return self.online_manager.send_chat(text)
            except Exception:
                return False
        return False

    def _get_recent_chat_messages(self, limit: int = 50) -> list:
        """Return recent chat messages from OnlineManager, but suppress if flagged."""
        if self.online_manager:
            try:
                # 若 suppression flag 為 True，回傳空列表
                if hasattr(self.online_manager, '_suppress_next_chat_update') and self.online_manager._suppress_next_chat_update:
                    return []
                return self.online_manager.get_recent_chat(limit)
            except Exception:
                return []
        return []

    def _open_shop_overlay(self):
        Logger.info("Open shop overlay")
        self.shop_overlay_active = True
        self.shop_mode = "buy"
        self._refresh_shop_item_buttons()

    def _close_shop_overlay(self):
        self.shop_overlay_active = False
        self.shop_buttons_initialized = False

    def _open_backpack_overlay(self):  ##
        self.backpack_overlay_active = True

    def _close_backpack_overlay(self):
        self.backpack_overlay_active = False ##

    def _on_buy_mode(self):
        self.shop_mode = "buy"
        self._refresh_shop_item_buttons()

    def _on_sell_mode(self):
        self.shop_mode = "sell"
        self._refresh_shop_item_buttons()

    def _buy_item(self):
        Logger.info("BUY clicked!")
        self._replenish_npc_items()

    def _sell_item(self):
        Logger.info("SELL clicked!")
        self._replenish_npc_items()

        
    def toggle_mute(self, is_checked):
            if is_checked:
                sound_manager.mute()
            else:
                sound_manager.unmute()
   
    def _save_game(self):
        # 呼叫 GameManager 的 save 方法存檔
        self.game_manager.save("saves/game0.json")
        Logger.info("Game saved successfully!")  # 可以在 console 印訊息確認

    def _load_game(self):
        # 呼叫 GameManager 的 load 方法讀檔
        manager = GameManager.load("saves/game0.json")
        if manager:
            self.game_manager = manager
            #self.game_manager.bag.refresh()
            Logger.info("Game loaded successfully!")
        else:
            Logger.error("Failed to load game.")
   
    # ==================== 買賣互動 ====================
    def _buy_item(self):
    #玩家從 NPC 購買物品"""
        if not self.current_shop_npc:
            return
        npc_bag = self.current_shop_npc.inventory  # NPC 的 Bag
        player_bag = self.game_manager.bag       # 玩家 Bag

    # 假設選擇購買第一個物品（你可以改成選擇界面）
        if npc_bag._items_data:
            item = npc_bag._items_data[0]
            count = 1  # 每次買 1 個
            player_bag.add_item(item["name"], count, item["sprite_path"])
            npc_bag.remove_item(item["name"], count)
            Logger.info(f"Bought {item['name']} x{count} from NPC!")

    # 也可以加怪物購買
        if npc_bag._monsters_data:
            monster = npc_bag._monsters_data[0]
            player_bag.add_monster(
                monster["name"],
                monster["level"],
                monster["hp"],
                monster["max_hp"],
                monster["sprite_path"],
                count=1
            )
            npc_bag.remove_monster(monster["name"], monster["level"], count=1)
            Logger.info(f"Bought monster {monster['name']} Lv{monster['level']}!")

    def _sell_item(self):
        #玩家賣物品給 NPC"""
        if not self.current_shop_npc:
            return
        npc_bag = self.current_shop_npc.inventory
        player_bag = self.game_manager.bag

        # 假設賣第一個玩家物品（你可以改成選擇界面）
        if player_bag._items_data:
            item = player_bag._items_data[0]
            count = 1  # 每次賣 1 個
            npc_bag.add_item(item["name"], count, item["sprite_path"])
            player_bag.remove_item(item["name"], count)
            Logger.info(f"Sold {item['name']} x{count} to NPC!")

        # 也可以賣怪物
        if player_bag._monsters_data:
            monster = player_bag._monsters_data[0]
            npc_bag.add_monster(
                monster["name"],
                monster["level"],
                monster["hp"],
                monster["max_hp"],
                monster["sprite_path"],
                count=1
            )
            player_bag.remove_monster(monster["name"], monster["level"], count=1)
            Logger.info(f"Sold monster {monster['name']} Lv{monster['level']} to NPC!")

    def _refresh_shop_item_buttons(self):   #refresh_shop_item_buttons 方法
        self.shop_item_buttons.clear()
        if not self.current_shop_npc or not hasattr(self.current_shop_npc, "inventory"):
            return
        bag = self.current_shop_npc.inventory if self.shop_mode == "buy" else self.game_manager.bag
        # monsters
        for i, monster in enumerate(bag._monsters_data):
            btn_x = GameSettings.SCREEN_WIDTH // 2 - 180 + 100  # 跟 items 一樣
            btn_y = GameSettings.SCREEN_HEIGHT // 2 - 150 + i * 60
            def make_on_click(monster=monster):
                return lambda: self._shop_monster_action(monster)
            self.shop_item_buttons.append(
                ShopItemButton(btn_x, btn_y, 40, 40, make_on_click())
            )
        # items
        for i, item in enumerate(bag._items_data):
            btn_x = GameSettings.SCREEN_WIDTH // 2 + 80 + 220  # 右邊再往右 40 像素
            btn_y = GameSettings.SCREEN_HEIGHT // 2 - 100 + i * 40
            def make_on_click(item=item):
                return lambda: self._shop_item_action(item)
            self.shop_item_buttons.append(
                ShopItemButton(btn_x, btn_y, 40, 40, make_on_click())
            )

    def _shop_item_action(self, item):#shop_item_action 方法
        if self.shop_mode == "buy":
        # 玩家買東西
            self.game_manager.bag.add_item(item["name"], 1, item["sprite_path"])
            self.current_shop_npc.inventory.remove_item(item["name"], 1)
        else:
        # 玩家賣東西
            self.current_shop_npc.inventory.add_item(item["name"], 1, item["sprite_path"])
            self.game_manager.bag.remove_item(item["name"], 1)
        self._refresh_shop_item_buttons()

    def _shop_monster_action(self, monster):
        if self.shop_mode == "buy":
            self.game_manager.bag.add_monster(
            monster["name"], monster["level"], monster["hp"], monster["max_hp"], monster["sprite_path"], count=1
            )
            self.current_shop_npc.inventory.remove_monster(monster["name"], monster["level"], count=1)
        else:
            self.current_shop_npc.inventory.add_monster(
                monster["name"], monster["level"], monster["hp"], monster["max_hp"], monster["sprite_path"], count=1
            )
            self.game_manager.bag.remove_monster(monster["name"], monster["level"], count=1)
        self._refresh_shop_item_buttons()

    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()
        
    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()
        
    @override
    def update(self, dt: float):
        # Store dt for use in draw method
        self._dt = dt
        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        self.setting_button.update(dt)   #setting_button 更新按鈕

        if self.overlay_active:    #overlay 開啟時返回按鈕才會生效。
            self.back_button.update(dt)    
            self.chk_sound.update(dt)     
            self.volume_slider.update(dt) 
            self.save_button.update(dt)   # 更新 save 按鈕
            self.load_button.update(dt)   # 更新 load 按鈕
        
        self.backpack_button.update(dt)  
        if self.backpack_overlay_active:  ##backpack_button更新按鈕
            self.backpack_back_button.update(dt)

        self.navigation_button.update(dt)
        if self.navigation_overlay_active:
            self.navigation_close_button.update(dt)

        # Debug: 印出滑鼠座標與按鈕 hitbox
        from src.core.services import input_manager
        from src.utils.logger import create_logger
        logger = create_logger()
        logger.debug(f"mouse_pos={input_manager.mouse_pos}, back_to_menu_button.hitbox={self.back_to_menu_button.hitbox}")
        self.back_to_menu_button.update(dt)

        # Update player and other data(dt)
        if self.game_manager.player:
            self.game_manager.player.update(dt)

         # if self._chat_overlay:
        #     if _____.key_pressed(...):
        #         self._chat_overlay.____
        #     self._chat_overlay.update(____)
        # Update chat bubbles from recent messages

        # This part's for the chatting feature, we've made it for you.
        # if self.online_manager:
        #     try:
        #         msgs = self.online_manager.get_recent_chat(50)
        #         max_id = self._last_chat_id_seen
        #         now = time.monotonic()
        #         for m in msgs:
        #             mid = int(m.get("id", 0))
        #             if mid <= self._last_chat_id_seen:
        #                 continue
        #             sender = int(m.get("from", -1))
        #             text = str(m.get("text", ""))
        #             if sender >= 0 and text:
        #                 self._chat_bubbles[sender] = (text, now + 5.0)
        #             if mid > max_id:
        #                 max_id = mid
        #         self._last_chat_id_seen = max_id
        #     except Exception:
        #         pass
        #   if self.game_manager.player is not None and self.online_manager is not None:
        #     _ = self.online_manager.update(
        #         self.game_manager.player.position.x, 
        #         self.game_manager.player.position.y,
        #         self.game_manager.current_map.path_name
        #     )

        
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
        for npc in self.game_manager.current_npcs:
            npc.update(dt)

        # 判斷「要不要顯示 shop_button」 
        self.show_shop_button = False
        self.current_shop_npc = None

        for npc in self.game_manager.current_npcs:
            if (
                hasattr(npc, "player_in_range")
                and npc.player_in_range
                and getattr(npc, "interaction", None) == "shop"
            ):
                self.show_shop_button = True
                self.current_shop_npc = npc
                break

        if self.show_shop_button:
            self.shop_button.update(dt)
            
        if self.shop_overlay_active:
            self.shop_close_button.update(dt)
            self.buy_button.update(dt)
            self.sell_button.update(dt)
            for btn in self.shop_item_buttons:
                btn.update(dt)

        self.game_manager.bag.update(dt)
        
        if self.game_manager.player is not None and self.online_manager is not None:
            # 線上同步：將本地玩家位置、地圖、移動狀態、方向傳給 OnlineManager
            self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name,
                self.game_manager.player.is_moving if hasattr(self.game_manager.player, 'is_moving') else True,
                self.game_manager.player.direction.name.lower() if hasattr(self.game_manager.player, 'direction') else "down"
            )


    def _open_overlay(self):       #控制 setting overlay（彈出視窗）是否顯示
        self.overlay_active = True

    def _close_overlay(self):
        self.overlay_active = False #控制backpack overlay


    @override
    def draw(self, screen: pg.Surface):
        font = pg.font.SysFont(None, 24)  # 在這裡定義 font     
        if self.game_manager.player:
            '''
            [TODO HACKATHON 3]
            Implement the camera algorithm logic here
            Right now it's hard coded, you need to follow the player's positions
            you may use the below example, but the function still incorrect, you may trace the entity.py
            
            camera = self.game_manager.player.camera
            '''
      
            player = self.game_manager.player
            # zoom_out < 1.0 => see more world (wider view). 調整到 0.4~0.7 試試
            zoom_out = self._zoom_out
            # 建立一個較大的場景 surface（world-space），把世界畫上去再縮小到螢幕
            scene_w = int(GameSettings.SCREEN_WIDTH / zoom_out)
            scene_h = int(GameSettings.SCREEN_HEIGHT / zoom_out)
            scene_surf = pg.Surface((scene_w, scene_h))
            scene_surf.fill((0,0,0))

            # 讓相機以玩家為中心（camera 是世界座標的左上角）
            camera = PositionCamera(
                int(player.position.x - scene_w // 2),
                int(player.position.y - scene_h // 2)
            )

            # 在 scene_surf 上畫地圖與角色（會看到更多地圖）
            self.game_manager.current_map.draw(scene_surf, camera)

            for npc in self.game_manager.current_npcs:
                npc.draw(scene_surf, camera)
            # --- 畫線上玩家 ---
            if self.online_manager:
                list_online = self.online_manager.get_list_players()
                
                for op in list_online:
                    if op["map"] != self.game_manager.current_map.path_name:
                        continue

                    pid = op["id"]
                    direction = op.get("direction", "down")
                    moving = op.get("moving", False)
                    pos = Position(op["x"], op["y"])

                    if pid not in self.online_animations:
                        self.online_animations[pid] = Animation(
                            "character/ow1.png",
                            ["down", "left", "right", "up"],
                            4,
                            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
                        )
                    anim = self.online_animations[pid]
                    anim.set_direction(direction)
                    anim.set_moving(moving)
                    anim.rect.topleft = (pos.x - camera.x, pos.y - camera.y)
                    anim.update(self._dt)
                    anim.draw(scene_surf)
                    anim.update(self._dt)
                    anim.draw(scene_surf)
                # end for online players

            # Draw chat bubbles above online players (world-space)
            try:
                self._draw_chat_bubbles(scene_surf, camera)
            except Exception:
                pass
            # --- 畫本地玩家 ---
            player.draw(scene_surf, camera)
            for enemy in self.game_manager.current_enemy_trainers:
                enemy.draw(scene_surf, camera)

            # 在 gym 地圖門口左側畫一個按鈕
            try:
                self._draw_gym_door_button(scene_surf, camera, zoom_out)
            except Exception:
                pass

            # 縮放回實際螢幕（玩家會在畫面中心，視野變寬）
            scaled = pg.transform.smoothscale(scene_surf, (GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT))
            screen.blit(scaled, (0, 0))

            # --- 花/雪效果 ---
            if self._falling_flower:
                self._draw_flower_effect(screen)
            if self._falling_snow:
                self._draw_snow_effect(screen)
                def _draw_flower_effect(self, screen: pg.Surface):
                    # 這裡簡單畫 30 個隨機飄落的花瓣
                    import random
                    for i in range(30):
                        x = random.randint(0, GameSettings.SCREEN_WIDTH)
                        y = random.randint(0, GameSettings.SCREEN_HEIGHT)
                        pg.draw.ellipse(screen, (255, 192, 203), (x, y, 16, 8))  # 粉紅色花瓣

                def _draw_snow_effect(self, screen: pg.Surface):
                    import random
                    for i in range(30):
                        x = random.randint(0, GameSettings.SCREEN_WIDTH)
                        y = random.randint(0, GameSettings.SCREEN_HEIGHT)
                        pg.draw.circle(screen, (220, 220, 255), (x, y), 6)  # 淡藍色雪花
            # Draw chat overlay on top of world (if present)
            if getattr(self, '_chat_overlay', None):
                try:
                    self._chat_overlay.draw(screen)
                except Exception:
                    pass

            #迷你地圖
            self.game_manager.current_map.draw_minimap(screen,self.game_manager.player.position)
            
            
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)
            # Draw chat overlay even when not using scaled scene
            if getattr(self, '_chat_overlay', None):
                try:
                    self._chat_overlay.draw(screen)
                except Exception:
                    pass

      
        # 畫按鈕
        self.setting_button.draw(screen) 
             
         # [新增] 如果 overlay 開啟，畫遮罩與彈窗
        if self.overlay_active:
            # 畫半透明黑色背景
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

            # overlay上的返回按鈕
            self.back_button.draw(screen)
            self.chk_sound.draw(screen) 
            self.volume_slider.draw(screen)
            self.save_button.draw(screen)  # <-- 畫 save 按鈕
            self.load_button.draw(screen)
    
        self.backpack_button.draw(screen)

        if self.backpack_overlay_active:
            # 畫遮罩
            overlay_w, overlay_h = 650, 450
            overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
            overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_h) // 2
            mask = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            mask.fill((0, 0, 0, 128))
            screen.blit(mask, (0, 0))
            # 畫背包內容（只在這裡呼叫！）
            self.game_manager.bag.draw(screen, overlay_x, overlay_y, overlay_w, overlay_h)
            # 畫關閉按鈕（右上角）
            self.backpack_back_button.x = overlay_x + overlay_w - 100  # 按鈕寬度是 40
            self.backpack_back_button.y = overlay_y -10

            self.backpack_back_button.draw(screen)
        
        # if self.online_manager and self.game_manager.player:
        #     list_online = self.online_manager.get_list_players()
        #     for player in list_online:
        #         if player["map"] == self.game_manager.current_map.path_name:
        #             cam = self.game_manager.player.camera
        #             pos = cam.transform_position_as_position(Position(player["x"], player["y"]))
        #             self.sprite_online.update_pos(pos)
        #             self.sprite_online.draw(screen)
         # try:
            #     self._draw_chat_bubbles(...)
            # except Exception:
            #     pass
    #def _draw_chat_bubbles(self, screen: pg.Surface, camera: PositionCamera) -> None:
        
        # if not self.online_manager:
        #     return
        # REMOVE EXPIRED BUBBLES
        # now = time.monotonic()
        # expired = [pid for pid, (_, ts) in self._chat_bubbles.items() if ts <= now]
        # for pid in expired:
        #     self._chat_bubbles.____(..., ...)
        # if not self._chat_bubbles:
        #     return

        # DRAW LOCAL PLAYER'S BUBBLE
        # local_pid = self.____
        # if self.game_manager.player and local_pid in self._chat_bubbles:
        #     text, _ = self._chat_bubbles[...]
        #     self._draw_bubble_for_pos(..., ..., ..., ..., ...)

        # DRAW OTHER PLAYERS' BUBBLES
        # for pid, (text, _) in self._chat_bubbles.items():
        #     if pid == local_pid:
        #         continue
        #     pos_xy = self._online_last_pos.____(..., ...)
        #     if not pos_xy:
        #         continue
        #     px, py = pos_xy
        #     self._draw_bubble_for_pos(..., ..., ..., ..., ...)

        pass
        """
        DRAWING CHAT BUBBLES:
        - When a player sends a chat message, the message should briefly appear above
        that player's character in the world, similar to speech bubbles in RPGs.
        - Each bubble should last only a few seconds before fading or disappearing.
        - Only players currently visible on the map should show bubbles.

         What you need to think about:
            ------------------------------
            1. **Which players currently have messages?**
            You will have a small structure mapping player IDs to the text they sent
            and the time the bubble should disappear.

            2. **How do you know where to place the bubble?**
            The bubble belongs above the player's *current position in the world*.
            The game already tracks each player’s world-space location.
            Convert that into screen-space and draw the bubble there.

            3. **How should bubbles look?**
            You decide. The visual style is up to you:
            - A rounded rectangle, or a simple box.
            - Optional border.
            - A small triangle pointing toward the character's head.
            - Enough padding around the text so it looks readable.

            4. **How do bubbles disappear?**
            Compare the current time to the stored expiration timestamp.
            Remove any bubbles that have expired.

            5. **In what order should bubbles be drawn?**
            Draw them *after* world objects but *before* UI overlays.

        Reminder:
        - For the local player, you can use the self.game_manager.player.position to get the player's position
        - For other players, maybe you can find some way to store other player's last position?
        - For each player with a message, maybe you can call a helper to actually draw a single bubble?
        """

    #def _draw_chat_bubble_for_pos(self, screen: pg.Surface, camera: PositionCamera, world_pos: Position, text: str, font: pg.font.Font):
        
        """
        Steps:
            ------------------
            1. Convert a player’s world position into a location on the screen.
            (Use the camera system provided by the game engine.)

            . Decide where "above the player" is.
            Typically a little above the sprite’s head.

            3. Measure the rendered text to determine bubble size.
            Add padding around the text.
            """



            

        if self.show_shop_button:
            self.shop_button.draw(screen)
        
        # DEBUG: draw hitbox outline so we can see if mouse overlaps or if it's covered
        if GameSettings.DEBUG:
            try:
                pg.draw.rect(screen, (255, 0, 0), self.back_to_menu_button.hitbox, 2)
            except Exception:
                pass
        if self.shop_overlay_active:
            # 半透明黑色背景
            mask = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            mask.fill((0, 0, 0, 150))
            screen.blit(mask, (0, 0))

            # 中間灰色視窗
            shop_width, shop_height = 700, 500
            shop_rect = pg.Rect(
                (GameSettings.SCREEN_WIDTH - shop_width) // 2,
                (GameSettings.SCREEN_HEIGHT - shop_height) // 2,
                shop_width,
                shop_height
                )

            pg.draw.rect(screen, (200, 200, 200), shop_rect)
            pg.draw.rect(screen, (255, 255, 255), shop_rect, 3)

            # 標題（可選）
            font = pg.font.SysFont(None, 32)
            title = font.render("SHOP", True, (0, 0, 0))
            screen.blit(title, (shop_rect.x + 20, shop_rect.y + 10))
            # **更新關閉按鈕位置**
            self.shop_close_button.x = shop_rect.right - 40  # 右上角
            self.shop_close_button.y = shop_rect.top + 10
            self.shop_close_button.draw(screen)

            if not self.shop_buttons_initialized:
                self.buy_button.x = shop_rect.x + 220
                self.buy_button.y = shop_rect.y +20

                self.sell_button.x = shop_rect.x + 350
                self.sell_button.y = shop_rect.y +20

             # 同步 Sprite 位置
                self.buy_button.img_button_default.update_pos(Position(self.buy_button.x, self.buy_button.y))
                self.buy_button.img_button_hover.update_pos(Position(self.buy_button.x, self.buy_button.y))
                self.sell_button.img_button_default.update_pos(Position(self.sell_button.x, self.sell_button.y))
                self.sell_button.img_button_hover.update_pos(Position(self.sell_button.x, self.sell_button.y))

                self.shop_buttons_initialized = True

            self.buy_button.draw(screen)
            self.sell_button.draw(screen)
           
            # 畫文字按鈕
            font = pg.font.SysFont(None, 28)
            buy_text = font.render("BUY", True, (0, 0, 0))
            sell_text = font.render("SELL", True, (0, 0, 0))

            # 計算文字置中位置
            buy_text_rect = buy_text.get_rect(center=(self.buy_button.x + 80//2,  # 寬度 80
                                          self.buy_button.y + 40//2)) # 高度 40
            sell_text_rect = sell_text.get_rect(center=(self.sell_button.x + 120//2,  # 寬度 120
                                            self.sell_button.y + 40//2))  # 高度 40

            screen.blit(buy_text, buy_text_rect)
            screen.blit(sell_text, sell_text_rect)

        if self.shop_overlay_active and self.current_shop_npc:
            bag = self.current_shop_npc.inventory if self.shop_mode == "buy" else self.game_manager.bag
            font = pg.font.SysFont(None, 24)
            
            # monsters 左邊
            offset_x = -100 
            x_monster = GameSettings.SCREEN_WIDTH // 2 - 180+ offset_x
            y_monster = GameSettings.SCREEN_HEIGHT // 2 - 150
            for i, monster in enumerate(bag._monsters_data):
                try:
                    img = pg.image.load(os.path.join(ASSETS_DIR, monster["sprite_path"])).convert_alpha()
                    img = pg.transform.scale(img, (36, 36))
                    screen.blit(img, (x_monster, y_monster + i*60))
                except:
                    pg.draw.rect(screen, (255,0,0), (x_monster, y_monster + i*60, 36, 36))
                text = f'{monster["name"]} Lv{monster["level"]} x{monster.get("count",1)}'
                screen.blit(font.render(text, True, (0,0,0)), (x_monster + 50, y_monster + i*60 + 10))
            # items 右邊
            x_item = GameSettings.SCREEN_WIDTH // 2 + 80
            y_item = GameSettings.SCREEN_HEIGHT // 2 - 100
            for i, item in enumerate(bag._items_data):
                try:
                    img = pg.image.load(os.path.join(ASSETS_DIR, item["sprite_path"])).convert_alpha()
                    img = pg.transform.scale(img, (28, 28))
                    screen.blit(img, (x_item, y_item + i*40))
                except:
                    pg.draw.rect(screen, (255,0,0), (x_item, y_item + i*40, 28, 28))
                text = f'{item["name"]} x{item["count"]}'
                screen.blit(font.render(text, True, (0,0,0)), (x_item + 40, y_item + i*40 + 8))


            # 畫每個物品/怪物的按鈕
            for btn in self.shop_item_buttons:
                btn.draw(screen)
          
        self.navigation_button.draw(screen)

        if hasattr(self, 'navigation_overlay_active') and self.navigation_overlay_active:
            # 畫半透明黑色背景
            mask = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            mask.fill((0, 0, 0, 128))
            screen.blit(mask, (0, 0))
            # 畫中間的灰色視窗
            overlay_w, overlay_h = 600, 350
            overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
            overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_h) // 2
            nav_rect = pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)
            pg.draw.rect(screen, (200, 200, 200), nav_rect)
            pg.draw.rect(screen, (255, 255, 255), nav_rect, 4)
            # 顯示地圖名稱列表
            font = pg.font.SysFont(None, 36)
            # gym
            gym_y = overlay_y + 80
            gym_text = font.render("gym", True, (0, 0, 0))
            gym_text_rect = gym_text.get_rect(midleft=(overlay_x + 120, gym_y))
            # 設定按鈕位置在 gym 左側
            self.to_gym_button.hitbox.x = overlay_x + 50
            self.to_gym_button.hitbox.y = gym_y - 24
            self.to_gym_button.update(0)
            self.to_gym_button.draw(screen)
            screen.blit(gym_text, gym_text_rect)
            # shop
            shop_y = overlay_y + 140
            shop_text = font.render("shop", True, (0, 0, 0))
            shop_text_rect = shop_text.get_rect(midleft=(overlay_x + 120, shop_y))
            self.to_shop_button.hitbox.x = overlay_x + 50
            self.to_shop_button.hitbox.y = shop_y - 24
            self.to_shop_button.update(0)
            self.to_shop_button.draw(screen)
            screen.blit(shop_text, shop_text_rect)
            # 畫關閉按鈕
            self.navigation_close_button.x = overlay_x + overlay_w - 50
            self.navigation_close_button.y = overlay_y - 10
            self.navigation_close_button.draw(screen)

        # Gym 門口按鈕觸發的整場透明黑色遮罩
        if getattr(self, "gym_door_overlay_active", False) and self.game_manager.current_map_key == "gym.tmx":
            mask = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            # 半透明黑色
            mask.fill((0, 0, 0, 180))
            screen.blit(mask, (0, 0))

    def _on_navigation_target(self, map_name):
        Logger.info(f"導航到 {map_name}")
        self.navigation_target = map_name
        self.navigation_overlay_active = False
        # 根據地圖名稱取得目標座標（設為傳送點旁的可行走格子）
        target_pos = None
        map_obj = self.game_manager.current_map
        tile_size = GameSettings.TILE_SIZE
        def find_adjacent_walkable(tp_pos):
            cx, cy = int(tp_pos.x // tile_size), int(tp_pos.y // tile_size)
            for dx, dy in [(-1,0),(1,0),(0,-1),(0,1)]:
                nx, ny = cx+dx, cy+dy
                rect = pg.Rect(nx*tile_size, ny*tile_size, tile_size, tile_size)
                if not map_obj.check_collision(rect):
                    return Position(nx*tile_size, ny*tile_size)
            return None
        if map_name == "gym":
            for tp in map_obj.teleporters:
                if tp.destination == "gym.tmx":
                    target_pos = find_adjacent_walkable(tp.pos)
                    break
        elif map_name == "shop":
            # 找到第一個有 interaction=="shop" 的 NPC，導航到他前面
            npc_target = None
            for npc in self.game_manager.current_npcs:
                if getattr(npc, "interaction", None) == "shop":
                    npc_target = npc
                    break
            if npc_target:
                # 目標設為 NPC 上方一格（前面）
                cx, cy = int(npc_target.position.x // tile_size), int(npc_target.position.y // tile_size)
                nx, ny = cx, cy - 1
                rect = pg.Rect(nx*tile_size, ny*tile_size, tile_size, tile_size)
                if not map_obj.check_collision(rect):
                    target_pos = Position(nx*tile_size, ny*tile_size)
        if target_pos:
            path = self._bfs_find_path(self.game_manager.player.position, target_pos)
            if path:
                self.path_to_target = path
                self.path_index = 0
            else:
                Logger.error(f"找不到從玩家到 {map_name} 的路徑")
        else:
            Logger.error(f"找不到 {map_name} 的目標點")

    def _bfs_find_path(self, start_pos, end_pos):
        """BFS 尋路，回傳一串世界座標 (Position) 的路徑。"""
        from collections import deque

        tile_size = GameSettings.TILE_SIZE
        map_obj = self.game_manager.current_map
        start = (int(start_pos.x // tile_size), int(start_pos.y // tile_size))
        end = (int(end_pos.x // tile_size), int(end_pos.y // tile_size))

        queue = deque([start])
        visited = {start: None}
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]

        while queue:
            cur = queue.popleft()
            if cur == end:
                break
            for dx, dy in dirs:
                nx, ny = cur[0] + dx, cur[1] + dy
                if (nx, ny) in visited:
                    continue
                rect = pg.Rect(nx * tile_size, ny * tile_size, tile_size, tile_size)
                if not map_obj.check_collision(rect):
                    visited[(nx, ny)] = cur
                    queue.append((nx, ny))

        # 無路徑
        if end not in visited:
            return []

        # 回溯路徑（從終點一路回到起點）
        path_tiles: list[tuple[int, int]] = []
        cur = end
        while cur is not None:
            path_tiles.append(cur)
            cur = visited[cur]
        path_tiles.reverse()

        return [Position(x * tile_size, y * tile_size) for x, y in path_tiles]

    def _draw_gym_door_button(self, scene_surf: pg.Surface, camera: PositionCamera, zoom_out: float) -> None:
        """在 gym 地圖門口左側畫一個有 hover + 點擊效果的按鈕。"""
        # 只在 gym.tmx 地圖才顯示
        if getattr(self.game_manager, "current_map_key", None) != "gym.tmx":
            return

        if not getattr(self, "gym_door_button_pos", None):
            return
        if self.gym_door_button_img_default is None or self.gym_door_button_img_hover is None:
            return

        # 世界座標轉成 scene_surf 上的位置
        bx, by = camera.transform_position(self.gym_door_button_pos)

        img = self.gym_door_button_img_default
        w, h = img.get_size()

        # 把滑鼠畫面座標反推回 scene_surf 座標
        mx, my = pg.mouse.get_pos()
        if zoom_out > 0:
            mx_scene = int(mx / zoom_out)
            my_scene = int(my / zoom_out)
        else:
            mx_scene, my_scene = mx, my

        rect_scene = pg.Rect(bx, by, w, h)

        mouse_over = rect_scene.collidepoint(mx_scene, my_scene)
        mouse_pressed = pg.mouse.get_pressed()[0]

        if mouse_over:
            img = self.gym_door_button_img_hover
            # 偵測「按下後放開」的一次點擊，切換遮罩開關
            if not mouse_pressed and self._gym_button_was_pressed:
                self.gym_door_overlay_active = not self.gym_door_overlay_active

        self._gym_button_was_pressed = mouse_pressed

        scene_surf.blit(img, (bx, by))


    @override
    def update(self, dt: float):
        # 自動移動玩家（如果有路徑）
        if self.path_to_target and self.path_index < len(self.path_to_target):
            player = self.game_manager.player
            target = self.path_to_target[self.path_index]
            dx = target.x - player.position.x
            dy = target.y - player.position.y
            dist = (dx**2 + dy**2) ** 0.5
            speed = player.speed * dt
            # 自動切換方向
            from src.utils.definition import Direction
            if abs(dx) > abs(dy):
                if dx > 0:
                    player.direction = Direction.RIGHT
                else:
                    player.direction = Direction.LEFT
            else:
                if dy > 0:
                    player.direction = Direction.DOWN
                else:
                    player.direction = Direction.UP
            # 更新動畫
            if hasattr(player, 'animation'):
                player.animation.switch(player.direction.name.lower())
            if dist < speed:
                player.position.x = target.x
                player.position.y = target.y
                self.path_index += 1
            else:
                if abs(dx) > abs(dy):
                    player.position.x += speed if dx > 0 else -speed
                else:
                    player.position.y += speed if dy > 0 else -speed
        # 原本 update 流程
        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        self.setting_button.update(dt)   #setting_button 更新按鈕

        if self.overlay_active:    #overlay 開啟時返回按鈕才會生效。
            self.back_button.update(dt)    
            self.chk_sound.update(dt)     
            self.volume_slider.update(dt) 
            self.save_button.update(dt)   # 更新 save 按鈕
            self.load_button.update(dt)   # 更新 load 按鈕
        
        self.backpack_button.update(dt)  
        if self.backpack_overlay_active:  ##backpack_button更新按鈕
            self.backpack_back_button.update(dt)

        self.navigation_button.update(dt)
        if self.navigation_overlay_active:
            self.navigation_close_button.update(dt)

        # Update player and other data(dt)
        if self.game_manager.player:
            self.game_manager.player.update(dt)

        # --- Chat: toggle overlay with spacebar, update, and poll messages only if open ---
        if self._chat_overlay:
            keys = pg.key.get_pressed()
            if keys[pg.K_SPACE]:
                if not hasattr(self, '_space_last') or not self._space_last:
                    self._toggle_chat_overlay()
                self._space_last = True
            else:
                self._space_last = False

            if self._chat_overlay.is_open:
                try:
                    self._chat_overlay.update(dt)
                except Exception:
                    pass
                # Poll recent chat messages and convert into bubbles
                try:
                    msgs = self._get_recent_chat_messages(50)
                    max_id = getattr(self, '_last_chat_id_seen', 0)
                    now = time.monotonic()
                    online_ids = [p.get('id') for p in self.online_manager.get_list_players()] if self.online_manager else []
                    for m in msgs:
                        mid = int(m.get('id', 0))
                        if mid <= max_id:
                            continue
                        sender = int(m.get('from', -1))
                        text = str(m.get('text', ''))
                        # Debug: log sender and online ids
                        Logger.info(f"[DEBUG] Chat msg from id={sender}, online_ids={online_ids}, local_player_id={getattr(self.game_manager.player, 'player_id', None)}")
                        if sender >= 0 and text:
                            # show bubble for 5 seconds
                            self._chat_bubbles[sender] = (text, now + 5.0)
                        if mid > max_id:
                            max_id = mid
                    self._last_chat_id_seen = max_id
                except Exception:
                    pass

        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
        for npc in self.game_manager.current_npcs:
            npc.update(dt)

        # 判斷「要不要顯示 shop_button」 
        self.show_shop_button = False
        self.current_shop_npc = None

        for npc in self.game_manager.current_npcs:
            if (
                hasattr(npc, "player_in_range")
                and npc.player_in_range
                and getattr(npc, "interaction", None) == "shop"
            ):
                self.show_shop_button = True
                self.current_shop_npc = npc
                break

        if self.show_shop_button:
            self.shop_button.update(dt)
            
        if self.shop_overlay_active:
            self.shop_close_button.update(dt)
            self.buy_button.update(dt)
            self.sell_button.update(dt)
            for btn in self.shop_item_buttons:
                btn.update(dt)

        self.game_manager.bag.update(dt)
        
        if self.game_manager.player is not None and self.online_manager is not None:
            # 已由 Player.update() 處理線上同步，這裡不需重複呼叫
            pass
            
    def _open_navigation_overlay(self):
        self.navigation_overlay_active = True

    def _close_navigation_overlay(self):
        self.navigation_overlay_active = False

    def _draw_chat_bubbles(self, surf: pg.Surface, camera: PositionCamera) -> None:
        """Draws brief speech bubbles above players who recently chatted. Expects surf to be a world-space surface (same coords as camera)."""
        if not getattr(self, '_chat_bubbles', None):
            return
        font = pg.font.SysFont(None, 20)
        now = time.monotonic()
        # 建立 id->pos 對照表，包含本地玩家與所有線上玩家
        id2pos = {}
        if self.game_manager.player and hasattr(self.game_manager.player, 'player_id'):
            id2pos[self.game_manager.player.player_id] = self.game_manager.player.position
        if self.online_manager:
            for p in self.online_manager.get_list_players():
                pid = p.get('id')
                if pid is not None:
                    id2pos[pid] = Position(p.get('x', 0), p.get('y', 0))
        # 畫所有有泡泡的玩家
        for pid, (text, expire_ts) in list(self._chat_bubbles.items()):
            if not text or expire_ts <= now:
                continue
            pos = id2pos.get(pid)
            if pos is None:
                continue
            # screen-space coordinates on the world surface
            sx = int(pos.x - camera.x)
            sy = int(pos.y - camera.y) - 32
            text_surf = font.render(text, True, (0,0,0))
            padding = 6
            w, h = text_surf.get_size()
            rect = pg.Rect(sx - w//2 - padding, sy - h - padding, w + padding*2, h + padding*2)
            pg.draw.rect(surf, (255,255,255), rect, border_radius=6)
            pg.draw.rect(surf, (0,0,0), rect, 2, border_radius=6)
            tri = [(sx, sy + 4), (sx-8, sy+14), (sx+8, sy+14)]
            pg.draw.polygon(surf, (255,255,255), tri)
            pg.draw.polygon(surf, (0,0,0), tri, 2)
            surf.blit(text_surf, (rect.x + padding, rect.y + padding))


#這個元件負責顯示在每個物品右側，並處理點擊事件。
class ShopItemButton:  
    def __init__(self, x, y, width, height, on_click):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.on_click = on_click
        self.image = pg.image.load(os.path.join(ASSETS_DIR, "UI", "button_shop.png")).convert_alpha()
        self.image_hover = pg.image.load(os.path.join(ASSETS_DIR, "UI", "button_shop_hover.png")).convert_alpha()
        self.hovered = False
        self._was_pressed = False
    def update(self, dt):
        mouse_pos = pg.mouse.get_pos()
        mouse_pressed = pg.mouse.get_pressed()[0]
        rect = pg.Rect(self.x, self.y, self.width, self.height)
        self.hovered = rect.collidepoint(mouse_pos)
        if (
            self.hovered
            and  not mouse_pressed
            and self._was_pressed   
            and self.on_click
        ):
            self.on_click()
        self._was_pressed = mouse_pressed  

    def draw(self, screen):
        img = self.image_hover if self.hovered else self.image
        screen.blit(img, (self.x, self.y))


