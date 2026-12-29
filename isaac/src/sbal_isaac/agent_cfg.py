# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

from isaaclab.utils import configclass
from isaaclab_rl.rsl_rl import RslRlMLPModelCfg, RslRlOnPolicyRunnerCfg, RslRlPpoAlgorithmCfg


@configclass
class DiskRodPPORunnerCfg(RslRlOnPolicyRunnerCfg):
    """PPO training settings for the disk-rod task. Explained in documentation/ppo.md."""

    num_steps_per_env = 16  # steps per env before an update (x 4096 envs = 65 536 samples)
    max_iterations = 300  # number of "collect, then update" rounds
    save_interval = 50  # iterations between checkpoints
    experiment_name = "disk_rod"  # log folder: logs/rsl_rl/disk_rod
    # observation group (env_cfg.py) per network: the critic sees the true state, the actor only the sensors
    obs_groups = {"actor": ["policy"], "critic": ["critic"]}
    actor = RslRlMLPModelCfg(
        hidden_dims=[32, 32],  # neurons per hidden layer
        activation="elu",  # or "tanh", "relu"
        obs_normalization=False,  # True: scale observations by running mean and spread
        distribution_cfg=RslRlMLPModelCfg.GaussianDistributionCfg(init_std=1.0),  # start sigma, 1.0 = full torque
    )
    critic = RslRlMLPModelCfg(  # training only, may be larger than the actor
        hidden_dims=[32, 32],
        activation="elu",
        obs_normalization=False,
    )
    algorithm = RslRlPpoAlgorithmCfg(
        value_loss_coef=1.0,  # weight of the critic loss
        use_clipped_value_loss=True,  # limit the change of V per update
        clip_param=0.2,  # epsilon: at most 20 % more or less likely per update
        entropy_coef=0.005,  # exploration bonus, higher explores longer
        num_learning_epochs=5,  # passes over the data per iteration
        num_mini_batches=4,  # gradient steps per pass
        learning_rate=1.0e-3,  # start value
        schedule="adaptive",  # adapt the learning rate to hit desired_kl, or "fixed"
        gamma=0.99,  # discount, looks about 1 / (1 - gamma) = 100 steps = 1 s ahead
        lam=0.95,  # GAE lambda: 1 trusts rewards (noisy), 0 trusts the critic (biased)
        desired_kl=0.01,  # target policy change per update, smaller is calmer
        max_grad_norm=1.0,  # upper limit for the gradient size
    )
