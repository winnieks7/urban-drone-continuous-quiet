"""Reuse exactly the frozen ablation endpoints; keep this module name distinct."""
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parent
CITY=BASE.parent
ROOT=CITY.parent
sys.path.insert(0,str(CITY/'ablation'))
import common as parent
from variants import evaluate
core=parent.core
configure=parent.configure
independent=parent.independent
reconstruct=parent.legacy_run.reconstruct
ARMS=['C0_plain','C3_full']
REGIMES=parent.REGIMES
CONDITIONS=parent.CONDITIONS
SEEDS=list(range(801,807))
ENVS=['road_west','road_east','road_shortcuts_west','road_shortcuts_east','road_west_fleet4']
