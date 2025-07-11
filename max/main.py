# in main.py
from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from utils.integrators import rk4_step, euler_step
import yaml
import numpy as np

# ... load config ...

system = DiskRod(config)
engine = PhysicsEngine(system, integrator=rk4_step, dt=0.01)

# To use a different integrator, you only change one line:
# engine = PhysicsEngine(system, integrator=euler_step, dt=0.01)

history = engine.run_simulation(...)