import torch
import yaml
import os
import numpy as np
import matplotlib.pyplot as plt
from typing import Callable, List, Dict

# Make sure these imports match your project structure
from rl.rl_pipeline import Actor, RLPipeline
from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from visualization.visualizer import Visualizer

# --- Data Storage for Analysis ---
# We use a dictionary to hold lists of data we want to plot
analysis_data = {
    "time": [],
    "states": [],
    "actions": [],
    "action_means": [],
    "action_stds": []
}

def analyze_and_create_policy(
    actor_model: Actor,
    pipeline: RLPipeline,
    device: torch.device
) -> Callable[[float], list]:
    """
    Creates a policy function that also logs data for later analysis.
    """
    actor_model.eval()

    def policy_function(t: float) -> list:
        """
        The policy function called by the simulation at each step.
        It gets an action and logs diagnostic data.
        """
        current_state = pipeline.environment.state
        observation = pipeline.state_to_observation(current_state)
        obs_tensor = torch.tensor(observation, dtype=torch.float32).unsqueeze(0).to(device)
        
        with torch.no_grad():
            action_distribution = actor_model(obs_tensor)
            # For evaluation, we deterministically take the mean of the distribution
            action_mean = action_distribution.mean
            action_std = action_distribution.stddev

        action_item = action_mean.cpu().squeeze().item()
        
        # Log all the data
        analysis_data["time"].append(t)
        analysis_data["states"].append(current_state)
        analysis_data["actions"].append(action_item)
        analysis_data["action_means"].append(action_mean.cpu().squeeze().item())
        analysis_data["action_stds"].append(action_std.cpu().squeeze().item())
        
        # Format action for the physics engine
        action_array = np.zeros(2, dtype=np.float32)
        action_array[0] = action_item
        return action_array

    return policy_function

def plot_diagnostics(data: Dict, model_path: str):
    """Generates a comprehensive plot of the agent's performance and decisions."""
    fig, axs = plt.subplots(3, 1, figsize=(15, 12), sharex=True)
    fig.suptitle(f"Agent Performance and Diagnostics\nModel: {model_path}", fontsize=16)

    time = data['time']
    states = np.array(data['states'])
    actions = data['actions']
    action_means = data['action_means']
    action_stds = np.array(data['action_stds'])

    # --- Plot 1: System State (Angles) ---
    axs[0].plot(time, states[:, 0], label=r'Alpha Angle ($\alpha$)')
    axs[0].plot(time, states[:, 2], label=r'Beta Angle ($\beta$)')
    axs[0].plot(time, (states[:, 0]+states[:, 2]) % (2 * np.pi), label='Combined Angle', linestyle='--', color='gray')
    axs[0].set_ylabel("Angle (rad)")
    axs[0].legend()
    axs[0].grid(True)
    axs[0].set_title("System State")

    # --- Plot 2: Agent Action ---
    axs[1].plot(time, actions, label='Applied Torque', color='r')
    axs[1].set_ylabel("Action (Torque)")
    axs[1].legend()
    axs[1].grid(True)
    axs[1].set_title("Agent Action")

    # --- Plot 3: Policy Distribution ---
    action_means = np.array(action_means)
    axs[2].plot(time, action_means, label='Action Mean ($\mu$)', color='purple')
    # Plot the confidence interval (1 standard deviation)
    axs[2].fill_between(time, action_means - action_stds, action_means + action_stds,
                        color='purple', alpha=0.2, label='Std Dev ($\sigma$)')
    axs[2].set_xlabel("Time (s)")
    axs[2].set_ylabel("Policy Output")
    axs[2].legend()
    axs[2].grid(True)
    axs[2].set_title("Policy Distribution Output")

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(f"{model_path.replace('/', '_')}_diagnostics.png")
    print(f"Diagnostic plot saved to {model_path.replace('/', '_')}_diagnostics.png")
    plt.show()


if __name__ == '__main__':
    # --- Configuration ---
    # !!! IMPORTANT: UPDATE THIS PATH TO YOUR MODEL !!!
    MODEL_PATH = "trained_models/PPO_1753733289" 
    SIM_DURATION = 20.0  # seconds
    INITIAL_STATE = [0.3, 0.0, 0.1, 0.0] 

    DEVICE = torch.device("cpu")

    # --- Load configs ---
    # Update paths if necessary
    with open('max/configs/disk_rod_default.yml', 'r') as file:
        sim_config = yaml.safe_load(file)
    with open('max/configs/rl.yml', 'r') as file:
        rl_config = yaml.safe_load(file)

    # --- Initialize and load Actor ---
    print(f"Loading actor model from: {MODEL_PATH}")
    obs_dim = 6
    action_low, action_high = (
        rl_config['motor_saturation_limits']['torque_alpha_min'],
        rl_config['motor_saturation_limits']['torque_alpha_max']
    )
    actor = Actor(obs_dim, 1, action_low, action_high).to(DEVICE)
    
    try:
        actor_path = os.path.join(MODEL_PATH, "actor.pth")
        actor.load_state_dict(torch.load(actor_path, map_location=DEVICE))
        print("Actor model loaded successfully.")
    except FileNotFoundError:
        print(f"ERROR: Model file not found at {actor_path}. Cannot run.")
        exit()

    # --- Set up simulation and policy ---
    pipeline = RLPipeline(sim_config=sim_config, rl_config=rl_config)
    actor_policy = analyze_and_create_policy(actor, pipeline, DEVICE)

    # --- Run simulation ---
    print(f"Running simulation with trained agent for {SIM_DURATION} seconds...")
    history = pipeline.environment.run_simulation(
        duration=SIM_DURATION,
        initial_state=INITIAL_STATE,
        action_policy=actor_policy
    )
    print("Simulation complete.")

    # --- Plot the results ---
    plot_diagnostics(analysis_data, MODEL_PATH)