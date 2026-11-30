"""Reuse frozen model, constructor and independent checker semantics."""
from pathlib import Path
import sys
import importlib.util

BASE = Path(__file__).resolve().parent
CITY = BASE.parent
ROOT = CITY.parent
sys.path.insert(0, str(CITY))
sys.path.insert(0, str(CITY / 'presolve'))
import algorithm as legacy
import solve_city as core

spec = importlib.util.spec_from_file_location('registered_presolve_runner', CITY / 'presolve/run.py')
legacy_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy_run)
independent = legacy_run.independent

ARMS = ['C0_plain', 'C1_screen', 'C2_no_cut', 'C3_full']
REGIMES = ['finite_burst', 'periodic_burst', 'periodic_flow']
CONDITIONS = ['q0', 'q6_r8', 'q6_r32']
ORDERS = [[0, 1, 3, 2], [1, 2, 0, 3], [2, 3, 1, 0], [3, 0, 2, 1]]


def configure(original, regime, condition):
    master, q = legacy_run.coverage.configure(original, regime, condition)
    master['cfg'].update(solver_threads=1, solver_presolve=True)
    return master, q
