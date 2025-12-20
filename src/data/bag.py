import pygame as pg
import json
from src.utils import GameSettings
from src.utils.definition import Monster, Item


class Bag:
    _monsters_data: list[Monster]
    _items_data: list[Item]

    def __init__(self, monsters_data: list[Monster] | None = None, items_data: list[Item] | None = None):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []

        self.shop_mode = "buy"  # 買或賣模式
        self.shop_item_buttons = []  # 存儲每個物品的購買/出售按鈕

    def update(self, dt: float):
        pass


    def draw(self, screen: pg.Surface, overlay_x=None, overlay_y=None, overlay_w=500, overlay_h=350):
        if overlay_x is None:
            overlay_x = (GameSettings.SCREEN_WIDTH - overlay_w) // 2
        if overlay_y is None:
            overlay_y = (GameSettings.SCREEN_HEIGHT - overlay_h) // 2


        overlay_rect = pg.Rect(overlay_x, overlay_y, overlay_w, overlay_h)
        pg.draw.rect(screen, (240, 240, 240), overlay_rect)
        pg.draw.rect(screen, (0, 0, 0), overlay_rect, 3)

        font = pg.font.SysFont(None, 24)
        gap = 10

        # 左邊怪物
        x_monster = overlay_x + 20
        y_monster = overlay_y + 20
        for i, monster in enumerate(self._monsters_data):
        # 圖片
            try:
                img = pg.image.load("assets/images/" + monster["sprite_path"]).convert_alpha()
                img = pg.transform.scale(img, (36, 36))

                spacing = 60  # 垂直間距改成 60
                screen.blit(img, (x_monster, y_monster + i*spacing))

            except:
                pg.draw.rect(screen, (255,0,0), (x_monster, y_monster + i*60, 48, 48))

            # 文字
            text = f'{monster["name"]} Lv{monster["level"]} HP:{monster["hp"]}/{monster["max_hp"]} x{monster.get("count",1)}'
            screen.blit(font.render(text, True, (0,0,0)), (x_monster + 60, y_monster + i*60 + 20))

        # 右邊道具
        x_item = overlay_x + overlay_w//2 + 80
        y_item = overlay_y + 50
        for i, item in enumerate(self._items_data):
            try:
                img = pg.image.load("assets/images/" + item["sprite_path"]).convert_alpha()
                img = pg.transform.scale(img, (28, 28 ))
                screen.blit(img, (x_item, y_item + i*40))
            except:
                pg.draw.rect(screen, (255,0,0), (x_item, y_item + i*40, 32, 32))

            text = f'{item["name"]} x{item["count"]}'
            screen.blit(font.render(text, True, (0,0,0)), (x_item + 40, y_item + i*40 + 8))


    def to_dict(self) -> dict[str, object]:
        return {
            "monsters": list(self._monsters_data),
            "items": list(self._items_data)
        }
    
    def add_monster(self, name: str, level: int, hp: int, max_hp: int, sprite_path: str,count:int=1):
        for monster in self._monsters_data:
            if monster["name"] == name and monster["level"] == level:
                if "count" in monster:
                    monster["count"] += 1
                else:
                    monster["count"] = 2
                return
        monster: Monster = {
            "name": name,
            "level": level,
            "hp": hp,
            "max_hp": max_hp,
            "sprite_path": sprite_path,
            "count": count
        }
        self._monsters_data.append(monster)

    def add_item(self, name: str, count: int, sprite_path: str):
        item: Item = {"name": name, "count": count, "sprite_path": sprite_path}
        # 合併同類項或新增
        for it in self._items_data:
            if it["name"] == name:
                it["count"] += count
                return
        self._items_data.append(item)

    def remove_item(self, name: str, count: int = 1, auto_restock: bool = False):
        for it in self._items_data:
            if it["name"] == name:
                it["count"] -= count
                if it["count"] <= 0:
                    if auto_restock:
                        it["count"] = 20  # 自動補 20
                    else:
                        self._items_data.remove(it)  # 直接刪除
                return

    def remove_monster(self, name: str, level: int, count: int = 1):
        for mon in self._monsters_data:
            if mon["name"] == name and mon["level"] == level:
                mon["count"] -= count
                if mon["count"] <= 0:
                    self._monsters_data.remove(mon)
                return
    def get_item(self, name: str):#查詢物品/怪物
        for it in self._items_data:
            if it["name"] == name:
             return it
        return None

    def get_monster(self, name: str, level: int):
        for mon in self._monsters_data:
            if mon["name"] == name and mon["level"] == level:
                return mon
        return None

    # 玩家買 NPC 道具
    # 玩家買 NPC 道具（和 monster 買賣一致，合併/新增，賣時減少/移除）
    def buy_item(player_bag: "Bag", npc_bag: "Bag", item_name: str, count: int = 1):
        item = npc_bag.get_item(item_name)
        if not item:
            return
        # 合併/新增
        player_bag.add_item(item["name"], count, item["sprite_path"])
        # npc 減少/自動補貨
        npc_bag.remove_item(item_name, count, auto_restock=True)

    # 玩家賣道具給 NPC（和 monster 買賣一致，合併/新增，賣時減少/移除）
    def sell_item(player_bag: "Bag", npc_bag: "Bag", item_name: str, count: int = 1):
        item = player_bag.get_item(item_name)
        if not item:
            return
        # 合併/新增
        npc_bag.add_item(item["name"], count, item["sprite_path"])
        # backpack 減少/直接刪除
        player_bag.remove_item(item_name, count, auto_restock=False)




    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Bag":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        bag = cls(monsters, items)
        return bag

    def save(self):
        self.game_manager.save("saves/game0.json")