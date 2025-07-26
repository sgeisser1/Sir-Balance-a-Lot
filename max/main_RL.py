import yaml
import torch
import os

from rl.rl_pipeline import RLPipeline, PPOTrainer

# --- Configuration ---
# Simulation parameters for the physics engine and environment
with open('max/configs/disk_rod_default.yml', 'r') as file:
    sim_config = yaml.safe_load(file)

# Reinforcement learning and PPO-specific hyperparameters
with open('max/configs/rl.yml', 'r') as file:
    rl_config = yaml.safe_load(file)

# --- Training Parameters ---
TOTAL_TIMESTEPS = 1000000
ROLLOUT_STEPS = 2048
SAVE_PATH = "trained_models/ppo_disk_rod"

# --- Setup and Run Training ---
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Using device: {DEVICE}")
print("Initializing RL Pipeline and PPO Trainer...")
pipeline = RLPipeline(sim_config=sim_config, rl_config=rl_config)
trainer = PPOTrainer(pipeline=pipeline, rl_config=rl_config, device=DEVICE)

print("Starting training...")
trainer.train(total_timesteps=TOTAL_TIMESTEPS, rollout_steps=ROLLOUT_STEPS, save_path=SAVE_PATH)