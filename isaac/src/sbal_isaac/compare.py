"""Compare the Isaac Lab (Newton) model with the home-made equations of motion.

Both simulate the same passive motion: no motor torque, only gravity and
friction. Run inside ``isaac/`` to write an animation of both side by side::

    uv run python -m sbal_isaac.compare                 # rod swings below the disk
    uv run python -m sbal_isaac.compare --start fall    # rod falls from near upright
    uv run python -m sbal_isaac.compare --start tilt --friction 0.003 0.001 --speed 0.5
"""

from __future__ import annotations

import argparse
import copy
import math
from pathlib import Path

import numpy as np

from .robot_cfg import DISK_JOINT, DISK_ROD_CFG, ROD_JOINT, SYSTEM_CONFIG

# Start states [alpha, alpha_dot, beta, beta_dot]
START_STATES = {
    "swing": [math.pi, 0.0, 0.4, 0.0],  # hinge at the bottom, rod hanging and pushed aside: regular
    "fall": [0.3, 0.0, 0.5, 0.0],  # near upright: chaotic, the two drift apart after about 1 s
    "tilt": [math.radians(25), 0.0, math.radians(-10), 0.0],  # alpha = 25 deg, beta = -10 deg, at rest
}


def simulate_reference(
    initial_state: list[float], duration: float, dt: float, friction_alpha: float, friction_beta: float
) -> np.ndarray:
    """Integrate the equations of motion of ``documentation/dynamics.md`` with RK4.

    Args:
        initial_state: Start state ``[alpha, alpha_dot, beta, beta_dot]``.
        duration: Simulated time [s].
        dt: Time step [s].
        friction_alpha: Viscous friction of the disk bearing [Nms/rad].
        friction_beta: Viscous friction of the rod bearing [Nms/rad].

    Returns:
        Angles ``[alpha, beta]`` after each step, shape ``(steps, 2)``.
    """
    from sir_balance_a_lot.sim import DiskRod  # the home-made simulation in ../src

    config = copy.deepcopy(SYSTEM_CONFIG)
    config["disk"]["friction_alpha"] = friction_alpha
    config["rod"]["friction_beta"] = friction_beta
    system = DiskRod(config)
    no_torque = np.zeros(2)

    state = np.array(initial_state, dtype=float)
    angles = []
    for _ in range(round(duration / dt)):
        k1 = system.compute_derivatives(state, no_torque)
        k2 = system.compute_derivatives(state + 0.5 * dt * k1, no_torque)
        k3 = system.compute_derivatives(state + 0.5 * dt * k2, no_torque)
        k4 = system.compute_derivatives(state + dt * k3, no_torque)
        state = state + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        angles.append([state[0], state[2]])
    return np.array(angles)


def simulate_isaac(
    initial_state: list[float], duration: float, dt: float, friction_alpha: float, friction_beta: float
) -> np.ndarray:
    """Simulate the same motion in Isaac Lab with Newton.

    Args:
        initial_state: Start state ``[alpha, alpha_dot, beta, beta_dot]``.
        duration: Simulated time [s].
        dt: Time step [s].
        friction_alpha: Viscous friction of the disk bearing [Nms/rad].
        friction_beta: Viscous friction of the rod bearing [Nms/rad].

    Returns:
        Angles ``[alpha, beta]`` after each step, shape ``(steps, 2)``.
    """
    import isaaclab.sim as sim_utils
    from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
    from isaaclab.sim import build_simulation_context
    from isaaclab.utils import configclass
    from isaaclab_newton.physics import MJWarpSolverCfg, NewtonCfg

    robot_cfg = DISK_ROD_CFG.replace(prim_path="{ENV_REGEX_NS}/Robot")
    # the equations of motion only know viscous friction: switch off everything else
    robot_cfg.actuators["motor"].viscous_friction = friction_alpha
    robot_cfg.actuators["bearing"].viscous_friction = friction_beta
    robot_cfg.actuators["motor"].friction = robot_cfg.actuators["bearing"].friction = 0.0
    robot_cfg.actuators["motor"].armature = 0.0

    @configclass
    class SceneCfg(InteractiveSceneCfg):
        robot = robot_cfg

    sim_cfg = sim_utils.SimulationCfg(dt=dt, physics=NewtonCfg(solver_cfg=MJWarpSolverCfg(njmax=5, nconmax=3)))
    with build_simulation_context(sim_cfg=sim_cfg, device="cpu") as sim:
        robot = InteractiveScene(SceneCfg(num_envs=1, env_spacing=1.0))["robot"]
        sim.reset()
        disk, rod = robot.joint_names.index(DISK_JOINT), robot.joint_names.index(ROD_JOINT)

        joint_pos = robot.data.default_joint_pos.torch.clone()
        joint_vel = robot.data.default_joint_vel.torch.clone()
        joint_pos[0, disk], joint_vel[0, disk] = initial_state[0], initial_state[1]
        joint_pos[0, rod], joint_vel[0, rod] = initial_state[2], initial_state[3]
        robot.write_joint_position_to_sim_index(position=joint_pos)
        robot.write_joint_velocity_to_sim_index(velocity=joint_vel)
        robot.reset()

        angles = []
        for _ in range(round(duration / dt)):
            sim.step()
            robot.update(dt)
            joint_pos = robot.data.joint_pos.torch[0]
            angles.append([joint_pos[disk].item(), joint_pos[rod].item()])
    return np.array(angles)


def animate(reference: np.ndarray, isaac: np.ndarray, dt: float, output: Path, speed: float = 1.0) -> None:
    """Write an animation with both simulations side by side and their difference.

    Args:
        reference: Angles ``[alpha, beta]`` of the equations of motion, shape ``(steps, 2)``.
        isaac: Angles ``[alpha, beta]`` of Isaac Lab, shape ``(steps, 2)``.
        dt: Time step of both [s].
        output: File to write (``.gif``).
        speed: Playback speed; 1.0 is real time, 0.5 is half speed.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    fps = 25
    radius, r = SYSTEM_CONFIG["disk"]["radius"], SYSTEM_CONFIG["disk"]["position_joint"]
    length = SYSTEM_CONFIG["rod"]["length"]
    time = dt * np.arange(1, len(reference) + 1)
    # wrap the difference to (-pi, pi]: a full turn apart is the same pose
    error = np.degrees(np.arctan2(np.sin(isaac - reference), np.cos(isaac - reference)))

    def points(angles: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return hinge and rod tip in the figure plane (x right, y up), as in dynamics.md."""
        alpha, theta = angles[0], angles[0] + angles[1]
        hinge = r * np.array([-np.sin(alpha), np.cos(alpha)])
        return hinge, hinge + length * np.array([-np.sin(theta), np.cos(theta)])

    fig = plt.figure(figsize=(13, 6))
    grid = fig.add_gridspec(2, 3, width_ratios=[1, 1, 1.4])
    drawings = []
    for column, (title, color) in enumerate(
        [("Equations of motion", "tab:blue"), ("Isaac Lab (Newton)", "tab:orange")]
    ):
        ax = fig.add_subplot(grid[:, column])
        limit = 1.15 * (r + length)
        ax.set(xlim=(-limit, limit), ylim=(-limit, limit), aspect="equal", title=title, xticks=[], yticks=[])
        ax.add_patch(plt.Circle((0, 0), radius, facecolor="0.85", edgecolor="0.4"))
        (spoke,) = ax.plot([], [], color="0.4", linewidth=1)
        (rod,) = ax.plot([], [], color=color, linewidth=5, solid_capstyle="round")
        (ghost,) = ax.plot([], [], color="0.3", linewidth=1, linestyle="--")  # the other simulation
        drawings.append((spoke, rod, ghost))
    drawings[0][0].axes.set_xlabel("dashed: the other simulation")

    ax_angle = fig.add_subplot(grid[0, 2])
    ax_angle.plot(time, np.degrees(reference[:, 0] + reference[:, 1]), color="tab:blue", label="equations of motion")
    ax_angle.plot(time, np.degrees(isaac[:, 0] + isaac[:, 1]), color="tab:orange", linestyle="--", label="Isaac Lab")
    ax_angle.set(ylabel="rod angle alpha + beta [deg]", title="Rod angle in the world")
    ax_angle.legend(loc="best", fontsize=8)
    ax_error = fig.add_subplot(grid[1, 2], sharex=ax_angle)
    ax_error.plot(time, error[:, 0], color="tab:green", label="alpha")
    ax_error.plot(time, error[:, 1], color="tab:red", label="beta")
    ax_error.set(xlabel="time [s]", ylabel="Isaac Lab - equations [deg]", title="Difference")
    ax_error.legend(loc="best", fontsize=8)
    cursors = [ax.axvline(0, color="0.3", linewidth=1) for ax in (ax_angle, ax_error)]
    fig.tight_layout()

    def draw(frame: int) -> None:
        step = min(round(frame / fps * speed / dt), len(reference) - 1)
        poses = [points(reference[step]), points(isaac[step])]
        for (spoke, rod, ghost), (hinge, tip), (other_hinge, other_tip) in zip(drawings, poses, poses[::-1]):
            spoke.set_data([0, hinge[0]], [0, hinge[1]])
            rod.set_data([hinge[0], tip[0]], [hinge[1], tip[1]])
            ghost.set_data([other_hinge[0], other_tip[0]], [other_hinge[1], other_tip[1]])
        for cursor in cursors:
            cursor.set_xdata([time[step], time[step]])

    output.parent.mkdir(parents=True, exist_ok=True)
    FuncAnimation(fig, draw, frames=int(time[-1] / speed * fps)).save(output, writer="pillow", fps=fps)
    plt.close(fig)


def main() -> None:
    """Run both simulations and write the animation."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", choices=list(START_STATES), default="swing", help="Start state.")
    parser.add_argument("--duration", type=float, default=3.0, help="Simulated time [s].")
    parser.add_argument("--dt", type=float, default=0.001, help="Time step [s].")
    parser.add_argument(
        "--friction",
        type=float,
        nargs=2,
        default=None,
        metavar=("ALPHA", "BETA"),
        help="Viscous friction of disk and rod bearing [Nms/rad]. Default: the system config.",
    )
    parser.add_argument("--speed", type=float, default=1.0, help="Playback speed of the animation; 1.0 is real time.")
    parser.add_argument("--output", type=Path, default=None, help="File to write. Default: outputs/compare_<start>.gif")
    args = parser.parse_args()

    friction = args.friction or (SYSTEM_CONFIG["disk"]["friction_alpha"], SYSTEM_CONFIG["rod"]["friction_beta"])
    reference = simulate_reference(START_STATES[args.start], args.duration, args.dt, *friction)
    isaac = simulate_isaac(START_STATES[args.start], args.duration, args.dt, *friction)

    output = args.output or Path("outputs") / f"compare_{args.start}.gif"
    animate(reference, isaac, args.dt, output, args.speed)
    print(f"Largest difference [alpha, beta]: {np.abs(isaac - reference).max(axis=0)} rad")
    print(f"Wrote {output.resolve()}")


if __name__ == "__main__":
    main()
