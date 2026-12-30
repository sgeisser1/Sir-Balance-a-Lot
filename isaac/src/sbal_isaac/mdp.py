# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Our own action, observation, event, reward and termination terms.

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
from isaaclab.utils.math import sample_uniform, wrap_to_pi

if TYPE_CHECKING:
    from isaaclab.assets import Articulation
    from isaaclab.envs import ManagerBasedRLEnv
    from isaaclab.managers import CurriculumTermCfg, ObservationTermCfg, TerminationTermCfg


def _angle_sum(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Return the sum of the selected joint angles [rad], shape ``(num_envs,)``."""
    asset: Articulation = env.scene[asset_cfg.name]
    return asset.data.joint_pos.torch[:, asset_cfg.joint_ids].sum(dim=1)


def friction_factor(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg, nominal: tuple[float, ...]) -> torch.Tensor:
    """Observe how much dry friction each selected joint has, compared with the system config.

    Only the simulation knows this, so it is for the critic, not for the policy.

    Args:
        env: The environment.
        asset_cfg: The robot with the joints selected.
        nominal: Coulomb friction of each selected joint from the system config [Nm].

    Returns:
        The natural logarithm of ``friction / nominal`` per joint (0 = as in the config),
        shape ``(num_envs, joints)``.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    friction = asset.data.joint_friction_coeff.torch[:, asset_cfg.joint_ids]
    return torch.log(friction / torch.tensor(nominal, device=friction.device))


def last_motor_command(env: ManagerBasedRLEnv, action_name: str, torque_max: float) -> torch.Tensor:
    """Observe the motor command of the previous control step, as the motor got it.

    The command is limited to the largest torque. The raw output of the policy is not: fed back as
    an observation it can grow without bound.

    Args:
        env: The environment.
        action_name: Name of the motor's action term.
        torque_max: Largest motor torque [Nm].

    Returns:
        The command as a share of the largest torque, in [-1, 1], shape ``(num_envs, 1)``.
    """
    return env.action_manager.get_term(action_name).processed_actions / torque_max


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


def reset_some_to_hanging(
    env: ManagerBasedRLEnv, env_ids: torch.Tensor, share: float, asset_cfg: SceneEntityCfg
) -> None:
    """Start a share of the resetting robots hanging at rest: hinge at the bottom, rod straight down.

    This is how the real rig rests, ``alpha = pi`` and ``beta = 0``. Place this event after the
    random resets: it overwrites their state for the chosen robots.

    Args:
        env: The environment.
        env_ids: The environments that are being reset.
        share: Share of these environments that start hanging, 0 to 1.
        asset_cfg: The robot with the disk joint first and the rod joint second.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    if isinstance(env_ids, slice):  # the first reset names all environments as a slice
        env_ids = torch.arange(env.num_envs, device=env.device)[env_ids]
    chosen = env_ids[torch.rand(len(env_ids), device=env_ids.device) < share]
    if len(chosen) == 0:
        return
    joint_pos = torch.zeros(len(chosen), 2, device=env.device)
    joint_pos[:, 0] = torch.pi
    asset.write_joint_position_to_sim_index(position=joint_pos, joint_ids=asset_cfg.joint_ids, env_ids=chosen)
    asset.write_joint_velocity_to_sim_index(
        velocity=torch.zeros_like(joint_pos), joint_ids=asset_cfg.joint_ids, env_ids=chosen
    )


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


def standing(env: ManagerBasedRLEnv, angle_scale: float, speed_scale: float, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Reward standing still and upright: a sharp peak, unlike the wide ``upright``.

    With both joints selected, angle and speed are those of the rod in the world
    (``alpha + beta``), so the disk angle alone does not matter.

    Args:
        env: The environment.
        angle_scale: Deviation from upright at which the reward has dropped to 37 % [rad].
        speed_scale: Angular speed at which the reward has dropped to 37 % [rad/s].
        asset_cfg: The robot and the joints whose angles and speeds are summed.

    Returns:
        ``exp(-(angle / angle_scale)^2 - (speed / speed_scale)^2)``: 1 when upright and at rest,
        close to 0 when tilted or moving. Shape ``(num_envs,)``.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    angle_sum = _angle_sum(env, asset_cfg)
    angle = torch.atan2(torch.sin(angle_sum), torch.cos(angle_sum))  # wrapped to (-pi, pi]
    speed = asset.data.joint_vel.torch[:, asset_cfg.joint_ids].sum(dim=1)
    return torch.exp(-((angle / angle_scale) ** 2) - (speed / speed_scale) ** 2)


def standing_centered(
    env: ManagerBasedRLEnv, angle_scale: float, speed_scale: float, disk_angle_scale: float, asset_cfg: SceneEntityCfg
) -> torch.Tensor:
    """Reward a standing rod for having its hinge on top of the disk.

    The rod can stand upright at any disk angle. This term is ``standing`` times a peak around
    ``alpha = 0``, so it only counts while the rod stands and then pulls the hinge to the top.

    Args:
        env: The environment.
        angle_scale: Deviation of the rod from upright at which the reward has dropped to 37 % [rad].
        speed_scale: Angular speed of the rod at which the reward has dropped to 37 % [rad/s].
        disk_angle_scale: Disk angle at which the reward has dropped to 37 % [rad].
        asset_cfg: The robot with the disk joint first and the rod joint second.

    Returns:
        ``standing * exp(-(alpha / disk_angle_scale)^2)``: 1 when the rod stands still with the hinge
        on top, close to 0 when the rod does not stand or the hinge is off to the side.
        Shape ``(num_envs,)``.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    alpha = asset.data.joint_pos.torch[:, asset_cfg.joint_ids][:, 0]  # first selected joint: the disk
    alpha = torch.atan2(torch.sin(alpha), torch.cos(alpha))  # wrapped to (-pi, pi]
    return standing(env, angle_scale, speed_scale, asset_cfg) * torch.exp(-((alpha / disk_angle_scale) ** 2))


def rod_energy(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Return the energy of the rod as a pendulum about its hinge, scaled to 0 hanging and 1 upright.

    ``E = J / 2 * theta_dot^2 + m g l (cos(theta) - 1)`` with the rod angle in the world
    ``theta = alpha + beta``, the rod's inertia about the hinge ``J``, its mass ``m`` and the
    distance ``l`` from the hinge to its center of mass. The result is ``1 + E / (2 m g l)``.
    The motion of the hinge itself is left out, so this is the energy a rod on a resting disk
    would have. Mass, center of mass and inertia are read from the simulation.

    Args:
        env: The environment.
        asset_cfg: The robot with both joints and the rod body selected.

    Returns:
        0 for hanging at rest, 1 for upright at rest or any motion that just reaches the top,
        above 1 for a rod that swings over the top. Shape ``(num_envs,)``.
    """
    asset: Articulation = env.scene[asset_cfg.name]
    data = asset.data
    rod = asset_cfg.body_ids[0]
    mass = data.body_mass.torch[:, rod]
    lever = torch.linalg.norm(data.body_com_pos_b.torch[:, rod, 1:], dim=1)  # the hinge axis is x
    inertia = data.body_inertia.torch[:, rod, 0] + mass * lever**2  # I_xx moved from the center of mass to the hinge
    height_energy = mass * torch.linalg.norm(data.GRAVITY_VEC_W.torch, dim=1) * lever
    speed = data.joint_vel.torch[:, asset_cfg.joint_ids].sum(dim=1)
    energy = 0.5 * inertia * speed**2 + height_energy * (torch.cos(_angle_sum(env, asset_cfg)) - 1.0)
    return 1.0 + energy / (2.0 * height_energy)


def pendulum_energy(env: ManagerBasedRLEnv, asset_cfg: SceneEntityCfg) -> torch.Tensor:
    """Reward the rod for having the energy it needs to stand upright, no more and no less.

    Swinging up means pumping energy into the rod. This reward grows with every higher swing,
    also while the rod passes the bottom, where ``upright`` drops to 0.

    Args:
        env: The environment.
        asset_cfg: The robot with both joints and the rod body selected.

    Returns:
        ``1 - |rod_energy - 1|``, not below 0: 0 for hanging at rest, 1 at the energy of
        standing upright, falling again for a rod that spins. Shape ``(num_envs,)``.
    """
    return torch.clamp(1.0 - torch.abs(rod_energy(env, asset_cfg) - 1.0), min=0.0)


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


class fell_after_standing(ManagerTermBase):
    """Terminate when a rod that already stood falls over.

    A rod counts as standing once it has stayed within ``up_angle`` of upright for ``up_time``
    without a break. From then on the episode ends as soon as the rod is further than
    ``fall_angle`` from upright. A rod that has not stood yet never ends the episode, so
    swinging up may take as long as it needs.

    Returns True where the rod fell, shape ``(num_envs,)``.
    """

    def __init__(self, cfg: TerminationTermCfg, env: ManagerBasedRLEnv):
        super().__init__(cfg, env)
        self._steps_up = torch.zeros(env.num_envs, dtype=torch.long, device=env.device)
        self._has_stood = torch.zeros(env.num_envs, dtype=torch.bool, device=env.device)

    def reset(self, env_ids=None) -> None:
        """Forget that the rod stood, for the given environments (all if None)."""
        ids = slice(None) if env_ids is None else env_ids
        self._steps_up[ids] = 0
        self._has_stood[ids] = False

    def __call__(
        self, env: ManagerBasedRLEnv, up_angle: float, up_time: float, fall_angle: float, asset_cfg: SceneEntityCfg
    ) -> torch.Tensor:
        """Update the memory and report the fallen rods.

        Args:
            env: The environment.
            up_angle: The rod is up within this angle from upright [rad].
            up_time: Time the rod must stay up without a break to count as standing [s].
            fall_angle: A rod that stood has fallen beyond this angle from upright [rad].
            asset_cfg: The robot with the disk and the rod joint selected.

        Returns:
            True where a rod that stood has fallen, shape ``(num_envs,)``.
        """
        closeness = torch.cos(_angle_sum(env, asset_cfg))  # 1 upright, -1 hanging
        is_up = closeness > torch.cos(torch.tensor(up_angle))
        self._steps_up = torch.where(is_up, self._steps_up + 1, torch.zeros_like(self._steps_up))
        self._has_stood |= self._steps_up * env.step_dt >= up_time
        return self._has_stood & (closeness < torch.cos(torch.tensor(fall_angle)))


class adapt_sensor_noise(ManagerTermBase):
    """Let the sensor disturbances grow as long as the policy copes with them.

    The share of the full disturbances starts at ``start_share``. At fixed intervals it is raised
    by ``step`` if the finished episodes earned more than ``grow_above`` of the reward
    ``reward_term``, and lowered by ``step`` if they earned less than ``shrink_below``. So the
    policy first learns to swing up and stand without noise and then gets used to the noise at
    its own pace. Scaled are the encoder speed noise, the camera's angle offset and angle noise
    (and with it the noise of the speed computed from the angles) and the chance of a lost frame.
    The delay is not scaled.

    The share is not stored in a checkpoint: a continued training starts at ``start_share`` again.
    Without this term (``cfg.curriculum = None``) the sensors have their full disturbances.
    """

    SCALED = ("encoder_speed_noise_std", "angle_offset_range", "angle_noise_std", "frame_loss_prob")
    """Parameters of the observation term ``sensors`` that are scaled."""

    def __init__(self, cfg: CurriculumTermCfg, env: ManagerBasedRLEnv):
        super().__init__(cfg, env)
        # the observation manager works on its own copy of the configuration, so change that one
        self._sensors = env.observation_manager.cfg.policy.sensors.params
        self._full = {name: self._sensors[name] for name in self.SCALED}
        self._share = float(cfg.params["start_share"])
        self._score = 0.0  # running mean of the reward of finished episodes
        self._next_change = int(cfg.params["interval_steps"])
        self._set_share(self._share)

    def _set_share(self, share: float) -> None:
        """Scale all sensor disturbances to the given share of their full size."""
        for name, full in self._full.items():
            self._sensors[name] = tuple(share * x for x in full) if isinstance(full, tuple) else share * full

    def __call__(
        self,
        env: ManagerBasedRLEnv,
        env_ids: torch.Tensor,
        reward_term: str,
        grow_above: float,
        shrink_below: float,
        step: float,
        interval_steps: int,
        start_share: float,
    ) -> dict[str, float]:
        """Update the running reward with the episodes that just ended and adapt the disturbances.

        Args:
            env: The environment.
            env_ids: Environments that are being reset, i.e. whose episode just ended (or a slice for all).
            reward_term: Name of the reward term that measures how well the policy copes.
            grow_above: The disturbances grow if the reward is above this value. In the unit of
                the training log: weighted reward per second, averaged over the episode length.
            shrink_below: The disturbances shrink if the reward is below this value.
            step: By how much the share changes at once.
            interval_steps: Control steps of the training between two changes.
            start_share: Share at the start of the training. Read once, in ``__init__``.

        Returns:
            The current share of the full disturbances (0 to 1) and the running reward. Both are logged.
        """
        sums = env.reward_manager._episode_sums[reward_term][env_ids]
        if sums.numel() > 0:
            finished = (sums / env.max_episode_length_s).mean().item()
            # one full turnover of the environments replaces the running mean
            self._score += (finished - self._score) * min(sums.numel() / env.num_envs, 1.0)
        if env.common_step_counter >= self._next_change:
            self._next_change = env.common_step_counter + interval_steps
            if self._score > grow_above:
                self._share = min(self._share + step, 1.0)
            elif self._score < shrink_below:
                self._share = max(self._share - step, 0.0)
            self._set_share(self._share)
        return {"share": self._share, "score": self._score}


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


class strobe_measurement(ManagerTermBase):
    """Observe disk and rod the way the real rig does: everything belongs to one camera frame.

    The camera is the clock. At its strobe the microcontroller stores the encoder values, so disk
    and rod are measured at the same moment, and the delay set on the observation term applies to
    both.

    * Encoder: the disk angle ``alpha`` is exact, its speed has noise.
    * Camera: the image pipeline delivers ``beta``, the rod angle relative to the disk, with a
      fixed offset (e.g. markers not placed exactly), drawn per environment at every reset, and
      noise that changes every frame. The camera does not measure a speed: ``beta_dot`` is the
      difference of two measured angles divided by the time between them. The offset cancels in
      it, the angle noise does not: a noise of ``sigma`` gives ``sqrt(2) * sigma / dt``.
    * Lost frames: with a given chance per frame the camera loses the rod (blur, lighting, a late
      image), for one frame or for several in a row. Meanwhile the rod values of the last good
      frame are repeated and ``rod_seen`` is 0, so the policy knows that they are old. The next
      speed is taken over the longer time. The encoder values still arrive. With
      ``report_lost_frames`` off, ``rod_seen`` stays 1 (to test what the flag is worth).

    Returns ``[sin(alpha), cos(alpha), alpha_dot, sin(beta), cos(beta), beta_dot, rod_seen]`` as
    measured, shape ``(num_envs, 7)``.
    """

    def __init__(self, cfg: ObservationTermCfg, env: ManagerBasedRLEnv):
        super().__init__(cfg, env)
        self._angle_offset = torch.zeros(env.num_envs, device=env.device)
        self._last_angle = torch.zeros(env.num_envs, device=env.device)  # measured angle of the last good frame
        self._frames_since = torch.zeros(env.num_envs, device=env.device)  # frames since then; 0 = none yet
        self._rod = torch.zeros(env.num_envs, 3, device=env.device)  # rod values of the last good frame
        self._lost_left = torch.zeros(env.num_envs, dtype=torch.long, device=env.device)  # frames still to lose
        self._frame = -1  # control step of the newest frame, so that a second call in a step repeats it
        self._measurement = torch.zeros(env.num_envs, 7, device=env.device)
        self.reset()

    def reset(self, env_ids=None) -> None:
        """Draw a new angle offset for the given environments (all if None) and forget their last frame."""
        ids = slice(None) if env_ids is None else env_ids
        offset_range = self.cfg.params["angle_offset_range"]
        self._angle_offset[ids] = sample_uniform(*offset_range, (self.num_envs,), self._angle_offset.device)[ids]
        self._frames_since[ids] = 0
        self._lost_left[ids] = 0
        self._frame = -1

    def __call__(
        self,
        env: ManagerBasedRLEnv,
        asset_cfg: SceneEntityCfg,
        encoder_speed_noise_std: float,
        angle_offset_range: tuple[float, float],
        angle_noise_std: float,
        frame_loss_prob: float,
        frame_loss_max_frames: int,
        report_lost_frames: bool,
    ) -> torch.Tensor:
        """Compute the measurement.

        Args:
            env: The environment.
            asset_cfg: The robot with the disk joint first and the rod joint second.
            encoder_speed_noise_std: Standard deviation of the noise of the disk speed [rad/s].
            angle_offset_range: Range of the fixed offset of the rod angle [rad]. Used in :meth:`reset`.
            angle_noise_std: Standard deviation of the noise of the rod angle [rad].
            frame_loss_prob: Chance per frame that the camera starts to lose the rod.
            frame_loss_max_frames: A loss lasts 1 to this many frames, each length equally likely.
            report_lost_frames: Whether ``rod_seen`` reports the lost frames. If False it is always 1.

        Returns:
            ``[sin(alpha), cos(alpha), alpha_dot, sin(beta), cos(beta), beta_dot, rod_seen]`` as
            measured, shape ``(num_envs, 7)``. ``rod_seen`` is 1 if the rod was found in this frame.
        """
        frame = getattr(env, "common_step_counter", 0)
        if frame == self._frame:
            return self._measurement.clone()
        asset: Articulation = env.scene[asset_cfg.name]
        alpha, beta = asset.data.joint_pos.torch[:, asset_cfg.joint_ids].unbind(dim=1)
        alpha_dot, true_beta_dot = asset.data.joint_vel.torch[:, asset_cfg.joint_ids].unbind(dim=1)
        alpha_dot = alpha_dot + encoder_speed_noise_std * torch.randn_like(alpha_dot)
        beta = beta + self._angle_offset + angle_noise_std * torch.randn_like(beta)

        first = self._frames_since == 0  # the first frame of an episode is never lost
        starts = (torch.rand_like(beta) < frame_loss_prob) & (self._lost_left == 0) & ~first
        lengths = torch.randint_like(self._lost_left, 1, frame_loss_max_frames + 1)
        self._lost_left = torch.where(starts, lengths, self._lost_left)
        lost = self._lost_left > 0
        self._lost_left = torch.clamp(self._lost_left - 1, min=0)
        # the first frame has no frame before it: use the true speed there
        last = torch.where(first, beta - true_beta_dot * env.step_dt, self._last_angle)
        frames = torch.clamp(self._frames_since, min=1.0)
        beta_dot = wrap_to_pi(beta - last) / (frames * env.step_dt)
        rod = torch.stack([torch.sin(beta), torch.cos(beta), beta_dot], dim=1)
        self._rod = torch.where(lost.unsqueeze(1), self._rod, rod)
        self._last_angle = torch.where(lost, self._last_angle, beta)
        self._frames_since = torch.where(lost, self._frames_since + 1, torch.ones_like(self._frames_since))

        self._frame = frame
        disk = torch.stack([torch.sin(alpha), torch.cos(alpha), alpha_dot], dim=1)
        rod_seen = (~lost).float() if report_lost_frames else torch.ones_like(beta)
        self._measurement = torch.cat([disk, self._rod, rod_seen.unsqueeze(1)], dim=1)
        return self._measurement.clone()
