"""Test that the Isaac Lab model moves like the equations of motion.

The home-made simulation in ``../src`` is the independent reference: it solves
the equations derived in ``documentation/dynamics.md``. Both simulate the same
passive swing; the angles must agree.
"""

import copy
import math

import isaaclab.sim as sim_utils
import numpy as np
from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
from isaaclab.sim import build_simulation_context
from isaaclab.utils import configclass
from isaaclab_newton.physics import MJWarpSolverCfg, NewtonCfg
from sir_balance_a_lot.sim import DiskRod

from sbal_isaac.robot_cfg import DISK_JOINT, DISK_ROD_CFG, ROD_JOINT, SYSTEM_CONFIG

DT = 0.001  # [s]
DURATION = 2.0  # [s]
# Hinge at the bottom, rod hanging and pushed 0.4 rad aside: a regular swing.
# (The upright pose is chaotic, so tiny differences would grow and hide real errors.)
INITIAL_STATE = [math.pi, 0.0, 0.4, 0.0]  # [alpha, alpha_dot, beta, beta_dot]
# Friction large enough to shape the motion, so the test also checks the friction model.
FRICTION_ALPHA = 0.002  # [Nms/rad]
FRICTION_BETA = 0.0005  # [Nms/rad]
TOLERANCE = 0.005  # [rad]


def simulate_reference(num_steps: int) -> np.ndarray:
    """Integrate the equations of motion with RK4.

    Args:
        num_steps: Number of time steps of length ``DT``.

    Returns:
        Angles ``[alpha, beta]`` after each step, shape ``(num_steps, 2)``.
    """
    config = copy.deepcopy(SYSTEM_CONFIG)
    config["disk"]["friction_alpha"] = FRICTION_ALPHA
    config["rod"]["friction_beta"] = FRICTION_BETA
    system = DiskRod(config)
    no_torque = np.zeros(2)

    state = np.array(INITIAL_STATE)
    angles = []
    for _ in range(num_steps):
        k1 = system.compute_derivatives(state, no_torque)
        k2 = system.compute_derivatives(state + 0.5 * DT * k1, no_torque)
        k3 = system.compute_derivatives(state + 0.5 * DT * k2, no_torque)
        k4 = system.compute_derivatives(state + DT * k3, no_torque)
        state = state + DT / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        angles.append([state[0], state[2]])
    return np.array(angles)


def simulate_isaac(num_steps: int) -> np.ndarray:
    """Simulate the same swing in Isaac Lab with Newton.

    Args:
        num_steps: Number of time steps of length ``DT``.

    Returns:
        Angles ``[alpha, beta]`` after each step, shape ``(num_steps, 2)``.
    """
    robot_cfg = DISK_ROD_CFG.replace(prim_path="{ENV_REGEX_NS}/Robot")
    robot_cfg.actuators["motor"].viscous_friction = FRICTION_ALPHA
    robot_cfg.actuators["bearing"].viscous_friction = FRICTION_BETA

    @configclass
    class SceneCfg(InteractiveSceneCfg):
        robot = robot_cfg

    sim_cfg = sim_utils.SimulationCfg(dt=DT, physics=NewtonCfg(solver_cfg=MJWarpSolverCfg(njmax=5, nconmax=3)))
    with build_simulation_context(sim_cfg=sim_cfg, device="cpu") as sim:
        robot = InteractiveScene(SceneCfg(num_envs=1, env_spacing=1.0))["robot"]
        sim.reset()
        disk, rod = robot.joint_names.index(DISK_JOINT), robot.joint_names.index(ROD_JOINT)

        joint_pos = robot.data.default_joint_pos.torch.clone()
        joint_vel = robot.data.default_joint_vel.torch.clone()
        joint_pos[0, disk], joint_vel[0, disk] = INITIAL_STATE[0], INITIAL_STATE[1]
        joint_pos[0, rod], joint_vel[0, rod] = INITIAL_STATE[2], INITIAL_STATE[3]
        robot.write_joint_position_to_sim_index(position=joint_pos)
        robot.write_joint_velocity_to_sim_index(velocity=joint_vel)
        robot.reset()

        angles = []
        for _ in range(num_steps):
            sim.step()
            robot.update(DT)
            joint_pos = robot.data.joint_pos.torch[0]
            angles.append([joint_pos[disk].item(), joint_pos[rod].item()])
    return np.array(angles)


def test_passive_swing_matches_equations_of_motion() -> None:
    """Newton and the equations of motion must give the same angles over the whole swing."""
    num_steps = round(DURATION / DT)
    reference = simulate_reference(num_steps)
    isaac = simulate_isaac(num_steps)

    # the swing must be a real motion, not a system at rest
    assert np.ptp(reference[:, 1]) > 0.5
    max_error = np.abs(isaac - reference).max(axis=0)
    assert max_error.max() < TOLERANCE, f"max error [alpha, beta] = {max_error} rad"
