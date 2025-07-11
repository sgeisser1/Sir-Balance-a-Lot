import numpy as np
from .base_system import BaseSystem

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
        self.r = self.config['disk']['position_joint']
        self.I_d = self.config['disk']['inertia']

        self.m_r = self.config['rod']['mass']
        self.L = self.config['rod']['length']
        self.I_r = self.config['rod']['inertia']

    def _M(self, state: np.array) -> np.array:
        """Returns mass matrix M for a given state."""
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
        C2 = 1/2 * self.m_r * self.r * self.L * alpha_dot (- beta_dot * np.sin(beta) + (alpha_dot + beta_dot) * np.sin(beta))
        return np.array([C1, C2])
    
    def _G(self, state: np.array) -> np.array:
        """Returns gravitational forces vector G for a given state."""
        # Unpack the state vector
        alpha, alpha_dot, beta, beta_dot = state
        G1 = self.m_r * self.g * (-self.r * np.sin(alpha) - self.L/2 * np.sin(alpha + beta))
        G2 = -self.m_r * self.g * self.L/2 * np.sin(alpha + beta)
        return np.array([G1, G2])
    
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

        # Get matricies
        M = self._M(state)
        C = self._C(state)
        G = self._G(state)

        # Compute the accelerations
        try:
            alpha_ddot, beta_ddot = np.linalg.solve(M, action - C - G)
        except np.linalg.LinAlgError as e:
            print(f"Mass matrix is singular or not invertible. Check system parameters. {e}")
            alpha_ddot, beta_ddot = 0.0, 0.0  # Fallback in case of singularity
        
        return np.array([alpha_dot, alpha_ddot, beta_dot, beta_ddot])
