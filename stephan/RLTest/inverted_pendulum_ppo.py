import numpy as np
import pygame
import gymnasium as gym
from gymnasium import spaces
import matplotlib.pyplot as plt
from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.callbacks import BaseCallback
import torch
import time
import math

class InvertedPendulumEnv(gym.Env):
    """
    Custom Environment for Inverted Pendulum on Rotating Disk
    
    The environment simulates:
    - A motor-driven rotating disk
    - A pendulum rod attached off-center to the disk
    - The pendulum is freely rotatable at the connection point
    - Goal: Balance pendulum upright using motor torque
    """
    
    def __init__(self, render_mode=None):
        super().__init__()
        
        # Physical parameters
        self.dt = 0.02  # Time step (50 FPS)
        self.g = 9.81   # Gravity
        
        # Disk parameters
        self.disk_radius = 0.2  # Disk radius (m)
        self.disk_mass = 1.0    # Disk mass (kg)
        self.disk_inertia = 0.5 * self.disk_mass * self.disk_radius**2
        
        # Pendulum parameters
        self.pendulum_length = 0.5  # Pendulum length (m)
        self.pendulum_mass = 0.1    # Pendulum mass (kg)
        self.connection_distance = 0.1  # Distance from disk center to pendulum attachment (m)
        
        # Motor parameters
        self.max_torque = 10.0  # Maximum motor torque (N⋅m)
        
        # Friction coefficients
        self.disk_friction = 0.1
        self.pendulum_friction = 0.05
        
        # State variables: [disk_angle, disk_velocity, pendulum_angle, pendulum_velocity]
        self.state = np.zeros(4)
        
        # Action space: motor torque [-max_torque, max_torque]
        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(1,), dtype=np.float32)
        
        # Observation space: [disk_angle, disk_velocity, pendulum_angle, pendulum_velocity]
        self.observation_space = spaces.Box(
            low=np.array([-np.pi, -20, -np.pi, -20]),
            high=np.array([np.pi, 20, np.pi, 20]),
            dtype=np.float32
        )
        
        # Rendering
        self.render_mode = render_mode
        self.screen = None
        self.clock = None
        self.screen_width = 800
        self.screen_height = 600
        self.scale = 200  # pixels per meter
        
        # Episode tracking
        self.max_episode_steps = 2000  # Longer episodes for swing-up task
        self.current_step = 0
        
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        # Reset state with pendulum starting in downward position
        self.state = np.array([
            np.random.uniform(-0.2, 0.2),  # disk_angle (random initial disk position)
            np.random.uniform(-0.1, 0.1),  # disk_velocity (small initial disk velocity)
            np.pi + np.random.uniform(-0.2, 0.2),  # pendulum_angle (pointing down with small variation)
            np.random.uniform(-0.1, 0.1)   # pendulum_velocity (small initial pendulum velocity)
        ])
        
        self.current_step = 0
        
        return self.state.astype(np.float32), {}
    
    def step(self, action):
        # Extract current state
        disk_angle, disk_velocity, pendulum_angle, pendulum_velocity = self.state
        
        # Apply action (motor torque)
        motor_torque = action[0] * self.max_torque
        
        # Simplified physics model for stability
        # The pendulum is affected by gravity and the motion of its attachment point
        
        # Centripetal acceleration at attachment point due to disk rotation
        centripetal_acc = self.connection_distance * disk_velocity**2
        
        # Effective gravity felt by pendulum (includes centripetal effects)
        # This is a simplified model - the actual coupling is more complex
        effective_gravity = self.g + centripetal_acc * np.cos(pendulum_angle - disk_angle)
        
        # Pendulum dynamics
        # Torque due to gravity
        gravity_torque = -self.pendulum_mass * effective_gravity * (self.pendulum_length / 2) * np.sin(pendulum_angle)
        
        # Friction torque
        friction_torque = -self.pendulum_friction * pendulum_velocity
        
        # Coupling torque from disk acceleration (simplified)
        coupling_torque = (self.pendulum_mass * self.connection_distance * (self.pendulum_length / 2) * 
                          disk_velocity**2 * np.sin(pendulum_angle - disk_angle))
        
        # Total pendulum torque
        pendulum_torque = gravity_torque + friction_torque + coupling_torque
        
        # Pendulum moment of inertia (rod about end)
        pendulum_inertia = (1/3) * self.pendulum_mass * self.pendulum_length**2
        
        # Pendulum acceleration
        pendulum_acceleration = pendulum_torque / pendulum_inertia
        
        # Disk dynamics
        # Reaction torque from pendulum (simplified)
        pendulum_reaction_torque = (self.pendulum_mass * self.pendulum_length * 
                                  self.connection_distance * pendulum_velocity * disk_velocity * 
                                  np.sin(pendulum_angle - disk_angle) * 0.1)  # Scaled down for stability
        
        # Total disk torque
        disk_torque = motor_torque - self.disk_friction * disk_velocity - pendulum_reaction_torque
        
        # Disk acceleration
        disk_acceleration = disk_torque / self.disk_inertia
        
        # Update state using Euler integration
        disk_velocity += disk_acceleration * self.dt
        disk_angle += disk_velocity * self.dt
        
        pendulum_velocity += pendulum_acceleration * self.dt
        pendulum_angle += pendulum_velocity * self.dt
        
        # Normalize angles to [-π, π]
        disk_angle = ((disk_angle + np.pi) % (2 * np.pi)) - np.pi
        pendulum_angle = ((pendulum_angle + np.pi) % (2 * np.pi)) - np.pi
        
        # Update state
        self.state = np.array([disk_angle, disk_velocity, pendulum_angle, pendulum_velocity])
        
        # Calculate reward
        reward = self._calculate_reward()
        
        # Check if episode is done
        self.current_step += 1
        
        # More lenient termination for swing-up task
        # Only terminate on extreme conditions
        terminated = (abs(disk_velocity) > 50 or abs(pendulum_velocity) > 50)  # Extreme velocities
        truncated = self.current_step >= self.max_episode_steps
        
        return self.state.astype(np.float32), reward, terminated, truncated, {}
    
    def _calculate_reward(self):
        """Calculate reward based on pendulum angle and system stability"""
        disk_angle, disk_velocity, pendulum_angle, pendulum_velocity = self.state
        
        # Main reward: keep pendulum upright (cos gives 1 when upright, -1 when hanging down)
        angle_reward = np.cos(pendulum_angle)
        
        # Additional reward for being in the upper half (helps with swing-up)
        height_reward = 0.5 * max(0, np.cos(pendulum_angle))  # Only positive when in upper half
        
        # Energy-based reward to encourage swinging motion when pendulum is down
        if np.cos(pendulum_angle) < 0:  # When pendulum is in lower half
            energy_reward = 0.1 * (pendulum_velocity**2)  # Reward kinetic energy
        else:
            energy_reward = 0
        
        # Penalize excessive velocities when near upright (encourage stability)
        if np.cos(pendulum_angle) > 0.8:  # When nearly upright
            velocity_penalty = -0.01 * (disk_velocity**2 + pendulum_velocity**2)
        else:
            velocity_penalty = -0.001 * (disk_velocity**2)  # Less penalty during swing-up
        
        # Small penalty for large disk angles (encourage staying near center)
        disk_angle_penalty = -0.001 * disk_angle**2
        
        total_reward = angle_reward + height_reward + energy_reward + velocity_penalty + disk_angle_penalty
        
        return total_reward
    
    def render(self):
        if self.render_mode == "human":
            return self._render_human()
        return None
    
    def _render_human(self):
        if self.screen is None:
            pygame.init()
            self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
            pygame.display.set_caption("Inverted Pendulum on Rotating Disk")
        if self.clock is None:
            self.clock = pygame.time.Clock()
        
        # Clear screen
        self.screen.fill((255, 255, 255))
        
        # Calculate positions
        center_x = self.screen_width // 2
        center_y = self.screen_height // 2
        
        disk_angle, disk_velocity, pendulum_angle, pendulum_velocity = self.state
        
        # Draw disk
        disk_radius_pixels = int(self.disk_radius * self.scale)
        pygame.draw.circle(self.screen, (100, 100, 100), (center_x, center_y), disk_radius_pixels, 3)
        
        # Draw disk center
        pygame.draw.circle(self.screen, (0, 0, 0), (center_x, center_y), 5)
        
        # Draw connection point on disk
        connection_x = center_x + self.connection_distance * self.scale * np.cos(disk_angle)
        connection_y = center_y + self.connection_distance * self.scale * np.sin(disk_angle)
        pygame.draw.circle(self.screen, (255, 0, 0), (int(connection_x), int(connection_y)), 8)
        
        # Draw pendulum
        pendulum_end_x = connection_x + self.pendulum_length * self.scale * np.cos(pendulum_angle - np.pi/2)
        pendulum_end_y = connection_y + self.pendulum_length * self.scale * np.sin(pendulum_angle - np.pi/2)
        
        pygame.draw.line(self.screen, (0, 0, 255), 
                        (int(connection_x), int(connection_y)), 
                        (int(pendulum_end_x), int(pendulum_end_y)), 5)
        
        # Draw pendulum mass
        pygame.draw.circle(self.screen, (0, 0, 255), (int(pendulum_end_x), int(pendulum_end_y)), 10)
        
        # Draw angle indicators
        font = pygame.font.Font(None, 36)
        disk_text = font.render(f"Disk: {disk_angle:.2f} rad", True, (0, 0, 0))
        pendulum_text = font.render(f"Pendulum: {pendulum_angle:.2f} rad", True, (0, 0, 0))
        step_text = font.render(f"Step: {self.current_step}", True, (0, 0, 0))
        
        self.screen.blit(disk_text, (10, 10))
        self.screen.blit(pendulum_text, (10, 50))
        self.screen.blit(step_text, (10, 90))
        
        pygame.display.flip()
        self.clock.tick(50)  # 50 FPS
        
        # Handle pygame events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
        
        return None
    
    def close(self):
        if self.screen is not None:
            pygame.quit()
            self.screen = None
            self.clock = None


class TrainingCallback(BaseCallback):
    """Custom callback for tracking training progress"""
    
    def __init__(self, verbose=0):
        super().__init__(verbose)
        self.episode_rewards = []
        self.episode_lengths = []
        
    def _on_step(self) -> bool:
        # Check if episode ended
        infos = self.locals.get('infos', [])
        
        for info in infos:
            if 'episode' in info:
                episode_reward = info['episode'].get('r', 0)
                episode_length = info['episode'].get('l', 0)
                
                self.episode_rewards.append(episode_reward)
                self.episode_lengths.append(episode_length)
                
                if len(self.episode_rewards) % 100 == 0:
                    avg_reward = np.mean(self.episode_rewards[-100:])
                    print(f"Episodes: {len(self.episode_rewards)}, Avg Reward (last 100): {avg_reward:.2f}")
        
        return True


def train_ppo_agent(total_timesteps=200000):
    """Train PPO agent on the inverted pendulum environment"""
    
    print("Creating environment...")
    env = make_vec_env(InvertedPendulumEnv, n_envs=4, seed=42)
    
    print("Initializing PPO agent...")
    model = PPO(
        "MlpPolicy",
        env,
        learning_rate=3e-4,
        n_steps=2048,
        batch_size=64,
        n_epochs=10,
        gamma=0.99,
        gae_lambda=0.95,
        clip_range=0.2,
        ent_coef=0.0,
        verbose=1,
        tensorboard_log="./ppo_inverted_pendulum_tensorboard/"
    )
    
    print("Starting training...")
    callback = TrainingCallback()
    
    start_time = time.time()
    model.learn(total_timesteps=total_timesteps, callback=callback)
    training_time = time.time() - start_time
    
    print(f"Training completed in {training_time:.2f} seconds")
    
    # Save the model
    model.save("ppo_inverted_pendulum")
    print("Model saved as 'ppo_inverted_pendulum'")
    
    return model, callback


def test_trained_agent(model_path="ppo_inverted_pendulum", episodes=5):
    """Test the trained agent with visualization"""
    
    print("Loading trained model...")
    model = PPO.load(model_path)
    
    print("Testing trained agent...")
    env = InvertedPendulumEnv(render_mode="human")
    
    for episode in range(episodes):
        obs, _ = env.reset()
        episode_reward = 0
        step = 0
        
        print(f"\nEpisode {episode + 1}")
        
        while True:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, _ = env.step(action)
            episode_reward += reward
            step += 1
            
            env.render()
            
            if terminated or truncated:
                print(f"Episode finished after {step} steps, Total reward: {episode_reward:.2f}")
                break
        
        time.sleep(1)  # Pause between episodes
    
    env.close()


def plot_training_progress(callback):
    """Plot training progress"""
    plt.figure(figsize=(12, 4))
    
    plt.subplot(1, 2, 1)
    plt.plot(callback.episode_rewards)
    plt.title('Episode Rewards')
    plt.xlabel('Episode')
    plt.ylabel('Reward')
    
    plt.subplot(1, 2, 2)
    plt.plot(callback.episode_lengths)
    plt.title('Episode Lengths')
    plt.xlabel('Episode')
    plt.ylabel('Steps')
    
    plt.tight_layout()
    plt.savefig('training_progress.png')
    plt.show()


def main():
    """Main function to run training and testing"""
    
    print("=== Inverted Pendulum PPO Training ===")
    print("This script will train a PPO agent to balance an inverted pendulum")
    print("on a rotating disk using motor torque control.\n")
    
    # Ask user what they want to do
    print("Options:")
    print("1. Train a new agent")
    print("2. Test existing agent")
    print("3. Train and then test")
    
    choice = input("\nEnter your choice (1-3): ").strip()
    
    if choice == "1":
        # Train only
        model, callback = train_ppo_agent()
        plot_training_progress(callback)
        
    elif choice == "2":
        # Test only
        test_trained_agent()
        
    elif choice == "3":
        # Train and test
        model, callback = train_ppo_agent()
        plot_training_progress(callback)
        
        input("\nPress Enter to start testing the trained agent...")
        test_trained_agent()
        
    else:
        print("Invalid choice. Please run again and select 1, 2, or 3.")


if __name__ == "__main__":
    main()