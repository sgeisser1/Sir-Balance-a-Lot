from abc import ABC, abstractmethod
import numpy as np

class BaseSystem(ABC):
    """
    Abstract base class for all systems.
    """

    @abstractmethod
    def compute_derivatives(self, state: np.array, action: np.array) -> np.array:
        """
        Computes the derivatives of the system state.

        Args:
            state (np.array): Current state of the system.
            action (np.array): External input to the system (e.g., torque).

        Returns:
            np.array: Derivatives of the state.
        """
        pass

    @abstractmethod
    def update_animation(self, frame_data):
        """
        Updates the animation for the system.

        Args:
            frame_data: Data for the current frame of the animation.
        """
        pass

    @abstractmethod
    def wrap_state(self, state: np.array) -> np.array:
        """
        Wraps the state if needed. Default implementation does nothing.
        Override in derived classes for systems with periodic states (e.g., angles).
        
        Args:
            state (np.array): Current state vector.
        
        Returns:
            np.array: Wrapped state vector.
        """
        return state  # Default: no wrapping