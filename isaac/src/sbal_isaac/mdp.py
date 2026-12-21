# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Our own observation, reward and termination functions.

Angles only enter through sine and cosine, so nothing jumps at +-pi and the
disk may turn as often as it likes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import torch
from isaaclab.managers import SceneEntityCfg

if TYPE_CHECKING:
    from isaaclab.assets import Articulation
    from isaaclab.envs import ManagerBasedRLEnv


def _angle_sum(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Return the sum of the selected joint angles [rad], shape ``(num_envs,)``."""
    asset: Articulation = env.scene[asset_cfg.name]
    return asset.data.joint_pos.torch[:, asset_cfg.joint_ids].sum(dim=1)


def joint_pos_sin_cos(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Observe each selected joint angle as its sine and cosine.

    Args:
        env: The environment.
        asset_cfg: The robot and the joints to observe.

    Returns:
        ``[sin(q_1), ..., sin(q_n), cos(q_1), ..., cos(q_n)]``, shape ``(num_envs, 2 n)``.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    joint_pos = asset.data.joint_pos.torch[:, asset_cfg.joint_ids]
    return torch.cat([torch.sin(joint_pos), torch.cos(joint_pos)], dim=1)


def upright(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Reward how upright the sum of the selected joint angles is.

    With both joints selected the sum is the rod angle in the world; with only
    the disk joint it is the disk angle.

    Args:
        env: The environment.
        asset_cfg: The robot and the joints whose angles are summed.

    Returns:
        ``(1 + cos(sum)) / 2``: 1 when pointing up, 0 when pointing down. Shape ``(num_envs,)``.
    """
    return 0.5 * (1.0 + torch.cos(_angle_sum(env, asset_cfg)))


def tilted_beyond(env: ManagerBasedRLEnv, max_angle: float, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Terminate when the sum of the selected joint angles is further than ``max_angle`` from upright.

    Args:
        env: The environment.
        max_angle: Largest allowed deviation from upright [rad].
        asset_cfg: The robot and the joints whose angles are summed.

    Returns:
        True where the limit is exceeded, shape ``(num_envs,)``.
    """
    return torch.cos(_angle_sum(env, asset_cfg)) < torch.cos(torch.tensor(max_angle))
