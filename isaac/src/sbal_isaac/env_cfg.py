# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""The swing-up and balancing task: scene, actions, observations, resets, rewards and terminations.

Angles follow documentation/dynamics.md: alpha is the disk angle, beta the rod
angle relative to the disk, theta = alpha + beta the rod angle in the world.
Upright is alpha = beta = 0. An episode starts at any angle, also hanging down, and only
ends when its time is over: the policy has to swing the rod up and then keep it there.

All randomization ranges are in one block right below the imports.
"""

import math

import isaaclab.sim as sim_utils
from isaaclab.assets import ArticulationCfg, AssetBaseCfg
from isaaclab.envs import ManagerBasedRLEnvCfg, mdp
from isaaclab.managers import CurriculumTermCfg as CurrTerm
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

from .mdp import (
    MotorTorqueActionCfg,
    adapt_sensor_noise,
    fell_after_standing,
    friction_factor,
    joint_pos_sin_cos,
    last_motor_command,
    pendulum_energy,
    reset_some_to_hanging,
    standing,
    standing_centered,
    strobe_measurement,
    upright,
)
from .robot_cfg import DISK_JOINT, DISK_ROD_CFG, ROD_JOINT, SYSTEM_CONFIG

TORQUE_MAX: float = SYSTEM_CONFIG["disk"]["torque_max"]
"""Largest motor torque [Nm]."""

# ----------------------------------------------------------------------------
# Letting a standing rod fall ends the episode and costs a penalty.
# To switch it off, set FALL_PENALTY to 0 and FALLEN_ANGLE to math.pi (never reached).
# ----------------------------------------------------------------------------
STANDS_ANGLE = math.radians(10)  # the rod is up within this angle from upright
STANDS_TIME = 0.5  # [s] the rod must stay up this long to count as standing
FALLEN_ANGLE = math.radians(45)  # a rod that stood has fallen beyond this angle
FALL_PENALTY = 5.0  # subtracted once when a standing rod falls

# ----------------------------------------------------------------------------
# Safety cut-off: a joint faster than this ends the episode, as a real rig would switch off.
# A trained swing-up stays below 25 rad/s. Far above the limit (some 200 rad/s) the simulation
# becomes unstable with its 1 ms step, and a single robot with infinite speeds stops the training.
# ----------------------------------------------------------------------------
SPEED_MAX = 100.0  # [rad/s], about 950 turns per minute

# ----------------------------------------------------------------------------
# Memory of the policy: it sees this many control steps at once, the newest last.
# From how the speeds answered the last motor commands it can tell the friction of its robot.
# 1 means no memory. A checkpoint only fits the value it was trained with.
# ----------------------------------------------------------------------------
OBSERVATION_HISTORY = 5  # control steps, 0.05 s at 100 Hz

# ----------------------------------------------------------------------------
# Randomization: change the ranges here. Everything is switched on; the comment on each
# line says how to switch it off.
# "x" ranges multiply the value from the system config; (1.0, 1.0) means exact.
# ----------------------------------------------------------------------------
# Physics, drawn once per environment when the simulation starts
ROD_MASS_RANGE = (0.8, 1.2)  # x; (1.0, 1.0) switches it off. The rod's inertia follows its mass.
DISK_MASS_RANGE = (0.8, 1.2)  # x; (1.0, 1.0) switches it off. The disk's inertia follows its mass.
FRICTION_RANGE = (0.3, 3.0)  # x; (1.0, 1.0) switches it off. Viscous and Coulomb friction of both bearings.
ROTOR_INERTIA_RANGE = (0.5, 2.0)  # x; (1.0, 1.0) switches it off
# Start state
HANGING_START_SHARE = 0.10  # share of episodes that start hanging at rest (alpha = pi, beta = 0), as the real rig rests
# Motor, drawn at every reset
TORQUE_GAIN_RANGE = (0.9, 1.1)  # x; (1.0, 1.0) switches it off. Real torque / commanded torque.
COGGING_RANGE = (0.5, 1.5)  # x; (0.0, 0.0) switches it off. Cogging torque amplitude.
# Disk encoder
ENCODER_SPEED_NOISE = 0.1  # [rad/s] standard deviation; 0.0 switches it off
# Camera measuring the rod angle beta
CAMERA_ANGLE_OFFSET_RANGE = (-0.02, 0.02)  # [rad] fixed per episode, about +-1 deg; (0.0, 0.0) switches it off
CAMERA_ANGLE_NOISE = 0.01  # [rad] standard deviation, about 0.6 deg; 0.0 switches it off
# Lost frames: with the first chance per frame the camera loses the rod, for 1 to MAX frames in a
# row (each length equally likely). 0.025 and 3 lose about 5 % of all frames. 0.0 switches it off.
CAMERA_FRAME_LOSS = 0.025
CAMERA_FRAME_LOSS_MAX_FRAMES = 3
CAMERA_REPORT_LOST_FRAMES = True  # the policy input rod_seen reports them; False keeps it at 1
# The encoder is read at the camera's strobe, so this delay applies to disk and rod alike.
CAMERA_DELAY_STEPS = (1, 2)  # in policy steps of 10 ms: 10 or 20 ms; (0, 0) switches it off
CAMERA_DELAY_HOLD = 1.0  # chance per step that the delay stays as it is; 1.0 keeps it for the whole episode
# The sensor disturbances (encoder and camera noise, camera offset, lost frames) grow while the policy copes:
# every SENSOR_NOISE_INTERVAL control steps their share of the full size goes up by
# SENSOR_NOISE_STEP if the finished episodes earned more than SENSOR_NOISE_GROW_ABOVE of the
# reward for an upright rod, and down if they earned less than SENSOR_NOISE_SHRINK_BELOW.
# A policy that only swings earns about 0.67, one that stands 0.9 or more.
SENSOR_NOISE_START_SHARE = 0.0  # 1.0 means full size from the start
SENSOR_NOISE_GROW_ABOVE = 0.85
SENSOR_NOISE_SHRINK_BELOW = 0.75
SENSOR_NOISE_STEP = 0.05
SENSOR_NOISE_INTERVAL = 1_600  # control steps = 100 iterations, so none to full takes 2000 iterations at best

# Which joints a term looks at. Joint order is always [disk, rod] = [alpha, beta].
DISK = SceneEntityCfg("robot", joint_names=[DISK_JOINT], preserve_order=True)
ROD = SceneEntityCfg("robot", joint_names=[ROD_JOINT], preserve_order=True)
BOTH = SceneEntityCfg("robot", joint_names=[DISK_JOINT, ROD_JOINT], preserve_order=True)
# Both joints plus the rod body, for terms that also need the rod's mass and inertia.
BOTH_AND_ROD_BODY = SceneEntityCfg(
    "robot", joint_names=[DISK_JOINT, ROD_JOINT], body_names=["rod"], preserve_order=True
)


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

    # policy output 1.0 means TORQUE_MAX; anything beyond is cut off.
    # The motor then adds its gain error and cogging torque.
    motor_torque = MotorTorqueActionCfg(
        asset_name="robot",
        joint_names=[DISK_JOINT],
        scale=TORQUE_MAX,
        clip={DISK_JOINT: (-TORQUE_MAX, TORQUE_MAX)},
        gain_range=TORQUE_GAIN_RANGE,
        cogging_amplitude_range=tuple(x * SYSTEM_CONFIG["disk"]["cogging_torque"] for x in COGGING_RANGE),
        cogging_periods=SYSTEM_CONFIG["disk"]["cogging_periods"],
    )


@configclass
class ObservationsCfg:
    """What the policy sees: only what the real sensors deliver."""

    @configclass
    class PolicyCfg(ObsGroup):
        """Eight numbers per control step, in this order, for the last OBSERVATION_HISTORY steps."""

        # encoder and camera, both taken at the camera's strobe and both delayed by the same time:
        # [sin(alpha), cos(alpha), alpha_dot, sin(beta), cos(beta), beta_dot, rod_seen]. beta_dot is
        # the difference of two measured angles, so it carries sqrt(2) * angle noise / 0.01 s.
        # rod_seen is 0 when the camera lost the rod in that frame and the rod values are repeated.
        sensors = ObsTerm(
            func=strobe_measurement,
            params={
                "asset_cfg": BOTH,
                "encoder_speed_noise_std": ENCODER_SPEED_NOISE,
                "angle_offset_range": CAMERA_ANGLE_OFFSET_RANGE,
                "angle_noise_std": CAMERA_ANGLE_NOISE,
                "frame_loss_prob": CAMERA_FRAME_LOSS,
                "frame_loss_max_frames": CAMERA_FRAME_LOSS_MAX_FRAMES,
                "report_lost_frames": CAMERA_REPORT_LOST_FRAMES,
            },
            delay_min_lag=CAMERA_DELAY_STEPS[0],
            delay_max_lag=CAMERA_DELAY_STEPS[1],
            delay_hold_prob=CAMERA_DELAY_HOLD,
        )
        # the motor command of the step before, limited as the motor gets it (1.0 = TORQUE_MAX)
        last_command = ObsTerm(
            func=last_motor_command, params={"action_name": "motor_torque", "torque_max": TORQUE_MAX}
        )

        def __post_init__(self) -> None:
            self.enable_corruption = True  # switch the noise on
            self.concatenate_terms = True
            self.history_length = OBSERVATION_HISTORY
            self.history_order = "time"  # step by step, oldest first, each step in the order above

    @configclass
    class CriticCfg(ObsGroup):
        """What the critic sees: the true state and the friction, without noise, offset or delay.

        The critic only judges states during the training and is not needed on the real rig,
        so it may use what only the simulation knows.
        """

        # [sin(alpha), sin(beta), cos(alpha), cos(beta)]
        angles = ObsTerm(func=joint_pos_sin_cos, params={"asset_cfg": BOTH})
        # [alpha_dot, beta_dot] in rad/s
        speeds = ObsTerm(func=mdp.joint_vel, params={"asset_cfg": BOTH})
        last_command = ObsTerm(
            func=last_motor_command, params={"action_name": "motor_torque", "torque_max": TORQUE_MAX}
        )
        # log of the dry friction of [disk, rod bearing] relative to the system config
        friction = ObsTerm(
            func=friction_factor,
            params={
                "asset_cfg": BOTH,
                "nominal": (
                    SYSTEM_CONFIG["disk"]["friction_coulomb_alpha"],
                    SYSTEM_CONFIG["rod"]["friction_coulomb_beta"],
                ),
            },
        )

        def __post_init__(self) -> None:
            self.enable_corruption = False
            self.concatenate_terms = True

    policy: PolicyCfg = PolicyCfg()
    critic: CriticCfg = CriticCfg()


@configclass
class EventCfg:
    """What is drawn at random: the physics at start, the start state at every reset."""

    rod_mass = EventTerm(
        func=mdp.randomize_rigid_body_mass,
        mode="startup",
        params={
            "asset_cfg": SceneEntityCfg("robot", body_names="rod"),
            "mass_distribution_params": ROD_MASS_RANGE,
            "operation": "scale",
            "recompute_inertia": True,
        },
    )
    disk_mass = EventTerm(
        func=mdp.randomize_rigid_body_mass,
        mode="startup",
        params={
            "asset_cfg": SceneEntityCfg("robot", body_names="disk"),
            "mass_distribution_params": DISK_MASS_RANGE,
            "operation": "scale",
            "recompute_inertia": True,
        },
    )
    # log_uniform: a factor of 3 up is as likely as a factor of 3 down
    friction = EventTerm(
        func=mdp.randomize_joint_parameters,
        mode="startup",
        params={
            "asset_cfg": BOTH,
            "friction_distribution_params": FRICTION_RANGE,
            "operation": "scale",
            "distribution": "log_uniform",
        },
    )
    rotor_inertia = EventTerm(
        func=mdp.randomize_joint_parameters,
        mode="startup",
        params={
            "asset_cfg": DISK,
            "armature_distribution_params": ROTOR_INERTIA_RANGE,
            "operation": "scale",
            "distribution": "log_uniform",
        },
    )

    # start anywhere on the full circle, with a random push: some starts are near upright
    # (learn to balance), most are not (learn to swing up).
    # To train balancing only, use (-0.3, 0.3) for both and switch on a "fallen" termination.
    reset_disk = EventTerm(
        func=mdp.reset_joints_by_offset,
        mode="reset",
        params={"asset_cfg": DISK, "position_range": (-math.pi, math.pi), "velocity_range": (-0.5, 0.5)},
    )
    reset_rod = EventTerm(
        func=mdp.reset_joints_by_offset,
        mode="reset",
        params={"asset_cfg": ROD, "position_range": (-math.pi, math.pi), "velocity_range": (-0.5, 0.5)},
    )
    # ... but a share of the episodes starts exactly where the real rig rests. Must come last.
    reset_hanging = EventTerm(
        func=reset_some_to_hanging, mode="reset", params={"share": HANGING_START_SHARE, "asset_cfg": BOTH}
    )


@configclass
class RewardsCfg:
    """What is good and what is bad. The weight sets how much each term counts."""

    # rod points up in the world: alpha + beta = 0
    rod_upright = RewTerm(func=upright, weight=1.0, params={"asset_cfg": BOTH})
    # rod stands: upright in the world within about 5 deg and nearly at rest, whatever the disk angle
    # (speed_scale 0.5: at 0.5 rad/s the reward is down to about a third. With 0.2 the sensor noise,
    # which shakes the rod at about 1 rad/s, left no slope towards a calmer rod.)
    rod_standing = RewTerm(
        func=standing, weight=0.5, params={"angle_scale": math.radians(5), "speed_scale": 0.5, "asset_cfg": BOTH}
    )
    # rod stands AND the hinge is on top of the disk, within about 15 deg. Without this the rod
    # often stands with the disk turned to the side: hinge_on_top is nearly flat around alpha = 0.
    rod_standing_centered = RewTerm(
        func=standing_centered,
        weight=0.5,
        params={
            "angle_scale": math.radians(5),
            "speed_scale": 0.5,
            "disk_angle_scale": math.radians(15),
            "asset_cfg": BOTH,
        },
    )
    # rod has the energy of standing upright at rest: 0 hanging, 1 when the swing is high enough
    # to reach the top. Unlike rod_upright it does not drop while the rod swings back through the bottom.
    rod_energy = RewTerm(func=pendulum_energy, weight=0.5, params={"asset_cfg": BOTH_AND_ROD_BODY})
    # hinge on top of the disk: alpha = 0. Only there the motor needs no torque to hold.
    hinge_on_top = RewTerm(func=upright, weight=0.3, params={"asset_cfg": DISK})
    # use little torque (the term sees the policy output, so 1.0 = TORQUE_MAX)
    torque = RewTerm(func=mdp.action_l2, weight=-0.05)
    # change the torque smoothly: squared difference of two successive policy outputs. Sensor noise
    # that passes through the policy to the motor costs here.
    torque_change = RewTerm(func=mdp.action_rate_l2, weight=-0.1)
    # do not spin the disk fast
    disk_speed = RewTerm(func=mdp.joint_vel_l2, weight=-0.002, params={"asset_cfg": DISK})
    # do not swing the rod fast
    rod_speed = RewTerm(func=mdp.joint_vel_l2, weight=-0.001, params={"asset_cfg": ROD})
    # a rod that stood must not fall: once, when the episode ends by "rod_fell" (the same is
    # subtracted when it ends by "too_fast"). Unlike the other
    # terms this one is not multiplied by the step time, so the weight is the whole penalty.
    # Standing earns up to 2.8 per second, so 5 is worth about 2 s of standing.
    rod_fell = RewTerm(func=mdp.terminated_penalty, weight=-FALL_PENALTY)


@configclass
class TerminationsCfg:
    """When an episode ends: its time is over, a rod that already stood falls, or a joint turns too fast.

    A hanging rod is a start, not a failure: before the rod has stood, nothing ends the episode.
    """

    time_out = DoneTerm(func=mdp.time_out, time_out=True)
    # the rod stood (within STANDS_ANGLE for STANDS_TIME) and is now further than FALLEN_ANGLE from upright
    rod_fell = DoneTerm(
        func=fell_after_standing,
        params={"up_angle": STANDS_ANGLE, "up_time": STANDS_TIME, "fall_angle": FALLEN_ANGLE, "asset_cfg": BOTH},
    )
    # the disk or the rod bearing turns faster than SPEED_MAX
    too_fast = DoneTerm(func=mdp.joint_vel_out_of_manual_limit, params={"max_velocity": SPEED_MAX, "asset_cfg": BOTH})


@configclass
class CurriculumCfg:
    """What gets harder during the training."""

    sensor_noise = CurrTerm(
        func=adapt_sensor_noise,
        params={
            "reward_term": "rod_upright",
            "grow_above": SENSOR_NOISE_GROW_ABOVE,
            "shrink_below": SENSOR_NOISE_SHRINK_BELOW,
            "step": SENSOR_NOISE_STEP,
            "interval_steps": SENSOR_NOISE_INTERVAL,
            "start_share": SENSOR_NOISE_START_SHARE,
        },
    )


@configclass
class DiskRodEnvCfg(ManagerBasedRLEnvCfg):
    """Everything together, plus timing and physics."""

    scene: DiskRodSceneCfg = DiskRodSceneCfg(num_envs=4096, env_spacing=1.0)
    observations: ObservationsCfg = ObservationsCfg()
    actions: ActionsCfg = ActionsCfg()
    events: EventCfg = EventCfg()
    rewards: RewardsCfg = RewardsCfg()
    terminations: TerminationsCfg = TerminationsCfg()
    curriculum: CurriculumCfg = CurriculumCfg()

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
