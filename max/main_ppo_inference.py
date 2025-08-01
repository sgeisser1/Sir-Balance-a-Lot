import torch
import yaml
import os
import numpy as np
import matplotlib.pyplot as plt
from typing import Callable

from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from visualization.visualizer import Visualizer
from rl.rl_pipeline import Actor, RLPipeline, load_and_process_config

def create_actor_policy(
    actor_model: Actor,
    pipeline: RLPipeline,
    device: torch.device
) -> Callable[[float], list]:
    """
    Creates a policy function compatible with the PhysicsEngine's run_simulation method.

    This function is a factory: it captures the necessary components (actor model,
    pipeline for state conversion) and returns a new function that adheres to the
    `action_policy(t)` signature.

    Args:
        actor_model (Actor): The trained actor network.
        pipeline (RLPipeline): The RL pipeline instance, used for its
                               state_to_observation method.
        device (torch.device): The device ('cpu' or 'cuda') the model runs on.

    Returns:
        A policy function that can be passed to `run_simulation`.
    """
    # Set the model to evaluation mode. This is crucial for deterministic inference.
    actor_model.eval()

    def policy_function(t: float) -> list:
        """
        This is the actual policy function called by the simulation at each step.
        It uses the engine's current state to decide on an action.
        """
        # Get the current state directly from the physics engine within the pipeline
        current_state = pipeline.environment.state
        
        # 1. Convert state to the observation format the actor expects
        observation = pipeline.state_to_observation(current_state)
        
        # 2. Convert observation to a tensor on the correct device
        obs_tensor = torch.tensor(observation, dtype=torch.float32).unsqueeze(0).to(device)
        
        # 3. Get the action from the actor network
        with torch.no_grad():  # Disable gradient calculation for efficiency
            # For deterministic inference, we use the mean of the action distribution
            action_distribution = actor_model(obs_tensor)
            action = action_distribution.mean
            
        # 4. Return the action as a array, as expected by the engine's step function
        action_array = np.zeros(2, dtype=np.float32) # Two degrees of freedom: alpha and beta
        action_array[0] = action.cpu().squeeze().item()  # Apply the action to the alpha degree of freedom

        # print(f"Time: {t:.2f}s, Action: {action_array[0]:.4f}, State: {current_state}")  # Debug output
        return action_array

    return policy_function

def plot_history(history: dict, title: str):
    """Utility function to plot the simulation results."""
    states = np.array(history['states'])
    time = history['time']
    
    alpha = states[:, 0]
    beta = states[:, 2]
    
    plt.figure(figsize=(12, 6))
    plt.plot(time, alpha, label=r'Alpha Angle ($\alpha$)')
    plt.plot(time, beta, label=r'Beta Angle ($\beta$)')
    plt.title(title)
    plt.xlabel("Time (s)")
    plt.ylabel("Angle (radians)")
    plt.grid(True)
    plt.legend()
    plt.show()


if __name__ == '__main__':
    # --- Configuration ---
    MODEL_PATH = "trained_models/PPO_1753854376"
    SIM_DURATION = 60.0  # seconds
    
    # Start the system with a noticeable but recoverable imbalance
    INITIAL_STATE = [-1.0, 12.0, 0.0, -15.0] # CrazyStart # [np.pi, 0.0, 0.0, 0.0] # SwingUp # [-1.5, 1.1, -0.1, -2.0] # [0.3, 0.0, 0.1, 0.0] 

    # Use CPU for inference. It's generally sufficient and more portable.
    DEVICE = torch.device("cpu")

    # --- Step 2: Load configs to properly initialize everything ---
    # with open('max/configs/disk_rod_default.yml', 'r') as file:
    #     sim_config = yaml.safe_load(file)
    # with open('max/configs/rl.yml', 'r') as file:
    #     rl_config = yaml.safe_load(file)
    sim_config = load_and_process_config('max/configs/disk_rod_default.yml')
    rl_config = load_and_process_config('max/configs/rl.yml')  # Handles expressions like: alpha_min: "-pi / 2" # Will be converted to -1.57079...

    # --- Step 3: Initialize and load the trained Actor model ---
    print(f"Loading actor model from: {MODEL_PATH}")
    obs_dim = 6  # The observation dimension is fixed
    action_low, action_high = (
        rl_config['motor_saturation_limits']['torque_alpha_min'],
        rl_config['motor_saturation_limits']['torque_alpha_max']
    )
    actor = Actor(obs_dim, 1, action_low, action_high).to(DEVICE)
    
    try:
        actor_state_dict_path = os.path.join(MODEL_PATH, "actor.pth")
        actor.load_state_dict(torch.load(actor_state_dict_path, map_location=DEVICE))
        print("Actor model loaded successfully.")
    except FileNotFoundError:
        print(f"ERROR: Model file not found at {actor_state_dict_path}. Cannot run inference.")
        exit()

    # --- Step 4: Set up the simulation environment and policy ---
    # We instantiate RLPipeline because it conveniently holds both the
    # physics engine and the state_to_observation logic.
    pipeline = RLPipeline(sim_config=sim_config, rl_config=rl_config)
    
    # Create the policy function using our trained actor
    actor_policy = create_actor_policy(
        actor_model=actor,
        pipeline=pipeline,
        device=DEVICE
    )

    # --- Step 5: Run the simulation using the trained policy ---
    print(f"Running simulation with trained agent for {SIM_DURATION} seconds...")
    # We directly call the run_simulation method from the physics engine instance
    history_agent = pipeline.environment.run_simulation(
        duration=SIM_DURATION,
        initial_state=INITIAL_STATE,
        action_policy=actor_policy  # Pass our trained policy here
    )
    print("Agent simulation complete.")

    # # --- For comparison, run a simulation with no control ---
    # print(f"Running passive simulation for {SIM_DURATION} seconds...")
    # history_passive = pipeline.environment.run_simulation(
    #     duration=SIM_DURATION,
    #     initial_state=INITIAL_STATE,
    #     action_policy=lambda t: [0.0] # Default passive policy
    # )
    # print("Passive simulation complete.")

    # --- Step 6: Visualize the results ---
    # plot_history(history_agent, "Performance with Trained PPO Agent")
    # plot_history(history_passive, "Performance with No Control (Passive)")

    
    fps = 30
    filename = f"{MODEL_PATH.split('/')[-1]}_simulation_{fps}fps"
    system = DiskRod(sim_config)
    visualizer = Visualizer(history_agent, sim_config, system)
    visualizer.create_animation(history_agent, fps=30, filename=filename)
    print(f"Animation created and saved as '{filename}.mp4'.")

    # visualizer = Visualizer(history_passive, sim_config, system)
    # visualizer.create_animation(history_passive, fps=100, filename="Test_woPPO_v2")
    # print("Animation for passive simulation created and saved as 'Test_woPPO_v2.mp4'.")



