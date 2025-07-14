import matplotlib.pyplot as plt
import numpy as np
import time

import matplotlib.animation as animation

from systems.base_system import BaseSystem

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

    def create_animation(self, filename="simulation.mp4"):
        """
        Generates an animation of the system moving.
        (e.g., using Matplotlib's Animation API)
        """
        # ... animation setup ...
        # In the animation's update function, you'd call
        # self._get_cartesian_coords() for each time step in the history.
        pass

    def animation(self, history: dict):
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
        data = [(t, state) for t, state in zip(time_data, state_data)]

        # Bin data down to 30 FPS
        if 1/dt > 30.0:
            data = data[::int(1/(30*dt))]

        tic = time.time()
        ani = animation.FuncAnimation(fig, self.system.update_animation, frames=data)
        ani.save("simulation.mp4", writer='ffmpeg', fps=30)
        toc = time.time()

        print(f"Time spent to make animation: {toc - tic:.2f} seconds")