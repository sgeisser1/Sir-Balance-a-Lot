"""
PPO Trainer for a Custom Disk-Rod Physics System

This script implements the Proximal Policy Optimization (PPO) algorithm to train an agent
to balance a simulated Disk-Rod system. It is designed to interface with a custom
physics engine provided by the user.

The main components are:
- RLPipeline: An environment wrapper that handles the simulation, state-to-observation
  conversion, reward calculation, and episode termination.
- Actor: A neural network that defines the policy by outputting a distribution over actions.
- Critic: A neural network that estimates the value of a given state.
- PPOTrainer: The main class that orchestrates the PPO training loop, including
  experience collection, advantage calculation (GAE), and network updates.
"""

import numpy as np
import yaml
import os
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.distributions import Normal
from typing import List, Dict, Tuple, Any
from collections import deque
import time
from torch.utils.tensorboard import SummaryWriter
from tqdm import tqdm

# The user must ensure these modules are available in their environment.
from physics.physics_engine import PhysicsEngine
from systems.disk_rod import DiskRod
from utils.integrators import rk4_step

def _process_pi_placeholders(config: Any) -> Any:
    """
    Recursively traverses a dictionary or list and replaces string
    placeholders "pi", "-pi", and expressions like "0.5 * pi"
    with their corresponding numpy float values.

    Args:
        config (Any): The configuration object (dict, list, or primitive).

    Returns:
        Any: The configuration object with placeholders replaced.
    """
    if isinstance(config, dict):
        # If it's a dictionary, recurse on its values
        return {key: _process_pi_placeholders(value) for key, value in config.items()}
    
    elif isinstance(config, list):
        # If it's a list, recurse on its items
        return [_process_pi_placeholders(item) for item in config]
    
    elif isinstance(config, str):
        # If it's a string, check for our placeholders
        config_lower = config.lower().strip()
        
        # Simple case: "pi" or "-pi"
        if config_lower == "pi":
            return np.pi
        if config_lower == "-pi":
            return -np.pi
            
        # Advanced case: expressions like "0.5 * pi" or "pi / 2"
        # We replace "pi" with its numerical value and evaluate safely.
        if "pi" in config_lower:
            try:
                # Replace "pi" with its string representation for eval
                safe_expr = config_lower.replace("pi", str(np.pi))
                
                # Use eval in a restricted mode for safety.
                # __builtins__ is empty, so it can't call dangerous functions.
                # We only allow 'np' for math functions.
                return eval(safe_expr, {"__builtins__": {}}, {"np": np})
            except Exception as e:
                # If evaluation fails, return the original string and warn the user
                print(f"Warning: Could not evaluate expression '{config}'. Error: {e}")
                return config
        
        # If no "pi" found, return the original string
        return config
        
    # If not a dict, list, or string, return the item as is
    return config

def load_and_process_config(config_path: str) -> Dict[str, Any]:
    """
    Loads a YAML configuration file from the given path and processes it
    to replace any "pi" string placeholders with their precise numerical values.

    Args:
        config_path (str): The file path to the YAML configuration file.

    Returns:
        Dict[str, Any]: The loaded and processed configuration dictionary.
    
    Raises:
        FileNotFoundError: If the file at config_path does not exist.
    """
    print(f"Loading and processing configuration from: {config_path}")
    try:
        with open(config_path, 'r') as file:
            # Load the raw config from YAML safely
            raw_config = yaml.safe_load(file)
            
            # Process the raw config to handle 'pi' placeholders
            processed_config = _process_pi_placeholders(raw_config)
            
            print("Configuration processed successfully.")
            return processed_config
            
    except FileNotFoundError:
        print(f"ERROR: Configuration file not found at '{config_path}'")
        raise

class RLPipeline:
    """
    Manages the interaction between the RL agent and the physics simulation.

    This class acts as a standard RL environment interface (similar to OpenAI Gym),
    handling the simulation state, rewards, and episode lifecycle.

    Args:
        sim_config (Dict[str, Any]): Configuration for the simulation, including
                                     initial state limits and system parameters.
        rl_config (Dict[str, Any]): Configuration for the RL agent, including
                                    action and observation space limits.
    """

    def __init__(self, sim_config: Dict[str, Any], rl_config: Dict[str, Any]):
        self.sim_config = sim_config
        self.rl_config = rl_config
        self.system = DiskRod(sim_config)
        self.environment = PhysicsEngine(
            self.system, integrator=rk4_step, dt=self.sim_config['simulation']['dt']
        )
        self.steps_idx = 0
        self.reset_level = 1
        self.reset(0.0)

    def reset(self, progress_in_percentage: float = 0.0) -> np.ndarray:
        """
        Resets the environment to a random initial state and returns it.
        Args:
            progress_in_percentage (float): A value between 0 and 1 indicating
                                             how far along the current rollout is.
                                             Important for curriculum learning.

        Returns:
            np.ndarray: The initial state of the system [alpha, alpha_dot, beta, beta_dot].
        """

        # Ciriculum in three stages:
        # 1. Easy Stabilization: Randomly sample within a small range around the upright position.
        if progress_in_percentage < 0.33:
            if self.reset_level == 1:
                print("\n")
                print(20* "-")
                print("Resetting to Easy Stabilization Learning Level")
                print(20* "-")
                self.reset_level = 2
            initial_state = [
                np.random.uniform(-np.pi/4, np.pi/4),   # alpha in [-pi/4, pi/4]
                0.0,                                    # alpha_dot in [0, 0]
                np.random.uniform(-np.pi/4, np.pi/4),   # beta in [-pi/4, pi/4]
                0.0                                     # beta_dot in [0, 0]
            ]

        # 2. Swing-up: Positions where the rod is more pointing downwards,
        if 0.33 <= progress_in_percentage < 0.66:
            if self.reset_level == 2:
                print("\n")
                print(20* "-")
                print("Resetting to Swing-up Learning Level")
                print(20* "-")
                self.reset_level = 3
            initial_state = [
                np.pi,  # alpha in [pi, pi] (downwards)
                0.0,    # alpha_dot in [0, 0]
                0.0,    # beta in [0, 0] (beta is the relative angle to alpha -> downwards)
                0.0     # beta_dot in [0, 0]
            ]

        # 3. Full Swing-up and Stabilization: Randomly sample within the full range of motion.
        else:
            if self.reset_level == 3:
                print("\n")
                print(20* "-")
                print("Resetting to Full Swing-up and Stabilization Learning Level")
                print(20* "-")
                self.reset_level = 1
            initial_state = [
                np.random.uniform(-np.pi, np.pi),  # alpha in [-pi, pi]
                np.random.uniform(self.rl_config['reset_environment_limits']['alpha_dot_min'],
                                  self.rl_config['reset_environment_limits']['alpha_dot_max']),
                np.random.uniform(-np.pi, np.pi),  # beta in [-pi, pi]
                np.random.uniform(self.rl_config['reset_environment_limits']['beta_dot_min'],
                                  self.rl_config['reset_environment_limits']['beta_dot_max'])
            ]

        self.environment.set_initial_state(initial_state)
        self.steps_idx = 0
        return self.environment.state

    def step(self, action: float) -> Tuple[np.ndarray, float, bool, Dict]:
        """
        Applies an action and advances the simulation by one timestep.

        Args:
            action (float): The torque to apply to the alpha degree of freedom.

        Returns:
            Tuple[np.ndarray, float, bool, Dict]: A tuple containing:
                - new_state (np.ndarray): The state of the system after the step.
                - reward (float): The reward for the new state.
                - done (bool): True if the episode has terminated.
                - info (Dict): An empty dictionary for auxiliary information.
        """
        # The custom physics engine expects a list of torques.
        action_array = np.zeros(2, dtype=np.float32) # Two degrees of freedom: alpha and beta
        action_array[0] = action  # Apply the action to the alpha degree of freedom
        new_state = self.environment.step(action_array)
        reward = self._compute_reward(new_state, action)
        done, reward_penalty = self._check_done(new_state)
        reward += reward_penalty  # Add any additional penalties to the reward
        self.steps_idx += 1
        return new_state, reward, done, {}

    def state_to_observation(self, state: np.ndarray) -> List[float]:
        """
        Converts a system state into an observation for the agent.

        This transformation is useful for normalizing angles using sine and cosine
        to handle periodicity, which helps neural network learning.

        Args:
            state (np.ndarray): The system state [alpha, alpha_dot, beta, beta_dot].

        Returns:
            List[float]: The observation vector [sin(alpha), cos(alpha), alpha_dot,
                         sin(beta), cos(beta), beta_dot].
        """
        return [np.sin(state[0]), np.cos(state[0]), state[1],
                np.sin(state[2]), np.cos(state[2]), state[3]]

    @property
    def observation_dim(self) -> int:
        """Returns the dimension of the observation space."""
        return 6

    @property
    def action_space(self) -> Tuple[float, float]:
        """
        Returns the valid range for the continuous action (torque).

        Returns:
            Tuple[float, float]: A tuple of (min_torque, max_torque).
        """
        return (self.rl_config['motor_saturation_limits']['torque_alpha_min'],
                self.rl_config['motor_saturation_limits']['torque_alpha_max'])

    def _compute_reward(self, state: np.ndarray, action: float) -> float:
        """
        Calculates the reward for a given state and action.

        This function is shaped to encourage both swing-up and stabilization.
        """
        alpha, alpha_dot, beta, beta_dot = state
        total_angle = alpha + beta

        # --- 1. Stabilization Reward ---
        # This is the primary goal: be upright and still.
        # cos(total_angle) is 1 when upright, -1 when down.
        # We use (cos(total_angle) + 1) / 2 to scale it from 0 to 1.
        upright_reward = 5.0 * ((np.cos(total_angle) + 1.0) / 2.0)

        # Penalize velocity to encourage stability once upright.
        velocity_penalty = 0.1 * alpha_dot**2 + 0.1 * beta_dot**2

        # Penalize control effort.
        action_penalty = 0.01 * (action**2)
        
        stabilization_reward = upright_reward - velocity_penalty - action_penalty
        
        # --- 2. Swing-up Reward ---
        # This reward encourages gaining energy to swing the pendulum up.
        # We only give this reward when the pendulum is NOT near the top.
        # This term is proportional to the rotational kinetic energy.
        swing_up_bonus = 0.0
        # Check if the rod is mostly pointing downwards
        if np.cos(total_angle) < 0.1: # i.e., angle is further than ~78 degrees from vertical
            # Reward it for building angular velocity to swing up.
            # This rewards the agent for "kicking" and building momentum.
            swing_up_bonus = 0.05 * (max(5, abs(alpha_dot)) + max(5, abs(beta_dot)))

        # The final reward is a combination of both goals.
        reward = stabilization_reward + swing_up_bonus
        return float(reward)

    def _check_done(self, state: np.ndarray) -> bool:
        """
        Checks if the episode has terminated.

        Termination occurs if the system has fallen over or if the maximum
        number of steps per episode has been reached.
        """
        alpha, alpha_dot, beta, _ = state
        # is_fallen = abs(alpha) > np.pi / 2 or abs(beta) > np.pi / 2
        is_fast_rotating = alpha_dot > 20
        max_steps_reached = self.steps_idx >= self.rl_config['done_conditions']['max_steps']
        if is_fast_rotating:
            reward_penalty = -1000.0  # Penalty for fast rotation
            print(f"Episode terminated: Fast rotation={is_fast_rotating}")
        else:
            reward_penalty = 0.0

        return is_fast_rotating or max_steps_reached, reward_penalty


class Actor(nn.Module):
    """
    The policy network (Actor) for the PPO agent.

    Takes an observation and outputs a probability distribution over the action space.

    Args:
        obs_dim (int): The dimension of the observation space.
        action_dim (int): The dimension of the action space.
        action_low_bound (float): The lower bound of the action space.
        action_high_bound (float): The upper bound of the action space.
    """
    def __init__(self, obs_dim: int, action_dim: int, action_low_bound: float, action_high_bound: float):
        super().__init__()
        # Pre-calculate scaling and bias for action output
        self.action_low = action_low_bound
        self.action_high = action_high_bound
        self.action_scale = (action_high_bound - action_low_bound) / 2.0
        self.action_bias = (action_high_bound + action_low_bound) / 2.0

        # Network architecture
        self.fc1 = nn.Linear(obs_dim, 64)
        self.fc2 = nn.Linear(64, 64)
        self.mu_head = nn.Linear(64, action_dim)

        # A learnable parameter for the log standard deviation of the action distribution.
        # Initialized to a small value (e.g., 0) for stable starting exploration.
        self.log_std_head = nn.Parameter(torch.zeros(action_dim))

    def forward(self, obs: torch.Tensor) -> Normal:
        """
        Performs the forward pass to get the action distribution.

        Args:
            obs (torch.Tensor): The input observation tensor.

        Returns:
            Normal: A Torch Normal distribution representing the policy.
        """
        x = F.relu(self.fc1(obs))
        x = F.relu(self.fc2(x))

        # Get mean of the action, scaled to the correct action range.
        mu = self.mu_head(x)
        mu = torch.clamp(mu, self.action_low * 1.2, self.action_high * 1.2)

        # Get standard deviation, ensuring it's positive.
        log_std = self.log_std_head.clamp(-20, 2)  # Clamp for numerical stability
        std = torch.exp(log_std)

        # Create the action distribution
        return Normal(mu, std)


class Critic(nn.Module):
    """
    The value network (Critic) for the PPO agent.

    Takes an observation and outputs a scalar value estimating the expected return.

    Args:
        obs_dim (int): The dimension of the observation space.
    """
    def __init__(self, obs_dim: int):
        super().__init__()
        # Network architecture
        self.fc1 = nn.Linear(obs_dim, 64)
        self.fc2 = nn.Linear(64, 64)
        self.value_head = nn.Linear(64, 1)

    def forward(self, obs: torch.Tensor) -> torch.Tensor:
        """
        Performs the forward pass to get the state-value estimate.

        Args:
            obs (torch.Tensor): The input observation tensor.

        Returns:
            torch.Tensor: The estimated value of the state.
        """
        x = F.relu(self.fc1(obs))
        x = F.relu(self.fc2(x))
        return self.value_head(x)


class PPOTrainer:
    """
    Orchestrates the PPO training process.

    This class handles the entire training loop, including:
    1. Collecting experience from the environment (rollouts).
    2. Calculating advantages using Generalized Advantage Estimation (GAE).
    3. Updating the Actor and Critic networks based on the PPO objective.

    Args:
        pipeline (RLPipeline): The environment pipeline instance.
        rl_config (Dict[str, Any]): Dictionary of RL and PPO hyperparameters.
    """
    def __init__(self, pipeline: RLPipeline, rl_config: Dict[str, Any], device: torch.device, writer: SummaryWriter):
        self.pipeline = pipeline
        self.rl_config = rl_config
        self.device = device
        self.writer = writer

        obs_dim = self.pipeline.observation_dim
        action_low, action_high = self.pipeline.action_space

        # Initialize Actor and Critic networks
        self.actor = Actor(obs_dim, action_dim=1, action_low_bound=action_low, action_high_bound=action_high).to(self.device)
        self.critic = Critic(obs_dim).to(self.device)

        # Initialize optimizers
        self.actor_optimizer = torch.optim.Adam(self.actor.parameters(), lr=self.rl_config['rl_config']['actor_lr'])
        self.critic_optimizer = torch.optim.Adam(self.critic.parameters(), lr=self.rl_config['rl_config']['critic_lr'])

        # PPO hyperparameters
        self.gamma = self.rl_config['rl_config']['gamma']
        self.lambda_gae = self.rl_config['rl_config']['lambda_gae']
        self.clip_epsilon = self.rl_config['rl_config']['clip_epsilon']
        self.n_epochs = self.rl_config['rl_config']['n_epochs']
        self.minibatch_size = self.rl_config['rl_config']['minibatch_size']
        self.entropy_coef = self.rl_config['rl_config']['entropy_coef']

    def train(self, total_timesteps: int, rollout_steps: int, save_path: str = "models/ppo"):
        """
        The main training loop.

        Args:
            total_timesteps (int): The total number of environment steps to train for.
            rollout_steps (int): The number of steps to collect in each rollout before updating.
        """
        num_updates = total_timesteps // rollout_steps
        self.total_steps = num_updates * rollout_steps
        global_step = 0

        for update_idx in tqdm(range(num_updates), desc="PPO Updates"):
            # Collect a batch of experience
            rollout_data, rollout_infos = self._collect_rollouts(rollout_steps, global_step)

            # Log episodic information from the rollout
            if rollout_infos["ep_rewards"]:
                avg_reward = np.mean(rollout_infos["ep_rewards"])
                avg_length = np.mean(rollout_infos["ep_lengths"])
                self.writer.add_scalar("charts/avg_episodic_reward", avg_reward, global_step)
                self.writer.add_scalar("charts/avg_episodic_length", avg_length, global_step)
                tqdm.write(f"Update {update_idx + 1}: Timesteps={global_step}, Avg Reward={avg_reward:.2f}")

            # Calculate advantages and value targets
            advantages, returns = self._calculate_gae_and_returns(rollout_data)

            # Update networks and get loss info
            update_infos = self._update_networks(rollout_data, advantages, returns)

            # Log losses and other update-specific metrics
            self.writer.add_scalar("losses/policy_loss", np.mean(update_infos["policy_loss"]), global_step)
            self.writer.add_scalar("losses/value_loss", np.mean(update_infos["value_loss"]), global_step)
            self.writer.add_scalar("losses/entropy", np.mean(update_infos["entropy"]), global_step)
            self.writer.add_scalar("charts/explained_variance", np.mean(update_infos["explained_variance"]), global_step)

            global_step += rollout_steps

        self.save_models(save_path)
        self.writer.close() ## ADDED: Close the writer at the end
        print(f"\nTraining finished! Models saved to {save_path}")

    def _collect_rollouts(self, num_rollout_steps: int, current_global_step: int) -> Tuple[Dict, Dict]:
        """
        Collects a batch of experience by interacting with the environment.
        """
        # Data storage for the rollout
        observations, actions, log_probs, rewards, dones, values = [], [], [], [], [], []

        # Logging specific info
        completed_ep_rewards = []
        completed_ep_lengths = []
        current_ep_reward = 0.0
        current_ep_length = 0

        state = self.pipeline.reset()
        obs = self.pipeline.state_to_observation(state)

        for _ in range(num_rollout_steps):
            observations.append(obs)
            current_ep_length += 1

            obs_tensor = torch.tensor(obs, dtype=torch.float32).unsqueeze(0).to(self.device)

            with torch.no_grad():
                dist = self.actor(obs_tensor)
                action = dist.sample()
                log_prob = dist.log_prob(action)
                value = self.critic(obs_tensor)

            action_item = action.cpu().squeeze().item()
            actions.append(action_item)
            log_probs.append(log_prob.cpu().squeeze().item())
            values.append(value.cpu().squeeze().item())

            state, reward, done, _ = self.pipeline.step(action_item)
            obs = self.pipeline.state_to_observation(state)

            rewards.append(reward)
            dones.append(done)
            current_ep_reward += reward

            if done:
                completed_ep_rewards.append(current_ep_reward)
                completed_ep_lengths.append(current_ep_length)
                current_ep_reward = 0.0
                current_ep_length = 0
                state = self.pipeline.reset(current_global_step/self.total_steps)
                obs = self.pipeline.state_to_observation(state)

        rollout_data = {
            'observations': torch.tensor(observations, dtype=torch.float32),
            'actions': torch.tensor(actions, dtype=torch.float32),
            'log_probs': torch.tensor(log_probs, dtype=torch.float32),
            'rewards': torch.tensor(rewards, dtype=torch.float32),
            'dones': torch.tensor(dones, dtype=torch.float32),
            'values': torch.tensor(values, dtype=torch.float32)
        }

        info = {"ep_rewards": completed_ep_rewards, "ep_lengths": completed_ep_lengths}
        return rollout_data, info

    def _calculate_gae_and_returns(self, rollout_data: Dict) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Calculates advantages and value targets using Generalized Advantage Estimation (GAE).
        """
        rewards, values, dones = rollout_data['rewards'], rollout_data['values'], rollout_data['dones']
        num_rollout_steps = len(rewards)
        advantages = torch.zeros(num_rollout_steps)
        last_advantage = 0.0

        with torch.no_grad():
            last_state = self.pipeline.environment.state
            last_obs = self.pipeline.state_to_observation(last_state)
            last_obs_tensor = torch.tensor(last_obs, dtype=torch.float32).unsqueeze(0).to(self.device)
            last_value = self.critic(last_obs_tensor).cpu().squeeze().item()

        for t in reversed(range(num_rollout_steps)):
            is_terminal = dones[t]
            next_value = values[t + 1] if t < num_rollout_steps - 1 else last_value
            delta = rewards[t] + self.gamma * next_value * (1.0 - is_terminal) - values[t]
            last_advantage = delta + self.gamma * self.lambda_gae * (1.0 - is_terminal) * last_advantage
            advantages[t] = last_advantage

        returns = advantages + values
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

        return advantages, returns

    def _update_networks(self, rollout_data: Dict, advantages: torch.Tensor, returns: torch.Tensor) -> Dict:
        """
        Updates the Actor and Critic networks using the PPO loss functions.
        """
        obs, actions, old_log_probs = (rollout_data['observations'],
                                       rollout_data['actions'].unsqueeze(1),
                                       rollout_data['log_probs'])

        # To store losses from each epoch
        policy_losses, value_losses, entropies = [], [], []

        for _ in range(self.n_epochs):
            indices = torch.randperm(len(obs))
            for start in range(0, len(obs), self.minibatch_size):
                end = start + self.minibatch_size
                batch_indices = indices[start:end]
                batch_obs, batch_actions, batch_old_log_probs, batch_advantages, batch_returns = (
                    obs[batch_indices].to(self.device), actions[batch_indices].to(self.device),
                    old_log_probs[batch_indices].to(self.device), advantages[batch_indices].to(self.device),
                    returns[batch_indices].to(self.device)
                )

                dist = self.actor(batch_obs)
                entropy = dist.entropy().mean()
                new_log_probs = dist.log_prob(batch_actions).squeeze()
                ratio = torch.exp(new_log_probs - batch_old_log_probs)

                surr1 = ratio * batch_advantages
                surr2 = torch.clamp(ratio, 1 - self.clip_epsilon, 1 + self.clip_epsilon) * batch_advantages
                policy_loss = -torch.min(surr1, surr2).mean()

                actor_loss = policy_loss - self.entropy_coef * entropy
                self.actor_optimizer.zero_grad()
                actor_loss.backward()
                self.actor_optimizer.step()

                new_values = self.critic(batch_obs).squeeze()
                value_loss = F.mse_loss(new_values, batch_returns)
                self.critic_optimizer.zero_grad()
                value_loss.backward()
                self.critic_optimizer.step()

                policy_losses.append(policy_loss.item())
                value_losses.append(value_loss.item())
                entropies.append(entropy.item())

        # Calculate explained variance
        y_pred, y_true = rollout_data['values'].numpy(), returns.numpy()
        var_y = np.var(y_true)
        explained_var = np.nan if var_y == 0 else 1 - np.var(y_true - y_pred) / var_y

        return {
            "policy_loss": policy_losses,
            "value_loss": value_losses,
            "entropy": entropies,
            "explained_variance": explained_var
        }

    def save_models(self, path: str):
        """Saves the state dictionaries of the actor and critic networks."""
        # Create directory if it doesn't exist
        os.makedirs(path, exist_ok=True)
        torch.save(self.actor.state_dict(), os.path.join(path, "actor.pth"))
        torch.save(self.critic.state_dict(), os.path.join(path, "critic.pth"))
        print(f"Models saved successfully to {path}")

    def load_models(self, path: str):
        """Loads the state dictionaries for the actor and critic networks."""
        try:
            self.actor.load_state_dict(torch.load(os.path.join(path, "actor.pth"), map_location=self.device))
            self.critic.load_state_dict(torch.load(os.path.join(path, "critic.pth"), map_location=self.device))
            print(f"Models loaded successfully from {path}")
        except FileNotFoundError:
            print(f"Error: No models found at {path}. Starting from scratch.")

# ==============================================================================
#  Main Execution Block
# ==============================================================================
if __name__ == '__main__':
    # --- Configuration ---
    # Simulation parameters for the physics engine and environment
    with open('max/configs/disk_rod_default.yml', 'r') as file:
        sim_config = yaml.safe_load(file)

    # Reinforcement learning and PPO-specific hyperparameters
    with open('max/configs/rl.yml', 'r') as file:
        rl_config = yaml.safe_load(file)

    # --- Training Parameters ---
    TOTAL_TIMESTEPS = 100000
    ROLLOUT_STEPS = 2048
    RUN_NAME = f"PPO_{int(time.time())}"
    LOG_PATH = f"runs/{RUN_NAME}"
    SAVE_PATH = f"trained_models/{RUN_NAME}"

    # --- Setup and Run Training ---
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {DEVICE}")
    print(f"TensorBoard log directory: {LOG_PATH}")
    print(f"Models will be saved to: {SAVE_PATH}")

    ## ADDED: Initialize the SummaryWriter
    writer = SummaryWriter(LOG_PATH)
    # You can add hyperparameters to the TensorBoard UI
    writer.add_text(
        "hyperparameters",
        "|param|value|\n|-|-|\n%s" % ("\n".join([f"|{key}|{value}|" for key, value in rl_config['rl_config'].items()])),
    )


    print("Initializing RL Pipeline and PPO Trainer...")
    pipeline = RLPipeline(sim_config=sim_config, rl_config=rl_config)
    trainer = PPOTrainer(pipeline=pipeline, rl_config=rl_config, device=DEVICE, writer=writer)

    print("Starting training...")
    trainer.train(total_timesteps=TOTAL_TIMESTEPS, rollout_steps=ROLLOUT_STEPS, save_path=SAVE_PATH)