"""Standalone model location and compatibility imports."""
from app_paths import DEMO
from desk.tabletop.obstacles import ObstacleDetector as _Detector, project_obstacles


class ObstacleDetector(_Detector):
    def __init__(self, model=DEMO / 'models' / 'yolox_s.onnx'):
        super().__init__(model)
