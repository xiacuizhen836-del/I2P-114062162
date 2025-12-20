import pygame as pg
from src.utils import GameSettings
from src.utils.element import Element, is_strong_against, is_weak_against
from src.scenes.scene import Scene
from typing import override
from src.sprites import BackgroundSprite
from src.sprites import Sprite
# input manager for mouse checks
from src.interface.components.button import Button
from src.core.services import input_manager
#from src.core.services import scene_manager

class BattleScene(Scene):
    def __init__(self, scene_manager, player_element: Element = Element.WATER, enemy_element: Element = Element.FIRE):
        # battle result overlay
        self.result_overlay_active = False
        self.result = None  # 'win' or 'lose'
        self.result_button = None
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

        # create Button components (default img, hover img, x, y, w, h, on_click)
        # create Button components and space them evenly
        spacing = 20
        total_w = 4 * self.button_width + 3 * spacing
        start_x = self.cx - total_w // 2
        bx_attack = start_x
        bx_item = start_x + (self.button_width + spacing) * 1
        bx_switch = start_x + (self.button_width + spacing) * 2
        bx_run = start_x + (self.button_width + spacing) * 3

        self.attack_button = Button(
            "UI/UI_Flat_Button01a_3.png",
            "UI/UI_Flat_Button01a_1.png",
            bx_attack, self.cy, self.button_width, self.button_height,
            on_click=self.player_attack
        )
        self.item_button = Button(
            "UI/UI_Flat_Button01a_2.png",
            "UI/UI_Flat_Button01a_3.png",
            bx_item, self.cy, self.button_width, self.button_height,
            on_click=self._toggle_item_overlay
        )
        # switch button to show monsters in backpack
        self.switch_button = Button(
            "UI/UI_Flat_Button01a_2.png",
            "UI/UI_Flat_Button01a_3.png",
            bx_switch, self.cy, self.button_width, self.button_height,
            on_click=self._toggle_monster_overlay
        )
        self.run_button = Button(
            "UI/UI_Flat_Button01a_3.png",
            "UI/UI_Flat_Button01a_1.png",
            bx_run, self.cy, self.button_width, self.button_height,
            on_click=self.player_run
        )

        self.player_sprite = Sprite("menu_sprites/menusprite6.png", (150, 150))
        self.enemy_sprite  = Sprite("menu_sprites/menusprite4.png", (150, 150))

        # Elements for player and enemy
        self.player_element = player_element
        self.enemy_element = enemy_element

        # 回合控制
        self.action_in_progress = False
        self.enemy_attack_delay = 500  # 敵人攻擊延遲（毫秒）
        self.enemy_attack_timer = 0  # 計時器

        # item overlay / monster overlay state and dynamic buttons
        self.item_overlay_active = False
        self.monster_overlay_active = False
        self._monster_buttons: list[Button] = []
        self._item_overlay_item_buttons: list[Button] = []
        self._item_overlay_monster_buttons: list[Button] = []
        self.active_monster: dict | None = None
        self.battled_monsters: list[dict] = []
        # currently selected item in the ITEMS overlay for targeted use
        self._selected_item_for_use: dict | None = None
        # 攻擊力加成（例如 Strength Potion 使用後 1.5）
        self._attack_buff_multiplier: float = 1.0
        # 防禦力加成（例如 Defense Potion 使用後 1.5，等效傷害除以 1.5）
        self._defense_buff_multiplier: float = 1.0
        # Heal Potion 本場最多可用次數
        self._heal_potion_used: int = 0
        self._heal_potion_max_use: int = 3

        # 初始化戰鬥狀態
        self.reset()   #######
    def reset(self):
        self.result_overlay_active = False
        self.result = None
        self.result_button = None
        self.background_color = (50, 50, 50)
        self.player_hp = 100
        self.enemy_hp = 100
        self.turn = "player"
        self.item_count = 3
        self.item_heal_value = 30
        self._attack_buff_multiplier = 1.0
        self._defense_buff_multiplier = 1.0
        self._heal_potion_used = 0
        self.action_in_progress = False
        self.enemy_attack_timer = 0    ####
        # clear battled monsters and overlay button lists at the start of each battle
        self.battled_monsters = []
        self._item_overlay_item_buttons.clear()
        self._item_overlay_monster_buttons.clear()
        self._selected_item_for_use = None
        # default enemy pool if none provided earlier
        default_pool = [
            {"name": "Wild Rattler", "level": 20, "hp": 130, "max_hp": 100, "sprite_path": "sprites/sprite1.png", "element": Element.GRASS},
            {"name": "Wild Crawler", "level": 15, "hp": 140, "max_hp": 120, "sprite_path": "sprites/sprite5.png", "element": Element.FIRE},
            {"name": "Wild Pikachu", "level": 22, "hp": 130, "max_hp": 200, "sprite_path": "sprites/sprite6.png", "element": Element.WATER},
            {"name": "Wild Raticate", "level": 35, "hp": 100, "max_hp": 150, "sprite_path": "sprites/sprite4.png", "element": Element.FIRE},
            {"name": "Wild Oddish", "level": 10, "hp": 160, "max_hp": 220, "sprite_path": "sprites/sprite3.png", "element": Element.GRASS},
            {"name": "Wild Ember", "level": 8, "hp": 120, "max_hp": 180, "sprite_path": "sprites/sprite2.png", "element": Element.WATER},
        ]

        # try loading enemy_pool from save file if provided
        save_path = "saves/game0.json"
        try:
            import json, os
            if os.path.exists(save_path):
                with open(save_path, 'r', encoding='utf-8') as sf:
                    sd = json.load(sf)
                    file_pool = sd.get('enemy_pool')
                    if isinstance(file_pool, list) and file_pool:
                        # convert element string to Element enum when necessary
                        converted = []
                        for ent in file_pool:
                            e = dict(ent)
                            elem = e.get('element')
                            if isinstance(elem, str):
                                try:
                                    e['element'] = Element[elem.upper()]
                                except Exception:
                                    # ignore conversion failure, keep as-is
                                    pass
                            converted.append(e)
                        self.enemy_pool = converted
                    else:
                        if not hasattr(self, 'enemy_pool') or self.enemy_pool is None:
                            self.enemy_pool = default_pool
            else:
                if not hasattr(self, 'enemy_pool') or self.enemy_pool is None:
                    self.enemy_pool = default_pool
        except Exception:
            if not hasattr(self, 'enemy_pool') or self.enemy_pool is None:
                self.enemy_pool = default_pool
        self.enemy_index = 0
        self._load_current_enemy()

    def _get_item_overlay_rect(self):
        # geometry shared by item and monster overlays
        overlay_w = 880
        overlay_h = 480
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
        overlay_y = GameSettings.SCREEN_HEIGHT - overlay_h - 40
        return pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)

    def _get_monster_overlay_rect(self):
        # slightly narrower overlay used for the SWITCH (monster) window
        overlay_w = 520
        overlay_h = 440
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
        overlay_y = GameSettings.SCREEN_HEIGHT - overlay_h - 40
        return pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)

    def _build_item_overlay_buttons(self):
        # Rebuild buttons for items and battled monsters in the item overlay
        self._item_overlay_item_buttons.clear()
        self._item_overlay_monster_buttons.clear()
        try:
            gs = self.scene_manager.get_scene("game")
            bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
        except Exception:
            bag = None
        if not bag:
            return

        # Geometry must match draw(): overlay_w/h/x/y, start_y, line_h
        overlay_w = 880
        overlay_h = 480
        overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
        overlay_y = GameSettings.SCREEN_HEIGHT - overlay_h - 40
        start_y = overlay_y + 64
        line_h = 52

        items = getattr(bag, '_items_data', [])
        btn_w, btn_h = 40, 28
        # place item buttons near the middle (right edge of left column)
        item_btn_x = overlay_x + overlay_w // 2 - btn_w - 32
        for i, it in enumerate(items):
            iy = start_y + i * line_h
            b = Button(
                "UI/UI_Flat_Button01a_2.png",
                "UI/UI_Flat_Button01a_3.png",
                item_btn_x, iy + 10, btn_w, btn_h,
                # 選擇一個道具，下一步再點選怪物來使用
                on_click=(lambda item=it: self._select_battle_item(item))
            )
            self._item_overlay_item_buttons.append(b)

        battled = getattr(self, 'battled_monsters', [])
        monster_line_h = 60
        # shift monsters and buttons further to the right
        right_start_x = overlay_x + int(overlay_w * 0.6)
        monster_btn_x = right_start_x - btn_w - 16
        for j, m in enumerate(battled):
            my = start_y + 24 + j * monster_line_h
            b2 = Button(
                "UI/UI_Flat_Button01a_2.png",
                "UI/UI_Flat_Button01a_3.png",
                monster_btn_x, my + 10, btn_w, btn_h,
                # 點選受傷怪物，對其使用先前選擇的道具
                on_click=(lambda mon=m: self._use_selected_item_on_monster(mon))
            )
            self._item_overlay_monster_buttons.append(b2)

    def _select_battle_item(self, item: dict):
        """在 ITEMS 視窗中選擇一個道具。

        - Heal Potion: 設為待使用狀態，接著點怪物按鈕來回復 HP。
        - Strength Potion: 直接消耗 1 個，將攻擊力提高 50%（本場戰鬥持續）。
        - Defense Potion: 直接消耗 1 個，將防禦力提高 50%（本場戰鬥持續）。
        """
        name = item.get('name', '')

        # Strength Potion：立即套用攻擊力加成，並扣除背包數量
        if name == "Strength Potion":
            # 設為 1.5 倍攻擊
            self._attack_buff_multiplier = 1.5

            # 從背包扣 1 瓶 Strength Potion
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            if bag is not None:
                bag.remove_item(name, 1)

            # 更新 ITEMS 按鈕顯示數量
            self._selected_item_for_use = None
            self._build_item_overlay_buttons()
            return

        # Defense Potion：立即套用防禦力加成，並扣除背包數量
        if name == "Defense Potion":
            # 設為 1.5 倍防禦（等效之後受到的傷害除以 1.5）
            self._defense_buff_multiplier = 1.5

            # 從背包扣 1 瓶 Defense Potion
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            if bag is not None:
                bag.remove_item(name, 1)

            # 更新 ITEMS 按鈕顯示數量
            self._selected_item_for_use = None
            self._build_item_overlay_buttons()
            return

        # Heal Potion：等待選擇要治療的怪物，並檢查次數與背包數量
        if name == "Heal Potion":
            # 取得背包數量
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            count = 0
            if bag is not None:
                for it in getattr(bag, '_items_data', []):
                    if it.get('name') == 'Heal Potion':
                        count = it.get('count', 0)
                        break
            # 檢查次數與數量
            if self._heal_potion_used >= self._heal_potion_max_use or count <= 0:
                self._selected_item_for_use = None
            else:
                self._selected_item_for_use = item
        else:
            self._selected_item_for_use = None

    def _use_selected_item_on_monster(self, monster: dict):
        """當前已在 ITEMS 視窗選好道具，再點怪物按鈕時，對該怪物使用道具。"""
        if not self._selected_item_for_use:
            return

        # 只處理 Heal Potion，且次數與數量都要足夠
        if self._selected_item_for_use.get('name') == 'Heal Potion':
            if self._heal_potion_used >= self._heal_potion_max_use:
                self._selected_item_for_use = None
                self._build_item_overlay_buttons()
                return
            # 取得背包數量
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            count = 0
            if bag is not None:
                for it in getattr(bag, '_items_data', []):
                    if it.get('name') == 'Heal Potion':
                        count = it.get('count', 0)
                        break
            if count <= 0:
                self._selected_item_for_use = None
                self._build_item_overlay_buttons()
                return
            # 目前設計：Heal Potion，每次 +30 HP（使用 BattleScene.item_heal_value）
            heal_amount = getattr(self, 'item_heal_value', 30)
            cur_hp = int(monster.get('hp', 0))
            max_hp = int(monster.get('max_hp', cur_hp))
            if cur_hp <= 0 or cur_hp >= max_hp:
                # 不處理已死亡或已滿血
                return
            new_hp = min(cur_hp + heal_amount, max_hp)
            monster['hp'] = new_hp
            # 如果這隻是目前上場的怪，順便更新 HUD
            if getattr(self, 'active_monster', None):
                am = self.active_monster
                if am.get('name') == monster.get('name') and am.get('level') == monster.get('level'):
                    am['hp'] = new_hp
                    self.player_hp = new_hp
            # 從背包扣除道具數量
            if bag is not None:
                bag.remove_item('Heal Potion', 1)
            # 增加本場使用次數
            self._heal_potion_used += 1
            # 使用一次後清除選擇並重建按鈕／讓數量更新
            self._selected_item_for_use = None
            self._build_item_overlay_buttons()
            return
        # 其他道具照舊
        # 目前設計：Heal Potion，每次 +30 HP（使用 BattleScene.item_heal_value）
        heal_amount = getattr(self, 'item_heal_value', 30)
        cur_hp = int(monster.get('hp', 0))
        max_hp = int(monster.get('max_hp', cur_hp))
        if cur_hp <= 0 or cur_hp >= max_hp:
            # 不處理已死亡或已滿血
            return
        new_hp = min(cur_hp + heal_amount, max_hp)
        monster['hp'] = new_hp
        if getattr(self, 'active_monster', None):
            am = self.active_monster
            if am.get('name') == monster.get('name') and am.get('level') == monster.get('level'):
                am['hp'] = new_hp
                self.player_hp = new_hp
        try:
            gs = self.scene_manager.get_scene("game")
            bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
        except Exception:
            bag = None
        if bag is not None:
            item_name = self._selected_item_for_use.get('name')
            if item_name:
                bag.remove_item(item_name, 1)
        self._selected_item_for_use = None
        self._build_item_overlay_buttons()

    def player_attack(self):
        if self.turn != "player" or self.action_in_progress:
            return
        # base damage and Strength Potion buff
        base = 20
        buff = getattr(self, '_attack_buff_multiplier', 1.0)
        dmg = int(base * buff)
        # 屬性相克：水克火、火克草、草克水，相克時傷害 * 2，其餘為普通傷害
        if is_strong_against(self.player_element, self.enemy_element):
            dmg = int(dmg * 2)
        self.enemy_hp -= dmg
        print(f"Enemy HP: {self.enemy_hp} (dmg {dmg})")

    
        new_hp = self.player_hp  # 先取得攻擊前的 hp

        # 目前 player_hp 只在敵人攻擊時減少
        if self.active_monster:
            # 1. 先同步 battled_monsters
            for bm in self.battled_monsters:
                if bm.get('name') == self.active_monster.get('name') and int(bm.get('level', 1)) == int(self.active_monster.get('level', 1)):
                    bm['hp'] = new_hp
                    bm['max_hp'] = bm.get('max_hp', new_hp)
                    self.active_monster['hp'] = new_hp
                    self.active_monster['max_hp'] = bm.get('max_hp', new_hp)
                    break
            # 2. 再同步 bag 裡的怪獸
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            if bag:
                for m in getattr(bag, '_monsters_data', []):
                    if m.get('name') == self.active_monster.get('name') and int(m.get('level', 1)) == int(self.active_monster.get('level', 1)):
                        m['hp'] = new_hp
                        m['max_hp'] = m.get('max_hp', new_hp)
                        break

        if self.enemy_hp <= 0:
            print("Enemy defeated!")
            self.next_enemy()
            # 攻擊結束後重建 monster overlay 按鈕，確保 SWITCH 內容即時刷新
            if self.monster_overlay_active:
                try:
                    gs = self.scene_manager.get_scene("game")
                    bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
                except Exception:
                    bag = None
                mons = getattr(bag, '_monsters_data', []) if bag else []
                self._create_monster_buttons(mons)
            return

        # 攻擊結束後重建 monster overlay 按鈕，確保 SWITCH 內容即時刷新
        if self.monster_overlay_active:
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            mons = getattr(bag, '_monsters_data', []) if bag else []
            self._create_monster_buttons(mons)

        self.start_enemy_turn()

    def _load_current_enemy(self):
        # load enemy from pool at enemy_index
        if not getattr(self, 'enemy_pool', None):
            self.current_enemy = None
            self.enemy_hp = 0
            return
        self.current_enemy = self.enemy_pool[self.enemy_index]
        self.enemy_hp = int(self.current_enemy.get('hp', 100))
        self.enemy_max_hp = int(self.current_enemy.get('max_hp', self.enemy_hp))
        # store name and level for display
        self.enemy_name = self.current_enemy.get('name', 'Enemy')
        self.enemy_level = int(self.current_enemy.get('level', 1))
        if 'element' in self.current_enemy:
            try:
                self.enemy_element = self.current_enemy.get('element', self.enemy_element)
            except Exception:
                pass
        spath = self.current_enemy.get('sprite_path')
        if spath:
            try:
                self.enemy_sprite = Sprite(spath, (150, 150))
            except Exception:
                pass

    def next_enemy(self):
        # advance to next enemy in pool or end battle
        self.enemy_index += 1
        if self.enemy_index < len(self.enemy_pool):
            self._load_current_enemy()
            # reset turn to player
            self.turn = 'player'
            self.action_in_progress = False
        else:
            # no more enemies, player wins
            print("你贏了！敵方所有怪物都被打敗。")
            self.result = 'win'
            self.result_overlay_active = True
            from src.interface.components.button import Button
            cx = GameSettings.SCREEN_WIDTH // 2 + 120
            cy = GameSettings.SCREEN_HEIGHT // 2
            self.result_button = Button(
                "UI/UI_Flat_ButtonCheck01.png",
                "UI/UI_Flat_IconCheck02.png",
                cx, cy-30, 80, 80,
                on_click=self._close_battle_scene
            )

    def player_item(self):
        if self.turn != "player" or self.action_in_progress or self.item_count <= 0:
            return
        self.player_hp += self.item_heal_value
        if self.player_hp > 100:
            self.player_hp = 100
        # sync battle-only monster HP (do not touch bag data)
        if getattr(self, 'active_monster', None):
            self.active_monster['hp'] = self.player_hp
            # also update the copy stored in battled_monsters for display
            for bm in getattr(self, 'battled_monsters', []):
                if bm.get('name') == self.active_monster.get('name') and bm.get('level') == self.active_monster.get('level'):
                    bm['hp'] = self.player_hp
                    bm['max_hp'] = max(bm.get('max_hp', self.player_hp), self.player_hp)
                    break
        self.item_count -= 1
        print(f"Player used item, HP: {self.player_hp}")

        self.start_enemy_turn()

    def _toggle_item_overlay(self):
        self.item_overlay_active = not self.item_overlay_active
        if self.item_overlay_active:
            self._build_item_overlay_buttons()
        else:
            self._item_overlay_item_buttons.clear()
            self._item_overlay_monster_buttons.clear()
            self._selected_item_for_use = None

    def _toggle_monster_overlay(self):
        self.monster_overlay_active = not self.monster_overlay_active
        # when opening, (re)create buttons from bag
        if self.monster_overlay_active:
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None
            mons = getattr(bag, '_monsters_data', []) if bag else []
            self._create_monster_buttons(mons)
        else:
            self._monster_buttons.clear()

    def _create_monster_buttons(self, mons: list[dict]):
        self._monster_buttons.clear()
        rect = self._get_monster_overlay_rect()
        start_x = rect.x + 24
        start_y = rect.y + 56
        line_h = 60
        btn_w, btn_h = 48, 36
        # move monster buttons slightly to the right
        btn_x = start_x + 320
        for i, m in enumerate(mons):
            iy = start_y + i * line_h
            b = Button(
                "UI/UI_Flat_Button01a_2.png",
                "UI/UI_Flat_Button01a_3.png",
                btn_x, iy, btn_w, btn_h,
                on_click=(lambda mon=m: self._select_monster(mon))
            )
            self._monster_buttons.append(b)

    def _select_monster(self, monster: dict):
        """Select a monster for battle.

        We work on a *battle copy* of the monster data, so HP changes only
        affect BattleScene (HUD/overlays) and do NOT modify the bag's
        underlying monster dictionaries.
        """
        # create a local battle-state copy
        battle_mon = {
            'name': monster.get('name', 'Player'),
            'level': int(monster.get('level', 1)),
            'hp': int(monster.get('hp', 100)),
            'max_hp': int(monster.get('max_hp', monster.get('hp', 100))),
            'sprite_path': monster.get('sprite_path'),
            # keep element for display; fill later with normalized value
            'element': None,
        }

        # 決定這隻 monster 的屬性，並更新 battle_mon 與 player_element
        elem_raw = monster.get('element', None)
        elem_val = None
        if isinstance(elem_raw, Element):
            elem_val = elem_raw
        elif isinstance(elem_raw, str):
            try:
                elem_val = Element[elem_raw.upper()]
            except Exception:
                elem_val = None
        if elem_val is None:
            elem_val = getattr(self, 'player_element', None)
        battle_mon['element'] = elem_val
        # 讓之後的傷害判定使用這隻怪的屬性
        if elem_val is not None:
            self.player_element = elem_val

        # update displayed sprite
        try:
            spath = battle_mon.get('sprite_path')
            if spath:
                self.player_sprite = Sprite(spath, (150, 150))
        except Exception:
            pass

        # update displayed HP and remember active monster (battle-only)
        self.player_hp = battle_mon['hp']
        self.active_monster = battle_mon

        # record / update this monster in battled_monsters list for the
        # items overlay (match by name + level)
        found = False
        for bm in getattr(self, 'battled_monsters', []):
            if bm.get('name') == battle_mon['name'] and bm.get('level') == battle_mon['level']:
                bm.update(battle_mon)
                found = True
                break
        if not found:
            self.battled_monsters.append(battle_mon)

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
        base = 15
        # 基礎傷害加上屬性相克
        mult = 1.0
        if is_strong_against(self.enemy_element, self.player_element):
            mult *= 1.5
        elif is_weak_against(self.enemy_element, self.player_element):
            mult *= 0.5
        dmg = int(base * mult)
        # 套用 Defense Potion 的防禦加成（防禦 +50% ≒ 受到傷害 /1.5）
        defense_buff = getattr(self, '_defense_buff_multiplier', 1.0)
        if defense_buff > 1.0:
            dmg = int(dmg / defense_buff)
        if dmg < 1:
            dmg = 1
        self.player_hp -= dmg
        # sync battle-only monster HP (do not touch bag data)
        if getattr(self, 'active_monster', None):
            self.active_monster['hp'] = self.player_hp
            for bm in getattr(self, 'battled_monsters', []):
                if bm.get('name') == self.active_monster.get('name') and bm.get('level') == self.active_monster.get('level'):
                    bm['hp'] = self.player_hp
                    bm['max_hp'] = max(bm.get('max_hp', self.player_hp), self.player_hp)
                    break
        print(f"Player HP: {self.player_hp} (dmg {dmg})")
        if self.player_hp <= 0:
            print("Player defeated!")
            self.result = 'lose'
            self.result_overlay_active = True
            from src.interface.components.button import Button
            cx = GameSettings.SCREEN_WIDTH // 2 + 120
            cy = GameSettings.SCREEN_HEIGHT // 2
            self.result_button = Button(
                "UI/UI_Flat_IconCross01.png",
                "UI/UI_Flat_IconCross02.png",
                cx, cy-30, 80, 80,
                on_click=self._close_battle_scene
            )
            return
        self.turn = "player"
        self.action_in_progress = False

    def _close_battle_scene(self):
        self.result_overlay_active = False
        result = self.result
        self.result = None
        self.result_button = None
        # 切換回主場景
        self.scene_manager.change_scene('game')
        # 取得主場景，觸發花/雪效果
        game_scene = self.scene_manager.get_scene('game')
        if game_scene:
            if result == 'win':
                if hasattr(game_scene, 'start_flower_effect'):
                    game_scene.start_flower_effect()
                else:
                    # fallback: 設定一個 flag
                    game_scene._falling_flower = True
            elif result == 'lose':
                if hasattr(game_scene, 'start_snow_effect'):
                    game_scene.start_snow_effect()
                else:
                    game_scene._falling_snow = True

    @override
    def update(self, dt: float):
        # 如果結算 overlay 開啟，只更新按鈕
        if getattr(self, 'result_overlay_active', False):
            if self.result_button:
                self.result_button.update(dt)
            return
        # 檢查敵人攻擊延遲
        if self.action_in_progress and self.turn == "waiting":
            if pg.time.get_ticks() >= self.enemy_attack_timer:
                print("Enemy attacks!")
                self.enemy_turn()

        # 玩家回合：更新按鈕元件（元件內部處理 hover 與 click）
        if self.turn == "player" and not self.action_in_progress:
            modal_active = getattr(self, 'item_overlay_active', False) or getattr(self, 'monster_overlay_active', False)
            # when an overlay is open, don't update main buttons to avoid click-through
            if not modal_active:
                self.attack_button.update(dt)
                self.item_button.update(dt)
                self.switch_button.update(dt)
                self.run_button.update(dt)
            else:
                # still update overlay-specific controls below
                pass

        # If item/monster overlay is open, allow clicking outside to close it
        if (getattr(self, 'item_overlay_active', False) or getattr(self, 'monster_overlay_active', False)):
            if input_manager.mouse_pressed(1):
                item_rect = self._get_item_overlay_rect()
                monster_rect = self._get_monster_overlay_rect()
                if getattr(self, 'item_overlay_active', False) and not item_rect.collidepoint(input_manager.mouse_pos):
                    self.item_overlay_active = False
                    self._item_overlay_item_buttons.clear()
                    self._item_overlay_monster_buttons.clear()
                if getattr(self, 'monster_overlay_active', False) and not monster_rect.collidepoint(input_manager.mouse_pos):
                    self.monster_overlay_active = False
                    self._monster_buttons.clear()

        # update item/monster overlay buttons if active
        if getattr(self, 'item_overlay_active', False):
            for b in getattr(self, '_item_overlay_item_buttons', []):
                b.update(dt)
            for b in getattr(self, '_item_overlay_monster_buttons', []):
                b.update(dt)

        if getattr(self, 'monster_overlay_active', False):
            for b in getattr(self, '_monster_buttons', []):
                b.update(dt)

    @override
    def draw(self, screen: pg.Surface):
        self.background.draw(screen)
      
       
        # 玩家資訊靠右
        right_x = GameSettings.SCREEN_WIDTH - 50  
        
        item_text = self.font.render(f"Items: {self.item_count}", True, (255, 255, 255))
        item_rect = item_text.get_rect(topright=(right_x, 50))
        screen.blit(item_text, item_rect) 



        # Show current player/active monster info
        if getattr(self, 'active_monster', None):
            am = self.active_monster
            name = am.get('name', 'Player')
            level = am.get('level', 1)
            player_text = self.font.render(f"{name} Lv{level} HP: {self.player_hp}", True, (255, 255, 255))
            player_rect = player_text.get_rect(topright=(right_x, 100))
            screen.blit(player_text, player_rect)

            # show this monster's element if available
            elem_val = am.get('element', None)
            if isinstance(elem_val, Element):
                e_name = elem_val.name.title()
            elif isinstance(elem_val, str):
                e_name = elem_val.title()
            else:
                try:
                    e_name = self.player_element.name.title()
                except Exception:
                    e_name = str(self.player_element)
            elem_text = self.font.render(f"Element: {e_name}", True, (200, 200, 255))
            elem_rect = elem_text.get_rect(topright=(right_x, 140))
            screen.blit(elem_text, elem_rect)
        else:
            player_text = self.font.render(f"Player HP: {self.player_hp}", True, (255, 255, 255))   
            player_rect = player_text.get_rect(topright=(right_x, 100))
            screen.blit(player_text, player_rect)

            # Show player's element
            try:
                pe = self.player_element.name.title()
            except Exception:
                pe = str(self.player_element)
            elem_text = self.font.render(f"Element: {pe}", True, (200, 200, 255))
            elem_rect = elem_text.get_rect(topright=(right_x, 140))
            screen.blit(elem_text, elem_rect)

        screen.blit(self.player_sprite.image, (1000, GameSettings.SCREEN_HEIGHT - 500))
        screen.blit(self.enemy_sprite.image, (100, GameSettings.SCREEN_HEIGHT - 350))


        # 敵人資訊左下距離螢幕邊緣 50 pxs
        try:
            en_name = getattr(self, 'enemy_name', None) or 'Enemy'
            en_lvl = getattr(self, 'enemy_level', None) or 1
            creature_text = self.font.render(f"{en_name} Lv{en_lvl} HP: {self.enemy_hp}/{getattr(self,'enemy_max_hp', self.enemy_hp)}", True, (255, 255, 255))
        except Exception:
            creature_text = self.font.render(f"Enemy HP: {self.enemy_hp}", True, (255, 255, 255))
        creature_rect = creature_text.get_rect(bottomleft=(50, GameSettings.SCREEN_HEIGHT - 100))
        screen.blit(creature_text, creature_rect)

        # Show enemy element near enemy info
        try:
            ee = self.enemy_element.name.title()
        except Exception:
            ee = str(self.enemy_element)
        enemy_elem = self.font.render(f"Element: {ee}", True, (255, 200, 200))
        enemy_elem_rect = enemy_elem.get_rect(bottomleft=(50, GameSettings.SCREEN_HEIGHT - 70))
        screen.blit(enemy_elem, enemy_elem_rect)
        
        # Draw buttons (Button.draw handles image and hover)
        self.attack_button.draw(screen)
        text_surf = self.font.render("ATTACK", True, (0, 0, 0))
        screen.blit(text_surf, text_surf.get_rect(center=self.attack_button.hitbox.center))

        self.item_button.draw(screen)
        text_surf = self.font.render("ITEM", True, (0, 0, 0))
        screen.blit(text_surf, text_surf.get_rect(center=self.item_button.hitbox.center))

        self.switch_button.draw(screen)
        text_surf = self.font.render("SWITCH", True, (0, 0, 0))
        screen.blit(text_surf, text_surf.get_rect(center=self.switch_button.hitbox.center))

        self.run_button.draw(screen)
        text_surf = self.font.render("RUN", True, (0, 0, 0))
        screen.blit(text_surf, text_surf.get_rect(center=self.run_button.hitbox.center))

        # Item overlay (middle-lower square) — list backpack items
        if getattr(self, 'item_overlay_active', False):
            # compute larger square overlay in middle-lower area
            overlay_w = 880
            overlay_h = 480
            overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
            overlay_y = GameSettings.SCREEN_HEIGHT - overlay_h - 40
            overlay_rect = pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)
            # background
            pg.draw.rect(screen, (230, 230, 230), overlay_rect)
            pg.draw.rect(screen, (0, 0, 0), overlay_rect, 3)
            # title
            title_s = self.font.render("ITEMS", True, (0, 0, 0))
            screen.blit(title_s, title_s.get_rect(midtop=(overlay_x + overlay_w // 2, overlay_y + 8)))

            # get bag from game scene
            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None

            item_font = pg.font.SysFont(None, 24)
            start_x = overlay_x + 24
            start_y = overlay_y + 64
            line_h = 52
            if bag is None:
                no_s = item_font.render("No backpack available", True, (100, 100, 100))
                screen.blit(no_s, (start_x, start_y))
            else:
                items = getattr(bag, '_items_data', [])
                for i, item in enumerate(items):
                    iy = start_y + i * line_h
                    # draw item image if possible
                    try:
                        img = pg.image.load("assets/images/" + item.get('sprite_path', '')).convert_alpha()
                        img = pg.transform.scale(img, (36, 36))
                        screen.blit(img, (start_x, iy))
                    except Exception:
                        pg.draw.rect(screen, (200, 0, 0), (start_x, iy, 36, 36))
                    # 顯示名稱與數量
                    count = item.get('count', 0)
                    txt = f"{item.get('name','?')} ×{count}"
                    screen.blit(item_font.render(txt, True, (0, 0, 0)), (start_x + 48, iy + 12))

                # On the right side of the items, list monsters that have fought in this battle
                battled = getattr(self, 'battled_monsters', [])
                right_start_x = overlay_x + int(overlay_w * 0.6)
                right_start_y = start_y
                label = item_font.render("Battled Monsters:", True, (0, 0, 0))
                screen.blit(label, (right_start_x, right_start_y))
                monster_line_h = 60
                for j, m in enumerate(battled):
                    my = right_start_y + 24 + j * monster_line_h
                    # draw monster image
                    try:
                        img_m = pg.image.load("assets/images/" + m.get('sprite_path', '')).convert_alpha()
                        img_m = pg.transform.scale(img_m, (48, 48))
                        screen.blit(img_m, (right_start_x, my))
                    except Exception:
                        pg.draw.rect(screen, (200, 0, 0), (right_start_x, my, 48, 48))
                    # draw monster text next to image, including element and HP
                    name = m.get('name', '?')
                    level = m.get('level', 1)
                    # 若是active_monster，顯示最新hp
                    if self.active_monster and name == self.active_monster.get('name') and int(level) == int(self.active_monster.get('level', 1)):
                        hp = self.player_hp
                        max_hp = m.get('max_hp', hp)
                    else:
                        hp = m.get('hp', 0)
                        max_hp = m.get('max_hp', hp)
                    elem_val = m.get('element', None)
                    if isinstance(elem_val, Element):
                        e_name = elem_val.name.title()
                    elif isinstance(elem_val, str):
                        e_name = elem_val.title()
                    else:
                        e_name = ""
                    txt_m = f"{name} Lv{level} {e_name} HP:{hp}/{max_hp}"
                    screen.blit(item_font.render(txt_m, True, (0, 0, 0)), (right_start_x + 56, my + 8))

                # draw per-row buttons for items and battled monsters
                for b in getattr(self, '_item_overlay_item_buttons', []):
                    try:
                        b.draw(screen)
                    except Exception:
                        pass
                for b in getattr(self, '_item_overlay_monster_buttons', []):
                    try:
                        b.draw(screen)
                    except Exception:
                        pass

        # Monster overlay (same square) — list backpack monsters
        if getattr(self, 'monster_overlay_active', False):
            rect = self._get_monster_overlay_rect()
            pg.draw.rect(screen, (230, 230, 230), rect)
            pg.draw.rect(screen, (0, 0, 0), rect, 3)
            title_s = self.font.render("MONSTERS", True, (0, 0, 0))
            screen.blit(title_s, title_s.get_rect(midtop=(rect.x + rect.w // 2, rect.y + 8)))

            try:
                gs = self.scene_manager.get_scene("game")
                bag = getattr(gs, 'game_manager', None).bag if gs and getattr(gs, 'game_manager', None) else None
            except Exception:
                bag = None

            item_font = pg.font.SysFont(None, 24)
            start_x = rect.x + 24
            start_y = rect.y + 56
            line_h = 60
            if bag is None:
                no_s = item_font.render("No backpack available", True, (100, 100, 100))
                screen.blit(no_s, (start_x, start_y))
            else:
                mons = getattr(bag, '_monsters_data', [])
                for i, m in enumerate(mons):
                    iy = start_y + i * line_h
                    # draw monster image
                    try:
                        img = pg.image.load("assets/images/" + m.get('sprite_path', '')).convert_alpha()
                        img = pg.transform.scale(img, (48, 48))
                        screen.blit(img, (start_x, iy))
                    except Exception:
                        pg.draw.rect(screen, (200, 0, 0), (start_x, iy, 48, 48))
                    # draw text: name, level, element, HP
                    name = m.get('name', '?')
                    level = m.get('level', 1)
                    hp = m.get('hp', 0)
                    max_hp = m.get('max_hp', hp)
                    elem_val = m.get('element', None)
                    if isinstance(elem_val, Element):
                        e_name = elem_val.name.title()
                    elif isinstance(elem_val, str):
                        e_name = elem_val.title()
                    else:
                        e_name = ""
                    txt = f"{name} Lv{level} {e_name} HP:{hp}/{max_hp}"
                    screen.blit(item_font.render(txt, True, (0, 0, 0)), (start_x + 60, iy + 12))
                    # draw monster-specific button if created
                    if i < len(getattr(self, '_monster_buttons', [])):
                        try:
                            self._monster_buttons[i].draw(screen)
                        except Exception:
                            pass

        # 結算 overlay（半透明黑色，覆蓋在既有畫面上）
        if getattr(self, 'result_overlay_active', False):
            s = pg.Surface((GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT), pg.SRCALPHA)
            s.fill((0, 0, 0, 180))  # 半透明黑
            screen.blit(s, (0, 0))
            msg = "You win" if self.result == 'win' else "You lose"
            color = (80, 255, 80) if self.result == 'win' else (255, 80, 80)
            text = self.font.render(msg, True, color)
            tx = GameSettings.SCREEN_WIDTH // 2 - text.get_width() // 2
            ty = GameSettings.SCREEN_HEIGHT // 2 - text.get_height() // 2
            screen.blit(text, (tx, ty))
            if self.result_button:
                self.result_button.draw(screen)

