import pygame as pg

#from src.core.managers.scene_manager import scene_manager  # 你的 SceneManager 實例
#from src.entities.enemy_trainer import BattleScene
#from src.core import GameManager


from src.scenes.scene import Scene
from src.utils import Logger

class SceneManager:
    
    _scenes: dict[str, Scene]
    _current_scene: Scene | None = None
    _next_scene: str | None = None
    _transition_active: bool = False
    _transition_time: float = 0.0
    _transition_duration: float = 0.0
    
    def __init__(self):
        Logger.info("Initializing SceneManager")
        self._scenes = {}
        
    def register_scene(self, name: str, scene: Scene) -> None:
        self._scenes[name] = scene
        
    def change_scene(self, scene_name: str) -> None:
        if scene_name in self._scenes:
            Logger.info(f"Changing scene to '{scene_name}'")
            self._next_scene = scene_name
        else:
            raise ValueError(f"Scene '{scene_name}' not found")

    def start_center_open_transition(self, scene_name: str, duration: float = 2.0) -> None:
        """Start a transition where the screen is black and opens from center to sides.

        The target scene is switched immediately, but covered by the black mask
        until the transition finishes.
        """
        if scene_name not in self._scenes:
            raise ValueError(f"Scene '{scene_name}' not found")

        Logger.info(f"Starting center-open transition to '{scene_name}'")

        # Setup transition state
        self._transition_active = True
        self._transition_time = 0.0
        self._transition_duration = max(duration, 0.1)

        # Immediately switch to target scene, but it will be visually covered
        self._next_scene = scene_name
        self._perform_scene_switch()
            
    def update(self, dt: float) -> None:
        # Handle scene transition
        if self._next_scene is not None:
            self._perform_scene_switch()
            
        # Update current scene
        if self._current_scene:
            self._current_scene.update(dt)

        # Update visual transition timing
        if self._transition_active:
            self._transition_time += dt
            if self._transition_time >= self._transition_duration:
                self._transition_active = False
            
    def draw(self, screen: pg.Surface) -> None:
        if self._current_scene:
            self._current_scene.draw(screen)

        # Draw transition overlay on top of current scene if active
        if self._transition_active:
            self._draw_center_open_mask(screen)
            
    def _perform_scene_switch(self) -> None:
        if self._next_scene is None:
            return
            
        # Exit current scene
        if self._current_scene:
            self._current_scene.exit()
        
        self._current_scene = self._scenes[self._next_scene]
        
        # Enter new scene
        if self._current_scene:
            Logger.info(f"Entering {self._next_scene} scene")
            self._current_scene.enter()
            
        # Clear the transition request
        self._next_scene = None

    def get_scene(self, name: str):
        return self._scenes.get(name)

    def _draw_center_open_mask(self, screen: pg.Surface) -> None:
        """Draw a black mask that opens from the center horizontally."""
        width, height = screen.get_size()

        # t from 0 (fully black) to 1 (fully open)
        if self._transition_duration <= 0:
            t = 1.0
        else:
            t = min(max(self._transition_time / self._transition_duration, 0.0), 1.0)

        center_x = width // 2
        gap_half = int(center_x * t)

        # Left black panel
        left_width = center_x - gap_half
        if left_width > 0:
            left_rect = pg.Rect(0, 0, left_width, height)
            pg.draw.rect(screen, (0, 0, 0), left_rect)

        # Right black panel
        right_x = center_x + gap_half
        right_width = width - right_x
        if right_width > 0:
            right_rect = pg.Rect(right_x, 0, right_width, height)
            pg.draw.rect(screen, (0, 0, 0), right_rect)
        