# in main.py
from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from utils.integrators import rk4_step, euler_step
from visualization.visualizer import Visualizer
import yaml
import numpy as np
import os

print(os.listdir('max/configs'))  # Ensure the configs directory exists

# Load the configuration
with open('max/configs/disk_rod_default.yml', 'r') as file:
    config = yaml.safe_load(file)

print("Configuration loaded:", config)
system = DiskRod(config)
engine = PhysicsEngine(system, integrator=rk4_step, dt=config['simulation']['dt'])

initial_state = [np.deg2rad(-45), -1.4, np.deg2rad(-45), 0.0]  # [alpha, alpha_dot, beta, beta_dot]

history = engine.run_simulation(config['simulation']['duration'], 
                                initial_state, 
                                action_policy=lambda t: 0)

counter = 0
for t, state in zip(history['time'], history['states']):
    if counter % 1000 == 0:  # Print every 100th step
        print(f"Time: {t:.2f}, State: {state}")
        # print(f"Time: {t:.2f}, Alpha: {np.rad2deg(state[0]):.2f}, Alpha Dot: {state[1]:.2f}, Beta: {np.rad2deg(state[2]):.2f}, Beta Dot: {state[3]:.2f}")
    counter += 1


print("Simulation completed.")
print(f"Final state: {history['states'][-1]}")
print(f"Total simulation time: {history['time'][-1]:.2f} seconds")
print(f"Total steps: {len(history['states'])}")

# Visualize the results
visualizer = Visualizer(history, config, system)
visualizer.create_animation(history, fps=100, filename="t", config=config)