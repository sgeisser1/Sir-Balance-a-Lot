# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

from isaaclab.utils import configclass
from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, RslRlOnPolicyRunnerCfg, RslRlPpoAlgorithmCfg


@configclass
class DiskRodPPORunnerCfg(RslRlOnPolicyRunnerCfg):
    """PPO training settings for the disk-rod task."""

    # Steps every env runs before one update. 4096 envs x 16 steps = 65 536 samples, 0.16 s of motion.
    # More: sees further what follows an action, but fewer updates per second.
    num_steps_per_env = 16
    # Number of "collect data, then update" rounds. One training = 300 x 65 536 = about 20 million steps.
    max_iterations = 300
    # Save a checkpoint every 50 iterations.
    save_interval = 50
    # Name of the log folder: logs/rsl_rl/disk_rod/<date>.
    experiment_name = "disk_rod"
    # Which observation group each network gets. Both get "policy", the group defined in env_cfg.py.
    obs_groups = {"actor": ["policy"], "critic": ["policy"]}
    actor = RslRlMLPModelCfg(
        # Two hidden layers with 32 neurons each. Larger learns harder tasks, but slower and less robust.
        hidden_dims=[32, 32],
        # Nonlinearity between the layers. Alternatives: "tanh", "relu".
        activation="elu",
        # True: scale every observation by its running mean and spread before it enters the network.
        obs_normalization=False,
        # The action is drawn from a normal distribution around the actor output.
        # init_std: its standard deviation at the start, in action units (1.0 = the full torque range).
        # It is one learned number, the same in every state. Larger explores more at the start.
        distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=1.0),
    )
    # The critic is only used in training, so it may be larger than the actor.
    critic = RslRlMLPModelCfg(
        hidden_dims=[32, 32],
        activation="elu",
        obs_normalization=False,
    )
    algorithm = RslRlPpoAlgorithmCfg(
        # Weight of the critic loss against the actor loss.
        value_loss_coef=1.0,
        # Limit how far the critic value may move per update, like clip_param for the actor.
        use_clipped_value_loss=True,
        # Epsilon: an action may become at most 20 % more or less likely per update. Smaller is calmer.
        clip_param=0.2,
        # Reward for a wide action distribution. Higher explores longer; too high never settles.
        entropy_coef=0.005,
        # Passes over the collected data per iteration. More uses the data better, but risks too large a change.
        num_learning_epochs=5,
        # Each pass is split into 4 parts of 16 384 samples, one gradient step per part.
        num_mini_batches=4,
        # Step size of the optimizer at the start.
        learning_rate=1.0e-3,
        # "adaptive": raise or lower the learning rate so that the policy changes by desired_kl per update.
        # "fixed": keep learning_rate constant.
        schedule="adaptive",
        # Discount: a reward n steps ahead counts gamma^n. Looks about 1 / (1 - gamma) = 100 steps = 1 s ahead.
        gamma=0.99,
        # GAE lambda: 1.0 trusts the measured rewards (noisy), 0.0 trusts the critic (biased).
        lam=0.95,
        # Target change of the policy per update (KL divergence), used by the adaptive schedule.
        # Smaller is calmer and slower.
        desired_kl=0.01,
        # Upper limit for the gradient size. Protects against single huge steps.
        max_grad_norm=1.0,
    )
