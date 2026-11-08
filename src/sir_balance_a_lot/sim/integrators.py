import numpy as np
from .systems.base_system import BaseSystem

def euler_step(system: BaseSystem, state: np.array, action: np.array, dt: float) -> np.array:
    """
    Performs a single step using the Forward Euler method.
    """
    # Get the derivatives at the current state
    derivatives = system.compute_derivatives(state, action)
    
    # Update the state
    new_state = state + derivatives * dt
    
    # For angular systems, we might want to wrap the angles
    new_state = system.wrap_state(new_state)

    return new_state

def rk4_step(system: BaseSystem, state: np.array, action: np.array, dt: float) -> np.array:
    """
    Performs a single step using the 4th-order Runge-Kutta method.
    """
    # k1 is the derivative at the beginning of the step
    k1 = system.compute_derivatives(state, action)
    
    # k2 is the derivative at the midpoint of the step, using k1
    k2 = system.compute_derivatives(state + 0.5 * dt * k1, action)
    
    # k3 is the derivative at the midpoint, using k2
    k3 = system.compute_derivatives(state + 0.5 * dt * k2, action)
    
    # k4 is the derivative at the end of the step, using k3
    k4 = system.compute_derivatives(state + dt * k3, action)
    
    # Combine them to get the new state
    new_state = state + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)

    # Wrap the state if necessary
    new_state = system.wrap_state(new_state)
    
    return new_state

# You could add more here in the future...
# def verlet_step(...)
# def adams_bashforth_step(...)