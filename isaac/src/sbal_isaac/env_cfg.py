# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""The balancing task: scene, actions, observations, resets, rewards and terminations.

Angles follow documentation/dynamics.md: alpha is the disk angle, beta the rod
angle relative to the disk, upright is alpha = beta = 0.
"""

import math

import isaaclab.sim as sim_utils
from isaaclab.assets import ArticulationCfg, AssetBaseCfg
from isaaclab.envs import ManagerBasedRLEnvCfg, mdp
from isaaclab.managers import EventTermCfg as EventTerm
from isaaclab.managers import ObservationGroupCfg as ObsGroup
from isaaclab.managers import ObservationTermCfg as ObsTerm
from isaaclab.managers import RewardTermCfg as RewTerm
from isaaclab.managers import SceneEntityCfg
from isaaclab.managers import TerminationTermCfg as DoneTerm
from isaaclab.scene import InteractiveSceneCfg
from isaaclab.utils import configclass
from isaaclab.visualizers import VisualizerCfg
from isaaclab_newton.physics import MJWarpSolverCfg, NewtonCfg

from .mdp import joint_pos_sin_cos, tilted_beyond, upright
from .robot_cfg import DISK_JOINT, DISK_ROD_CFG, ROD_JOINT, SYSTEM_CONFIG

TORQUE_MAX: float = SYSTEM_CONFIG["disk"]["torque_max"]
"""Largest motor torque [Nm]."""

# Which joints a term looks at. Joint order is always [disk, rod] = [alpha, beta].
DISK = SceneEntityCfg("robot", joint_names=[DISK_JOINT], preserve_order=True)
ROD = SceneEntityCfg("robot", joint_names=[ROD_JOINT], preserve_order=True)
BOTH = SceneEntityCfg("robot", joint_names=[DISK_JOINT, ROD_JOINT], preserve_order=True)


@configclass
class DiskRodSceneCfg(InteractiveSceneCfg):
    """What is in the world: the robot and a light."""

    robot: ArticulationCfg = DISK_ROD_CFG.replace(prim_path="{ENV_REGEX_NS}/Robot")
    light = AssetBaseCfg(
        prim_path="/World/DomeLight",
        spawn=sim_utils.DomeLightCfg(color=(0.9, 0.9, 0.9), intensity=500.0),
    )


@configclass
class ActionsCfg:
    """What the policy controls: the motor torque on the disk."""

    # policy output 1.0 means TORQUE_MAX; anything beyond is cut off
    motor_torque = mdp.JointEffortActionCfg(
        asset_name="robot",
        joint_names=[DISK_JOINT],
        scale=TORQUE_MAX,
        clip={DISK_JOINT: (-TORQUE_MAX, TORQUE_MAX)},
    )


@configclass
class ObservationsCfg:
    """What the policy sees."""

    @configclass
    class PolicyCfg(ObsGroup):
        """Six numbers, in this order."""

        # [sin(alpha), sin(beta), cos(alpha), cos(beta)]
        angles = ObsTerm(func=joint_pos_sin_cos, params={"asset_cfg": BOTH})
        # [alpha_dot, beta_dot] in rad/s
        velocities = ObsTerm(func=mdp.joint_vel, params={"asset_cfg": BOTH})

        def __post_init__(self) -> None:
            self.enable_corruption = False  # no observation noise yet
            self.concatenate_terms = True

    policy: PolicyCfg = PolicyCfg()


@configclass
class EventCfg:
    """What happens at reset: start near upright, with a random push."""

    reset_disk = EventTerm(
        func=mdp.reset_joints_by_offset,
        mode="reset",
        params={"asset_cfg": DISK, "position_range": (-0.3, 0.3), "velocity_range": (-0.5, 0.5)},
    )
    reset_rod = EventTerm(
        func=mdp.reset_joints_by_offset,
        mode="reset",
        params={"asset_cfg": ROD, "position_range": (-0.3, 0.3), "velocity_range": (-0.5, 0.5)},
    )


@configclass
class RewardsCfg:
    """What is good and what is bad. The weight sets how much each term counts."""

    # rod points up in the world: alpha + beta = 0
    rod_upright = RewTerm(func=upright, weight=1.0, params={"asset_cfg": BOTH})
    # hinge on top of the disk: alpha = 0. Only there the motor needs no torque to hold.
    hinge_on_top = RewTerm(func=upright, weight=0.3, params={"asset_cfg": DISK})
    # use little torque (the term sees the policy output, so 1.0 = TORQUE_MAX)
    torque = RewTerm(func=mdp.action_l2, weight=-0.05)
    # do not spin the disk fast
    disk_speed = RewTerm(func=mdp.joint_vel_l2, weight=-0.001, params={"asset_cfg": DISK})
    # the rod fell
    fallen = RewTerm(func=mdp.is_terminated, weight=-2.0)


@configclass
class TerminationsCfg:
    """When an episode ends."""

    time_out = DoneTerm(func=mdp.time_out, time_out=True)
    # the rod is below horizontal
    rod_fallen = DoneTerm(func=tilted_beyond, params={"max_angle": 0.5 * math.pi, "asset_cfg": BOTH})


@configclass
class DiskRodEnvCfg(ManagerBasedRLEnvCfg):
    """Everything together, plus timing and physics."""

    scene: DiskRodSceneCfg = DiskRodSceneCfg(num_envs=4096, env_spacing=1.0)
    observations: ObservationsCfg = ObservationsCfg()
    actions: ActionsCfg = ActionsCfg()
    events: EventCfg = EventCfg()
    rewards: RewardsCfg = RewardsCfg()
    terminations: TerminationsCfg = TerminationsCfg()

    def __post_init__(self) -> None:
        """Set timing, physics and the viewer camera."""
        self.sim.dt = 0.001  # physics step [s]
        self.decimation = 10  # the policy acts every 10 physics steps = 100 Hz
        self.episode_length_s = 10.0
        self.sim.render_interval = self.decimation
        # Newton with the MJWarp solver. The limits are small because nothing collides.
        self.sim.physics = NewtonCfg(solver_cfg=MJWarpSolverCfg(njmax=5, nconmax=3), num_substeps=1)
        # look at the disk from the front (+X), as in the system figure
        self.sim.default_visualizer_cfg = VisualizerCfg(eye=(1.5, 0.0, 0.5), lookat=(0.0, 0.0, 0.5))
