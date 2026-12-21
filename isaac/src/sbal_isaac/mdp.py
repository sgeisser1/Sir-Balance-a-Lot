# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Our own action, observation, reward and termination terms.

Angles only enter through sine and cosine, so nothing jumps at +-pi and the
disk may turn as often as it likes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import torch
from isaaclab.envs.mdp.actions.actions_cfg import JointEffortActionCfg
from isaaclab.envs.mdp.actions.joint_actions import JointEffortAction
from isaaclab.managers import ManagerTermBase, SceneEntityCfg
from isaaclab.utils import configclass
from isaaclab.utils.math import sample_uniform

if TYPE_CHECKING:
    from isaaclab.assets import Articulation
    from isaaclab.envs import ManagerBasedRLEnv
    from isaaclab.managers import ObservationTermCfg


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


class MotorTorqueAction(JointEffortAction):
    """Motor model: the commanded torque with a gain error and cogging.

    The torque on the disk is ``gain * command + amplitude * sin(periods * alpha + phase)``.
    Gain, amplitude and phase are drawn anew for each environment at every reset.
    """

    cfg: MotorTorqueActionCfg

    def __init__(self, cfg: MotorTorqueActionCfg, env: ManagerBasedRLEnv):
        super().__init__(cfg, env)
        self._gain = torch.ones(self.num_envs, 1, device=self.device)
        self._cogging_amplitude = torch.zeros(self.num_envs, 1, device=self.device)
        self._cogging_phase = torch.zeros(self.num_envs, 1, device=self.device)
        self.reset()

    def reset(self, env_ids=None) -> None:
        """Draw new motor parameters for the given environments (all if None)."""
        super().reset(env_ids)
        ids = slice(None) if env_ids is None else env_ids
        shape = (self.num_envs, 1)
        self._gain[ids] = sample_uniform(*self.cfg.gain_range, shape, self.device)[ids]
        self._cogging_amplitude[ids] = sample_uniform(*self.cfg.cogging_amplitude_range, shape, self.device)[ids]
        self._cogging_phase[ids] = sample_uniform(-torch.pi, torch.pi, shape, self.device)[ids]

    def apply_actions(self) -> None:
        """Send the torque to the simulation. Called at every physics step."""
        alpha = self._asset.data.joint_pos.torch[:, self._joint_ids]
        cogging = self._cogging_amplitude * torch.sin(self.cfg.cogging_periods * alpha + self._cogging_phase)
        torque = self._gain * self.processed_actions + cogging
        self._asset.set_joint_effort_target_index(target=torque, joint_ids=self._joint_ids)


@configclass
class MotorTorqueActionCfg(JointEffortActionCfg):
    """Configuration of :class:`MotorTorqueAction`."""

    class_type: type = MotorTorqueAction
    gain_range: tuple[float, float] = (1.0, 1.0)
    """Range of the factor on the commanded torque (1.0 = exact)."""
    cogging_amplitude_range: tuple[float, float] = (0.0, 0.0)
    """Range of the cogging torque amplitude [Nm]."""
    cogging_periods: int = 0
    """Number of cogging bumps per turn of the disk."""


class camera_rod_state(ManagerTermBase):
    """Observe the rod the way the camera does.

    The image pipeline delivers ``beta``, the rod angle relative to the disk.
    The measurement has a fixed offset (e.g. markers not placed exactly), drawn
    per environment at every reset, and noise that changes every step. The delay
    of the camera is set on the observation term itself.

    Returns ``[sin(beta), cos(beta), beta_dot]`` as measured, shape ``(num_envs, 3)``.
    """

    def __init__(self, cfg: ObservationTermCfg, env: ManagerBasedRLEnv):
        super().__init__(cfg, env)
        self._angle_offset = torch.zeros(env.num_envs, device=env.device)
        self.reset()

    def reset(self, env_ids=None) -> None:
        """Draw a new angle offset for the given environments (all if None)."""
        ids = slice(None) if env_ids is None else env_ids
        offset_range = self.cfg.params["angle_offset_range"]
        self._angle_offset[ids] = sample_uniform(*offset_range, (self.num_envs,), self._angle_offset.device)[ids]

    def __call__(
        self,
        env: ManagerBasedRLEnv,
        asset_cfg: SceneEntityCfg,
        angle_offset_range: tuple[float, float],
        angle_noise_std: float,
        speed_noise_std: float,
    ) -> torch.Tensor:
        """Compute the measurement.

        Args:
            env: The environment.
            asset_cfg: The robot with the rod joint selected.
            angle_offset_range: Range of the fixed angle offset [rad]. Used in :meth:`reset`.
            angle_noise_std: Standard deviation of the angle noise [rad].
            speed_noise_std: Standard deviation of the angular velocity noise [rad/s].

        Returns:
            ``[sin(beta), cos(beta), beta_dot]`` as measured, shape ``(num_envs, 3)``.
        """
        asset: Articulation = env.scene[asset_cfg.name]
        beta = asset.data.joint_pos.torch[:, asset_cfg.joint_ids].sum(dim=1)
        beta_dot = asset.data.joint_vel.torch[:, asset_cfg.joint_ids].sum(dim=1)
        beta = beta + self._angle_offset + angle_noise_std * torch.randn_like(beta)
        beta_dot = beta_dot + speed_noise_std * torch.randn_like(beta_dot)
        return torch.stack([torch.sin(beta), torch.cos(beta), beta_dot], dim=1)
