"""Measure how well a trained policy swings the rod up from hanging, and keeps it up.

Every robot starts at rest with the rod hanging straight down. Only the disk angle differs
between the robots. The policy then runs without exploration noise. Run inside ``isaac/``::

    SBAL_MODEL=test_rig uv run python -m sbal_isaac.evaluate_swingup
    SBAL_MODEL=test_rig uv run python -m sbal_isaac.evaluate_swingup --checkpoint logs/rsl_rl/disk_rod/<run>/model_500.pt

The script reads the checkpoint itself, so the run does not have to be played first. It prints
three numbers and writes a figure with the rod angle and the rod's energy over time:

* *stands at the end*: share of robots whose rod is within ``UP_ANGLE`` of upright during the
  whole last second.
* *time until up*: for those robots, the moment after which the rod never leaves that range.
* *calm*: share of robots whose rod moves less than ``CALM_SWING`` (standard deviation) in the
  last second.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

LOG_DIR = Path("logs") / "rsl_rl" / "disk_rod"
UP_ANGLE = 10.0
"""The rod counts as up within this angle from upright [deg]."""
CALM_SWING = 1.0
"""The rod counts as calm below this standard deviation of its angle [deg]."""
PLOTTED_ROBOTS = 20


def load_policy(checkpoint: Path):
    """Rebuild the actor network of a checkpoint. It returns the mean action, without noise.

    Args:
        checkpoint: ``model_<iteration>.pt`` of a training run.

    Returns:
        A ``torch.nn.Sequential`` mapping observations to actions.
    """
    import torch
    from rsl_rl.utils import resolve_nn_activation

    from .agent_cfg import DiskRodPPORunnerCfg

    actor_cfg = DiskRodPPORunnerCfg().actor
    if actor_cfg.obs_normalization:
        raise SystemExit("This script does not apply observation normalization; play the run instead.")
    state = torch.load(checkpoint, map_location="cpu", weights_only=False)["actor_state_dict"]
    weights = {name.removeprefix("mlp."): value for name, value in state.items() if name.startswith("mlp.")}
    layers: list[torch.nn.Module] = []
    for name in sorted(name for name in weights if name.endswith(".weight")):
        if layers:
            layers.append(resolve_nn_activation(actor_cfg.activation))
        outputs, inputs = weights[name].shape
        layers.append(torch.nn.Linear(inputs, outputs))
    policy = torch.nn.Sequential(*layers)
    policy.load_state_dict(weights)
    return policy


def rollout(checkpoint: Path, num_envs: int, duration: float) -> dict[str, np.ndarray]:
    """Start all robots hanging at rest and run the policy.

    Args:
        checkpoint: ``model_<iteration>.pt`` of a training run.
        num_envs: Number of robots. Their disk angles are spread evenly over the full circle.
        duration: Simulated time [s].

    Returns:
        ``time`` [s] of shape ``(steps,)`` and, each of shape ``(steps, num_envs)``: the rod angle
        in the world ``angle`` [deg] in (-180, 180] with 0 = upright, and the rod's ``energy``
        (0 = hanging at rest, 1 = upright at rest, see :func:`sbal_isaac.mdp.rod_energy`).
    """
    import gymnasium as gym
    import torch

    from . import env_cfg, mdp
    from .robot_cfg import DISK_JOINT, ROD_JOINT

    cfg = env_cfg.DiskRodEnvCfg()
    cfg.scene.num_envs = num_envs
    cfg.sim.device = "cpu"
    cfg.episode_length_s = duration + 1.0  # no reset during the measurement ...
    cfg.terminations.rod_fell = None  # ... also not when a rod falls: it shall swing up again
    cfg.curriculum = None  # the sensors have their full disturbances from the first step
    env = gym.make("Sbal-Disk-Rod", cfg=cfg).unwrapped
    env.reset()
    robot = env.scene["robot"]
    disk, rod = robot.joint_names.index(DISK_JOINT), robot.joint_names.index(ROD_JOINT)

    # rod hanging in the world (alpha + beta = pi), disk anywhere, everything at rest
    joint_pos = torch.zeros_like(robot.data.joint_pos.torch)
    joint_pos[:, disk] = torch.linspace(-math.pi, math.pi, num_envs + 1)[:-1]
    joint_pos[:, rod] = math.pi - joint_pos[:, disk]
    robot.write_joint_position_to_sim_index(position=joint_pos)
    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(joint_pos))
    env.observation_manager.reset()  # forget the pose before, so the history holds only this start
    observation = env.observation_manager.compute(update_history=True)["policy"]

    policy = load_policy(checkpoint)
    # the reward term's own selection of joints and rod body: the manager has looked up their indices
    energy_cfg = env.reward_manager.get_term_cfg("rod_energy").params["asset_cfg"]
    record: dict[str, list] = {"angle": [], "energy": []}
    steps = round(duration / env.step_dt)
    with torch.inference_mode():
        for _ in range(steps):
            observation = env.step(policy(observation))[0]["policy"]
            angle = robot.data.joint_pos.torch.sum(dim=1)
            record["angle"].append(torch.rad2deg(torch.atan2(torch.sin(angle), torch.cos(angle))).tolist())
            record["energy"].append(mdp.rod_energy(env, energy_cfg).tolist())
    env.close()

    result = {name: np.array(values) for name, values in record.items()}
    result["time"] = env.step_dt * np.arange(1, steps + 1)
    return result


def score(data: dict[str, np.ndarray]) -> dict[str, float]:
    """Reduce a rollout to a few numbers.

    Args:
        data: Result of :func:`rollout`.

    Returns:
        ``stands`` and ``calm`` as shares of all robots (0 to 1), ``time_median`` and ``time_slowest``
        [s] until the rod is up for good, over the robots that stand at the end (NaN if none does).
    """
    time, angle = data["time"], data["angle"]
    last_second = time > time[-1] - 1.0
    stands = (np.abs(angle[last_second]) < UP_ANGLE).all(axis=0)
    calm = stands & (angle[last_second].std(axis=0) < CALM_SWING)
    # last step outside the "up" range; the rod is up for good one step later
    outside = np.abs(angle[:, stands]) >= UP_ANGLE
    last_outside = outside.shape[0] - 1 - np.argmax(outside[::-1], axis=0)
    time_until_up = np.where(outside.any(axis=0), time[np.minimum(last_outside + 1, len(time) - 1)], 0.0)
    return {
        "stands": float(stands.mean()),
        "calm": float(calm.mean()),
        "time_median": float(np.median(time_until_up)) if stands.any() else math.nan,
        "time_slowest": float(time_until_up.max()) if stands.any() else math.nan,
    }


def plot(data: dict[str, np.ndarray], title: str, output: Path) -> None:
    """Write the figure: distance from upright and rod energy over time, one line per robot.

    Args:
        data: Result of :func:`rollout`.
        title: Title of the figure.
        output: File to write (``.png``).
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    shown = np.linspace(0, data["angle"].shape[1] - 1, PLOTTED_ROBOTS).round().astype(int)
    fig, (ax_angle, ax_energy) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax_angle.plot(data["time"], np.abs(data["angle"][:, shown]), linewidth=0.7)
    ax_angle.axhline(UP_ANGLE, color="0.3", linestyle="--", linewidth=0.8, label=f"up: below {UP_ANGLE:g} deg")
    ax_angle.set_ylabel("rod, distance from upright [deg]\n180 = hanging")
    ax_angle.set_yticks(range(0, 181, 45))
    ax_angle.legend(loc="upper right", fontsize=8)
    ax_energy.plot(data["time"], data["energy"][:, shown], linewidth=0.7)
    ax_energy.axhline(1.0, color="0.3", linestyle="--", linewidth=0.8, label="energy of standing upright")
    ax_energy.set_ylim(-0.1, 3.0)
    ax_energy.set_ylabel("rod energy [-]\n0 = hanging at rest")
    ax_energy.set_xlabel("time [s]")
    ax_energy.legend(loc="upper right", fontsize=8)
    for ax in (ax_angle, ax_energy):
        ax.grid(alpha=0.3)
    ax_angle.set_title(title)
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=120)
    plt.close(fig)


def main() -> None:
    """Run the policy from hanging, print the scores and write the figure."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--checkpoint", type=Path, default=None, help="Default: last checkpoint of the newest run.")
    parser.add_argument("--num_envs", type=int, default=256, help="Number of robots.")
    parser.add_argument("--duration", type=float, default=10.0, help="Simulated time [s].")
    parser.add_argument("--output", type=Path, default=None, help="Default: outputs/swingup_<run>_<checkpoint>.png")
    args = parser.parse_args()

    from .robot_cfg import MODEL

    checkpoint = args.checkpoint
    if checkpoint is None:
        run = max(path for path in LOG_DIR.iterdir() if path.is_dir())
        checkpoint = max(run.glob("model_*.pt"), key=lambda path: int(path.stem.split("_")[1]))
    name = f"{checkpoint.parent.name}, {checkpoint.stem}"

    data = rollout(checkpoint, args.num_envs, args.duration)
    result = score(data)
    output = args.output or Path("outputs") / f"swingup_{checkpoint.parent.name}_{checkpoint.stem}.png"
    plot(data, f"{MODEL}, {name}: {args.num_envs} robots start hanging at rest", output)

    print(f"{name}, {args.num_envs} robots, {args.duration:g} s from hanging at rest")
    print(f"  stands at the end (within {UP_ANGLE:g} deg): {result['stands']:.1%}")
    print(f"  time until up: {result['time_median']:.2f} s median, {result['time_slowest']:.2f} s slowest")
    print(f"  calm (swing below {CALM_SWING:g} deg): {result['calm']:.1%}")
    print(f"Wrote {output.resolve()}")


if __name__ == "__main__":
    main()
