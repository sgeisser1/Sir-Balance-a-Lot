import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import time
import os
import yaml

import matplotlib.animation as animation

from sir_balance_a_lot.sim import BaseSystem

class Visualizer:
    def __init__(self, history: dict, config: dict, system: BaseSystem):
        """
        Initializes the visualizer with simulation results and system parameters.
        """
        self.history = history
        self.config = config # Contains R, L, etc.
        self.system = system

    def _get_cartesian_coords(self, state):
        """
        A private helper to translate generalized coordinates (theta, phi)
        into plottable (x, y) coordinates for the hinge and rod.
        """
        theta, phi = state[0], state[1]
        R = self.config['disk']['radius']
        L = self.config['rod']['length']
        # ... calculation from the previous explanation ...
        # returns (hinge_pos, rod_com_pos, rod_end_pos)
        pass

    def plot_kinematics(self):
        """
        Creates static plots of angles, velocities, etc., over time.
        (e.g., using Matplotlib)
        """
        # ... plotting code for history['states'] vs history['time'] ...
        pass

    def create_animation(self, history: dict, fps:int = 30, filename: str = "simulation", base_path: str = "animations", config: dict = None) -> None:
        fig, ax = plt.subplots()
        self.system.init_animation_objects(ax)

        # Make figure square
        ax.set_aspect('equal', adjustable='box')
        ax.set_xlim(-1.5, 1.5)
        ax.set_ylim(-1.5, 1.5)
        
        # Create data-package to pass to FuncAnimation: (time, [alpha, alpha_dot, beta, beta_dot])
        time_data = history['time']
        dt = time_data[1] - time_data[0]    # Get time step
        state_data = history['states']

        if 1/dt > fps:
            time_data = time_data[::int(1/(fps*dt))]
            state_data = state_data[::int(1/(fps*dt))]

        data = [(t, state) for t, state in zip(time_data, state_data)]

        # Create directory if it doesn't exist
        if not os.path.exists(base_path):
            os.makedirs(base_path)

        filename = os.path.join(base_path, filename)

        # Save data to csv
        # PD DataFrame with columns ['time', 'alpha', 'alpha_dot', 'beta', 'beta_dot']
        time_data = np.array(time_data).reshape(-1, 1)
        state_data = np.array(state_data)
        df = pd.DataFrame(np.hstack([time_data, state_data]), columns=['time', 'alpha', 'alpha_dot', 'beta', 'beta_dot'])
        df.to_csv(filename + ".csv", index=False)

        tic = time.time()
        ani = animation.FuncAnimation(fig, self.system.update_animation, frames=data)
        ani.save(filename + ".mp4", writer='ffmpeg', fps=fps)
        toc = time.time()

        print(f"Time spent to make animation: {toc - tic:.2f} seconds")

        if config is not None:
            # Save the config as a YAML file
            with open(filename + ".yml", 'w') as yaml_file:
                yaml.dump(config, yaml_file)