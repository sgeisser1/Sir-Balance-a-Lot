from .systems import BaseSystem

class PhysicsEngine:
    def __init__(self, system: BaseSystem, integrator, dt=0.01):
        """
        Initializes the physics engine.

        Args:
            system: An object that defines the system's physics
                              (e.g., calculates accelerations).
            integrator: A function that updates the state (e.g., RK4).
            dt (float): The simulation time step.
        """
        self.system = system
        self.integrator = integrator
        self.dt = dt
        self.state = None
        self.time_elapsed = 0.0

    def set_initial_state(self, initial_state):
        """
        Sets the initial conditions of the system.
        Example: initial_state = [alpha, alpha_dot, beta, beta_dot]
        """
        self.state = initial_state
        self.time_elapsed = 0.0

    def step(self, action):
        """
        Advances the simulation by one time step (dt).

        Args:
            action: An external input, like the torque from an actuator.
                    For a passive system, this could be 0.
        """
        if self.state is None:
            raise ValueError("Initial state not set. Call set_initial_state() first.")

        # The core logic: update state using the provided integrator
        self.state = self.integrator(self.system, self.state, action, self.dt)
        self.time_elapsed += self.dt
        return self.state

    def run_simulation(self, duration, initial_state, action_policy=lambda t: 0) -> dict:
        """
        Runs a full simulation for a given duration.

        Args:
            duration (float): Total time to simulate.
            initial_state: The starting state vector.
            action_policy (function): A function that takes time `t` and
                                      returns an action (e.g., torque).
                                      Defaults to a passive system.

        Returns:
            A history of states and times.
        """
        self.set_initial_state(initial_state)
        history = {'time': [self.time_elapsed], 'states': [self.state]}
        
        num_steps = int(duration / self.dt)
        for i in range(num_steps):
            current_action = action_policy(self.time_elapsed)
            self.step(current_action)
            history['time'].append(self.time_elapsed)
            history['states'].append(self.state)
            
        return history