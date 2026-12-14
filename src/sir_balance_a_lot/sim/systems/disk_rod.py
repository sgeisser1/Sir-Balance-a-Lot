import numpy as np
from .base_system import BaseSystem
from typing import TYPE_CHECKING

if TYPE_CHECKING:                       # Used only for type checking, does not actually import anything.
    import matplotlib.pyplot as plt

class DiskRod(BaseSystem):
    def __init__(self, config: dict):
        """
        Initializes the Disk-Rod system with given parameters.
        
        Args:
            config (dict): Configuration parameters for the disk and rod.
        """
        self.config = config
        
        # Extract parameters from the configuration
        self.g = self.config['environment']['gravity']

        self.m_d = self.config['disk']['mass']
        self.R = self.config['disk']['radius']
        self.r = self.config['disk']['position_joint']   # Radial distance from disk center to rod joint
        # self.I_d = self.config['disk']['inertia']
        self.I_d = 1/2 * self.m_d * self.R**2

        self.m_r = self.config['rod']['mass']
        self.L = self.config['rod']['length']
        self.hinge_position = self.config['rod']['position_joint']
        self.hinge_relative = self.hinge_position / self.L
        # self.I_r = self.config['rod']['inertia']
        self.I_r = self._calculate_rod_inertia()  # About the rod's center of mass, NOT the hinge

        # Friction parameters
        self.friction_alpha = self.config['disk']['friction_alpha']
        self.friction_beta = self.config['rod']['friction_beta']

        # For visualization only (no simulation effect)
        self.rod_diameter = self.hinge_relative * self.L # Some arbitrary definition for visualization

    def _calculate_rod_inertia(self) -> float:
        """Calculates moment of inertia of the rod about its CENTER OF MASS (not about the hinge).

        The EoM (see documentation/dynamics.md) use König's theorem: the translation
        of the center of mass is covered by m_r * v_cm^2 / 2, so I_r must be the
        inertia about the center of mass. The hinge offset m_r * (L/2)^2 is added
        separately in `_M`. Using the inertia about the hinge here would count it twice.
        """
        return 1/12 * self.m_r * self.L**2

    def _M(self, state: np.array) -> np.array:
        """Returns mass matrix M for a given state.

        Note: `self.I_r` is the rod inertia about its center of mass. The terms
        `m_r * (L/2)**2` supply the offset to the hinge (König's theorem).
        """
        # Unpack the state vector
        alpha, alpha_dot, beta, beta_dot = state
        M11 = self.I_d + self.I_r + self.m_r * (self.r**2 + (self.L / 2)**2 + self.r * self.L * np.cos(beta))
        M12 = self.I_r + self.m_r * ((self.L / 2)**2 + 1/2 * self.r * self.L * np.cos(beta))
        M21 = self.I_r + self.m_r * ((self.L / 2)**2 + 1/2 * self.r * self.L * np.cos(beta))
        M22 = self.I_r + self.m_r * (self.L/2)**2
        return np.array([[M11, M12], [M21, M22]])
    
    def _C(self, state: np.array) -> np.array:
        """Returns Coriolis and centrifugal forces vector C for a given state."""
        # Unpack the state vector
        alpha, alpha_dot, beta, beta_dot = state
        C1 = -1/2 * self.m_r * self.r * self.L * np.sin(beta) * beta_dot * (2 * alpha_dot + beta_dot)
        C2 = 1/2 * self.m_r * self.r * self.L * alpha_dot * (- beta_dot * np.sin(beta) + (alpha_dot + beta_dot) * np.sin(beta))
        return np.array([C1, C2])
    
    def _G(self, state: np.array) -> np.array:
        """Returns gravitational forces vector G for a given state."""
        # Unpack the state vector
        alpha, alpha_dot, beta, beta_dot = state
        G1 = self.m_r * self.g * (-self.r * np.sin(alpha) - self.L/2 * np.sin(alpha + beta))
        G2 = -self.m_r * self.g * self.L/2 * np.sin(alpha + beta)
        return np.array([G1, G2])

    def _viscous_damping_torque(self, state: np.array) -> np.array:
        """
        Returns viscous damping torque for disk and rod.
        Follows the formula: T = -b * omega, where b is the friction coefficient (Nms/rad),
        omega the angular velocity (rad/s).
        We already include the '-' sign in the calculation, e.g. the torque already acts
        against the convention for angular velocity (alpha and beta respectively).

        Args:
            state (np.array): Current state of the system [alpha, alpha_dot, beta, beta_dot].
        Returns:
            np.array: Viscous damping torque [T_alpha, T_beta].
        """
        alpha, alpha_dot, beta, beta_dot = state
        T_alpha = -self.friction_alpha * alpha_dot
        T_beta = -self.friction_beta * beta_dot
        return np.array([T_alpha, T_beta])
    
    def get_state_dim(self) -> int:
        """
        Returns the dimension of the state vector.
        
        Returns:
            int: The dimension of the state vector (4 for this system).
        """
        return 4
    
    def get_state_names(self) -> list:
        """
        Returns the names of the state variables.
        
        Returns:
            list: Names of the state variables [alpha, alpha_dot, beta, beta_dot].
        """
        return ['alpha', 'alpha_dot', 'beta', 'beta_dot']
    
    def wrap_state(self, state):
        """
        Wraps the angular states to the range [0, 2*pi).
        """
        state[0] = state[0] % (2 * np.pi)
        state[2] = state[2] % (2 * np.pi)
        return state

    def compute_derivatives(self, state: np.array, action: np.array) -> np.array:
        """
        Computes the derivatives of the system state.
        
        Args:
            state (np.array): Current state of the system [alpha, alpha_dot, beta, beta_dot].
            action (np.array): Torque(s) applied to the system.
        
        Returns:
            np.array: Derivatives of the state [alpha_dot, alpha_ddot, beta_dot, beta_ddot].
        """
        # Unpack the state vector
        alpha, alpha_dot, beta, beta_dot = state

        # Get viscous damping torques
        T = self._viscous_damping_torque(state)

        # Get matricies
        M = self._M(state)
        C = self._C(state)
        G = self._G(state)

        # Compute the accelerations
        try:
            alpha_ddot, beta_ddot = np.linalg.solve(M, action + T - C - G)
        except np.linalg.LinAlgError as e:
            print(f"Mass matrix is singular or not invertible. Check system parameters. {e}")
            alpha_ddot, beta_ddot = 0.0, 0.0  # Fallback in case of singularity
        
        return np.array([alpha_dot, alpha_ddot, beta_dot, beta_ddot])
    
    def init_animation_objects(self, ax: "plt.Axes") -> None:
        """
        Returns the matplotlib objects needed for animation.
        """
        if 'matplotlib.pyplot' not in globals():        # Ensures that matplotlib is imported, but only once!
            import matplotlib.pyplot as plt
            from matplotlib.patches import Circle, Rectangle

        # Create a disk and rod for visualization
        # disk = plt.Circle((0, 0), self.R, edgecolor='black', facecolor='lightgray', animated=True)
        # disk = plt.patches.Ellipse
        self.disk = Circle(xy=(0, 0), radius=self.R, edgecolor='black', 
                           facecolor='lightgray', animated=True)
        

        # Rod
        self.rod = Rectangle(xy=(0,0), width=self.rod_diameter, height=self.L, 
                             angle=0, edgecolor='black', facecolor='linen', animated=True)
        

        # Markers
        self.center = Circle(xy=(0, 0), radius=self.R*0.1, facecolor='red', animated=True)
        self.hinge = Circle(xy=(0,0), radius=self.rod_diameter*0.5,
                            facecolor='green', animated=True)
        self.endeffector = Circle(xy=(0, 0), radius=self.rod_diameter*0.5,
                                  facecolor='blue', animated=True)
        
        # States overlay
        self.state_text = ax.text(1.02, 1.0, '', transform=ax.transAxes,
                                  ha='left', va='top', fontsize=8, color='black',
                                  bbox=dict(facecolor='white', alpha=0.8, edgecolor='none', boxstyle='round'))
        
        # Add items in correct order
        ax.add_patch(self.disk)  # Disk first, so it is at the bottom
        ax.add_patch(self.center)
        ax.add_patch(self.rod)
        ax.add_patch(self.hinge)
        ax.add_patch(self.endeffector)
    
        # Add the state text
        ax.add_artist(self.state_text)

        return
    
    def _get_rod_hinge_position(self, state: np.array) -> np.array:
        """Returns the position of the rod hinge in Cartesian coordinates."""
        # return (-np.sin(state[0])*self.r, np.cos(state[0])*self.r)
        return np.array([-np.sin(state[0]), np.cos(state[0])]) * self.r
    
    def update_animation(self, frame_data: tuple[float, np.array]) -> None:
        timestamp, state = frame_data

        # --- Rod ---
        # 1. Use angles to get hinge position
        hinge = self._get_rod_hinge_position(state) # Returns np.array([x, y]) coordinates
        # 2. C: Rotation matrix from rod to world frame
        C = np.array([[np.cos(state[0] + state[2]), -np.sin(state[0] + state[2])],
                      [np.sin(state[0] + state[2]), np.cos(state[0] + state[2])]])
        # 3. Anchor point of the rod in world coordinates
        rod_anchor = hinge + np.matmul(C, np.array([-self.rod_diameter/2, -self.hinge_position]))
        # print(f"Rod angle: {np.rad2deg(state[0] + state[2])} degrees")
        self.rod.set(xy=rod_anchor, angle=np.rad2deg(state[0] + state[2]))


        # --- Markers ---
        # Center marker
        self.disk.set(center=(0,0), angle=np.rad2deg(state[0]))  # Update disk position (= constant)
        # Hinge marker
        self.hinge.set(center=hinge)
        # End effector marker
        end_effector = hinge + np.matmul(C, np.array([0, self.L*(1- self.hinge_relative)-self.rod_diameter/2]))
        self.endeffector.set(center=end_effector)

        # --- State text ---
        state_text = f"Time: {timestamp:.2f}s\n"
        state_text += f"Alpha: {np.rad2deg(state[0]):.2f}°\n"
        state_text += f"Alpha Dot: {state[1]:.2f} rad/s\n"
        state_text += f"Beta: {np.rad2deg(state[2]):.2f}°\n"
        state_text += f"Beta Dot: {state[3]:.2f} rad/s"
        self.state_text.set_text(state_text)

