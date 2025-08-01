import yaml
import torch
import os
import time

from rl.rl_pipeline import RLPipeline, PPOTrainer, SummaryWriter, load_and_process_config

# --- Configuration ---
# # Simulation parameters for the physics engine and environment
# with open('max/configs/disk_rod_default.yml', 'r') as file:
#     sim_config = yaml.safe_load(file)

# # Reinforcement learning and PPO-specific hyperparameters
# with open('max/configs/rl.yml', 'r') as file:
#     rl_config = yaml.safe_load(file)

sim_config = load_and_process_config('max/configs/disk_rod_default.yml')
rl_config = load_and_process_config('max/configs/rl.yml') # Handles expressions like: alpha_min: "-pi / 2" # Will be converted to -1.57079...

# --- Training Parameters ---
TOTAL_TIMESTEPS = 10000000
ROLLOUT_STEPS = 2048*4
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

# How to start the TensorBoard overview
# tensorboard --logdir runs
print("How to start the TensorBoard overview:")
print("tensorboard --logdir runs")