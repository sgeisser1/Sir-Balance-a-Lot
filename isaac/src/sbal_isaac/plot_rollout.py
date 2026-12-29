"""Plot how a trained policy balances, with and without dry friction in the joints.

Two copies of the robot start in the same state and run the same policy. The first has the
friction of the system config, as in training. The second has no dry (Coulomb) friction.
If the back-and-forth motion disappears in the second, dry friction causes it. Run inside
``isaac/``::

    SBAL_MODEL=test_rig uv run python -m sbal_isaac.plot_rollout
    SBAL_MODEL=test_rig uv run python -m sbal_isaac.plot_rollout --run logs/rsl_rl/disk_rod/<run> --start 10 -5

The policy is ``exported/policy.pt`` of the run. ``isaaclab play`` writes that file, so play
a run once before plotting it.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

LOG_DIR = Path("logs") / "rsl_rl" / "disk_rod"
LABELS = ("with dry friction (as trained)", "without dry friction")
COLORS = ("tab:blue", "tab:orange")


def rollout(policy_path: Path, start_deg: tuple[float, float], duration: float) -> dict[str, np.ndarray]:
    """Run the policy on two robots: one with and one without dry friction.

    Args:
        policy_path: TorchScript policy, ``exported/policy.pt`` of a training run.
        start_deg: Start angles ``(alpha, beta)`` of both robots [deg], at rest.
        duration: Simulated time [s]. Keep it below the episode length, or the robots are reset.

    Returns:
        Time [s] of shape ``(steps,)`` and, each of shape ``(steps, 2)`` with one column per robot:
        ``alpha`` and ``beta`` [rad], ``alpha_dot`` [rad/s] and the motor ``torque`` [Nm].
    """
    import gymnasium as gym
    import torch

    from . import env_cfg
    from .robot_cfg import DISK_JOINT, ROD_JOINT

    cfg = env_cfg.DiskRodEnvCfg()
    cfg.sim.device = "cpu"
    cfg.terminations.rod_fell = None  # a falling rod shall show in the plot, not restart the episode
    cfg.curriculum = None  # the sensors have their full disturbances from the first step
    cfg.sim.device = "cpu"
    env = gym.make("Sbal-Disk-Rod", cfg=cfg).unwrapped
    env.reset()
    robot = env.scene["robot"]
    disk, rod = robot.joint_names.index(DISK_JOINT), robot.joint_names.index(ROD_JOINT)

    # robot 1 loses its dry friction; the viscous friction stays
    robot.write_joint_friction_coefficient_to_sim_index(
        joint_friction_coeff=0.0, joint_dynamic_friction_coeff=0.0, env_ids=[1]
    )
    # both robots start in the same state, at rest
    joint_pos = torch.zeros_like(robot.data.joint_pos.torch)
    joint_pos[:, disk], joint_pos[:, rod] = math.radians(start_deg[0]), math.radians(start_deg[1])
    robot.write_joint_position_to_sim_index(position=joint_pos)
    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(joint_pos))
    env.observation_manager.reset()  # forget the pose before, so the history holds only this start
    observation = env.observation_manager.compute(update_history=True)["policy"]

    policy = torch.jit.load(str(policy_path), map_location=env.device)
    record: dict[str, list] = {"alpha": [], "beta": [], "alpha_dot": [], "torque": []}
    steps = round(duration / env.step_dt)
    with torch.inference_mode():
        for _ in range(steps):
            observation = env.step(policy(observation))[0]["policy"]
            data = robot.data
            record["alpha"].append(data.joint_pos.torch[:, disk].tolist())
            record["beta"].append(data.joint_pos.torch[:, rod].tolist())
            record["alpha_dot"].append(data.joint_vel.torch[:, disk].tolist())
            record["torque"].append(data.applied_torque.torch[:, disk].tolist())
    env.close()

    result = {name: np.array(values) for name, values in record.items()}
    result["time"] = env.step_dt * np.arange(1, steps + 1)
    return result


def plot(data: dict[str, np.ndarray], dry_friction: float, title: str, output: Path) -> None:
    """Write the figure: rod angle, disk angle, disk speed and motor torque over time.

    Args:
        data: Result of :func:`rollout`.
        dry_friction: Dry friction of the disk joint [Nm], drawn as a band in the torque plot.
        title: Title of the figure.
        output: File to write (``.png``).
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    time = data["time"]
    rows = [
        ("rod angle in the world\nalpha + beta [deg]", np.degrees(data["alpha"] + data["beta"])),
        ("disk angle alpha [deg]", np.degrees(data["alpha"])),
        ("disk speed [rad/s]", data["alpha_dot"]),
        ("motor torque [Nm]", data["torque"]),
    ]
    fig, axes = plt.subplots(len(rows), 1, figsize=(10, 10), sharex=True)
    for ax, (label, values) in zip(axes, rows):
        for column, (name, color) in enumerate(zip(LABELS, COLORS)):
            ax.plot(time, values[:, column], color=color, linewidth=1, label=name)
        ax.axhline(0, color="0.5", linewidth=0.5)
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)
    axes[-1].axhspan(-dry_friction, dry_friction, color="0.8", label=f"dry friction, ±{dry_friction:g} Nm")
    axes[-1].set_xlabel("time [s]")
    axes[0].legend(loc="upper right", fontsize=8)
    axes[-1].legend(loc="upper right", fontsize=8)
    axes[0].set_title(title)
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=120)
    plt.close(fig)


def main() -> None:
    """Run the policy, write the figure and print how calm each robot stands."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, default=None, help="Folder of a training run. Default: the newest.")
    parser.add_argument("--start", type=float, nargs=2, default=(10.0, -5.0), metavar=("ALPHA", "BETA"))
    parser.add_argument("--duration", type=float, default=8.0, help="Simulated time [s], below the episode length.")
    parser.add_argument("--output", type=Path, default=None, help="File to write. Default: outputs/rollout_<run>.png")
    args = parser.parse_args()

    from .robot_cfg import MODEL, SYSTEM_CONFIG

    run = args.run or max(path for path in LOG_DIR.iterdir() if path.is_dir())
    policy_path = run / "exported" / "policy.pt"
    if not policy_path.exists():
        raise SystemExit(f"{policy_path} is missing. Play the run once with 'isaaclab play' to export the policy.")

    data = rollout(policy_path, tuple(args.start), args.duration)
    output = args.output or Path("outputs") / f"rollout_{run.name}.png"
    plot(data, SYSTEM_CONFIG["disk"]["friction_coulomb_alpha"], f"{MODEL}, run {run.name}", output)

    settled = data["time"] > 0.5 * args.duration  # second half: the start is over
    rod_angle = np.degrees(data["alpha"] + data["beta"])[settled]
    for column, name in enumerate(LABELS):
        print(
            f"{name}: rod angle {rod_angle[:, column].mean():+.2f} deg on average, "
            f"swings ±{rod_angle[:, column].std():.2f} deg, "
            f"disk speed ±{data['alpha_dot'][settled, column].std():.2f} rad/s"
        )
    print(f"Wrote {output.resolve()}")


if __name__ == "__main__":
    main()
