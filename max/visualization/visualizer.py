class Visualizer:
    def __init__(self, history, config):
        """
        Initializes the visualizer with simulation results and system parameters.
        """
        self.history = history
        self.config = config # Contains R, L, etc.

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