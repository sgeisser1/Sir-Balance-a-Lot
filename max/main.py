# in main.py
from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from utils.integrators import rk4_step, euler_step
import yaml
import numpy as np
import os

print(os.listdir('max/configs'))  # Ensure the configs directory exists

# Load the configuration
with open('max/configs/disk_rod_default.yml', 'r') as file:
    config = yaml.safe_load(file)

print("Configuration loaded:", config)
system = DiskRod(config)
engine = PhysicsEngine(system, integrator=rk4_step, dt=0.01)

initial_state = [np.deg2rad(330), 0.0, np.deg2rad(5), 0.0]  # [alpha, alpha_dot, beta, beta_dot]

history = engine.run_simulation(3.0, initial_state, action_policy=lambda t: 0)