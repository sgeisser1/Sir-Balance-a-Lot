# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Isaac Lab simulation of the Sir Balance-a-Lot disk-rod system.

Importing this package registers the task with Gymnasium.
"""

import gymnasium as gym

gym.register(
    id="Sbal-Disk-Rod",
    entry_point="isaaclab.envs:ManagerBasedRLEnv",
    disable_env_checker=True,
    kwargs={
        "env_cfg_entry_point": f"{__name__}.env_cfg:DiskRodEnvCfg",
        "rsl_rl_cfg_entry_point": f"{__name__}.agent_cfg:DiskRodPPORunnerCfg",
        "default_agent": "rsl_rl",
    },
)
