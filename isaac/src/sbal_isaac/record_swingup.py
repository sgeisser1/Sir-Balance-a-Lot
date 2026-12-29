"""Record a video of how the swing-up improves over training, with the motor torque shown.

One robot per checkpoint, side by side. Every robot starts at rest with the hinge at the bottom
and the rod hanging down (alpha = pi, beta = 0). The policy runs without exploration noise. Below
each robot the video shows the motor torque: a bar for the current value and a curve for its
history. Picture and torque come from the same simulation run, so they match exactly.

Run inside ``isaac/``. Writing the video needs ``imageio``, which is not a project dependency::

    SBAL_MODEL=test_rig uv run --with "imageio[ffmpeg]" python -m sbal_isaac.record_swingup
    SBAL_MODEL=test_rig uv run --with "imageio[ffmpeg]" python -m sbal_isaac.record_swingup \
        --runs 2026-12-25_17-19-32 2026-12-25_22-15-35 --every 1000

A viewer window opens while the script records; leave it alone and do not pause it.
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

import numpy as np

from .evaluate_swingup import LOG_DIR, load_policy

FPS = 50
"""Frames per second of the video. The policy runs at 100 Hz, so every second step is drawn."""
CAMERA_EYE, CAMERA_LOOKAT = (0.27, -0.11, 0.54), (0.0, 0.0, 0.5)
RENDER_SIZE = 480
"""Width and height the viewer draws at [px]; the tiles are scaled down from this."""
TILE_SIZE = 240
MAX_COLUMNS = 8
LABEL_HEIGHT, BAR_HEIGHT, CURVE_HEIGHT = 28, 22, 56
BACKGROUND, POSITIVE, NEGATIVE, GRID = (30, 30, 30), (255, 170, 60), (90, 170, 255), (90, 90, 90)


def find_checkpoints(runs: list[str], every: int, iterations: list[int] | None = None) -> list[Path]:
    """Pick the checkpoints to show: one every ``every`` iterations, plus the last of each run.

    Args:
        runs: Names of run folders in ``logs/rsl_rl/disk_rod``. A run that was continued from
            another one counts its iterations on from there, so several runs line up.
        every: Distance between the shown checkpoints, in iterations.
        iterations: Show exactly these iterations instead; ``every`` is then ignored.

    Returns:
        The checkpoint files, sorted by iteration. A checkpoint closer than ``every / 2`` to the
        one before is left out, e.g. the first save of a continued run.
    """
    found: dict[int, Path] = {}
    saved: dict[int, Path] = {}
    for run in runs:
        files = {
            int(re.fullmatch(r"model_(\d+)", path.stem).group(1)): path for path in (LOG_DIR / run).glob("model_*.pt")
        }
        if not files:
            raise SystemExit(f"No checkpoints in {LOG_DIR / run}.")
        saved.update(files)
        found.update({n: path for n, path in files.items() if n > 0 and (n % every == 0 or n == max(files))})
    if iterations:
        if missing := sorted(set(iterations) - set(saved)):
            raise SystemExit(f"No checkpoint saved at iteration {missing}.")
        return [saved[iteration] for iteration in sorted(set(iterations))]
    chosen: list[int] = []
    for iteration in sorted(found):
        if not chosen or iteration - chosen[-1] >= every / 2:
            chosen.append(iteration)
    return [found[iteration] for iteration in chosen]


def steps_per_frame(step_dt: float) -> int:
    """Number of policy steps between two video frames.

    Args:
        step_dt: Time between two policy steps [s].

    Returns:
        The number of steps, at least 1. The video runs in real time if ``FPS`` divides the policy rate.
    """
    return max(1, round(1.0 / (FPS * step_dt)))


def record(checkpoints: list[Path], duration: float) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Run every checkpoint once from the hanging pose and capture picture and torque.

    Args:
        checkpoints: ``model_<iteration>.pt`` files.
        duration: Simulated time per checkpoint [s].

    Returns:
        The frames, shape ``(checkpoints, frames, TILE_SIZE, TILE_SIZE, 3)``, the motor torque
        [Nm] at each frame, shape ``(checkpoints, frames)``, the largest motor torque [Nm], and the
        time between two policy steps [s].
    """
    import gymnasium as gym
    import torch
    from isaaclab_visualizers.newton import NewtonGLVisualizerCfg
    from PIL import Image

    from . import env_cfg
    from .robot_cfg import DISK_JOINT

    cfg = env_cfg.DiskRodEnvCfg()
    cfg.scene.num_envs = 1
    cfg.sim.device = "cpu"
    cfg.episode_length_s = duration + 1.0  # no reset during the recording ...
    cfg.terminations.rod_fell = None  # ... also not when a rod falls: the video shall show it
    cfg.curriculum = None  # the sensors have their full disturbances from the first step
    cfg.sim.visualizer_cfgs = [
        NewtonGLVisualizerCfg(
            window_width=RENDER_SIZE,
            window_height=RENDER_SIZE,
            eye=CAMERA_EYE,
            lookat=CAMERA_LOOKAT,
            enable_live_plots=False,
        )
    ]
    env = gym.make("Sbal-Disk-Rod", cfg=cfg).unwrapped
    viewer = env.sim.visualizers[0]
    robot = env.scene["robot"]
    disk = robot.joint_names.index(DISK_JOINT)
    hanging = torch.zeros_like(robot.data.joint_pos.torch)
    hanging[:, disk] = math.pi

    step_skip = steps_per_frame(env.step_dt)
    steps = round(duration / env.step_dt)
    frames, torques = [], []
    for checkpoint in checkpoints:
        policy = load_policy(checkpoint)
        env.reset()
        robot.write_joint_position_to_sim_index(position=hanging)
        robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(hanging))
        env.observation_manager.reset()  # forget the pose before, so the history holds only this start
        observation = env.observation_manager.compute(update_history=True)["policy"]
        frames.append([])
        torques.append([])
        with torch.inference_mode():
            for step in range(steps):
                observation = env.step(policy(observation))[0]["policy"]
                if step % step_skip == 0:
                    picture = Image.fromarray(viewer.render_rgb_array())
                    frames[-1].append(np.asarray(picture.resize((TILE_SIZE, TILE_SIZE), Image.LANCZOS)))
                    torques[-1].append(float(robot.data.applied_torque.torch[0, disk]))
        print(f"recorded {checkpoint.parent.name}/{checkpoint.name}")
    env.close()
    return np.array(frames), np.array(torques), env_cfg.TORQUE_MAX, env.step_dt


def write_video(
    frames: np.ndarray,
    torques: np.ndarray,
    torque_max: float,
    speed: float,
    labels: list[str],
    info: list[str],
    output: Path,
) -> None:
    """Arrange the robots in a grid, draw the torque below each one and write an MP4.

    Args:
        frames: Pictures from :func:`record`.
        torques: Motor torque [Nm] from :func:`record`.
        torque_max: Largest motor torque [Nm]; the bar and the curve reach their edge there.
        speed: Playback speed (1.0 = real time). Written into the bottom line, and large into the
            first free place of the grid if there is one.
        labels: One title per robot.
        info: Short notes, written small and right-aligned into the bottom line.
        output: Path of the MP4 file.
    """
    try:
        import imageio.v2 as imageio
    except ImportError:
        raise SystemExit(
            'imageio is missing. Start the script with: uv run --with "imageio[ffmpeg]" python -m ...'
        ) from None
    from PIL import Image, ImageDraw, ImageFont

    count, length = torques.shape
    columns = min(MAX_COLUMNS, count)
    rows = math.ceil(count / columns)
    cell_height = LABEL_HEIGHT + TILE_SIZE + BAR_HEIGHT + CURVE_HEIGHT
    font, small, large = (ImageFont.load_default(size=size) for size in (17, 13, 56))
    speed_text = f"{speed:g}x" + (" real time" if speed == 1 else "")
    half = TILE_SIZE / 2
    # curve: x runs over the whole recording, y over -torque_max .. +torque_max
    curve_x = np.linspace(4, TILE_SIZE - 4, length)
    curve_y = (CURVE_HEIGHT / 2 - 3) * np.clip(torques / torque_max, -1, 1)

    # bottom lines: the notes go right-aligned, on as many lines as the width needs,
    # and below the time if they do not fit next to it
    width, separator = columns * TILE_SIZE, "   |   "
    footer_end = f"     speed {speed_text}     motor torque: bar and curve reach their edge at {torque_max:g} Nm"
    notes: list[str] = []
    for note in info:
        if notes and small.getlength(notes[-1] + separator + note) <= width - 16:
            notes[-1] += separator + note
        else:
            notes.append(note)
    beside = bool(notes) and small.getlength("t = 00.0 s" + footer_end) + small.getlength(notes[0]) + 40 <= width
    footer_lines = max(1, len(notes) + (0 if beside else 1))

    output.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio.get_writer(output, fps=FPS, codec="libx264", quality=8, pixelformat="yuv420p", macro_block_size=2)
    for frame in range(length):
        canvas = Image.new("RGB", (columns * TILE_SIZE, rows * cell_height + footer_lines * LABEL_HEIGHT), BACKGROUND)
        draw = ImageDraw.Draw(canvas)
        for robot in range(count):
            left, top = TILE_SIZE * (robot % columns), cell_height * (robot // columns)
            draw.text((left + half, top + LABEL_HEIGHT / 2), labels[robot], fill="white", font=font, anchor="mm")
            canvas.paste(Image.fromarray(frames[robot, frame]), (left, top + LABEL_HEIGHT))

            torque = torques[robot, frame]
            color = POSITIVE if torque >= 0 else NEGATIVE
            bar_top = top + LABEL_HEIGHT + TILE_SIZE
            reach = (half - 4) * float(np.clip(torque / torque_max, -1, 1))
            draw.rectangle(
                (left + half + min(0, reach), bar_top + 4, left + half + max(0, reach), bar_top + BAR_HEIGHT - 4),
                fill=color,
            )
            draw.line((left + half, bar_top + 1, left + half, bar_top + BAR_HEIGHT - 1), fill="white")
            draw.text(
                (left + 6, bar_top + BAR_HEIGHT / 2), f"{1000 * torque:+.1f} mNm", fill="white", font=small, anchor="lm"
            )

            middle = bar_top + BAR_HEIGHT + CURVE_HEIGHT / 2
            draw.line((left + 4, middle, left + TILE_SIZE - 4, middle), fill=GRID)
            if frame > 0:
                points = list(zip(left + curve_x[: frame + 1], middle - curve_y[robot, : frame + 1]))
                draw.line(points, fill="white", width=1)
        if count < rows * columns:  # a free place in the grid: write the speed large
            left, top = TILE_SIZE * (count % columns) + 16, cell_height * (count // columns) + LABEL_HEIGHT + 16
            draw.text((left, top), f"{speed:g}x", fill="white", font=large)
            draw.text(
                (left, top + 68), "playback speed" + (" (real time)" if speed == 1 else ""), fill="white", font=font
            )
        footer_y = rows * cell_height + LABEL_HEIGHT / 2
        draw.text((8, footer_y), f"t = {frame / FPS:4.1f} s" + footer_end, fill="white", font=small, anchor="lm")
        for line, text in enumerate(notes, start=0 if beside else 1):
            draw.text((width - 8, footer_y + LABEL_HEIGHT * line), text, fill=(200, 200, 200), font=small, anchor="rm")
        writer.append_data(np.asarray(canvas))
    writer.close()


def main() -> None:
    """Parse the command line, record the checkpoints and write the video."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", nargs="+", default=None, help="run folders; default: the newest run")
    parser.add_argument("--every", type=int, default=1000, help="iterations between the shown checkpoints")
    parser.add_argument("--iterations", type=int, nargs="+", default=None, help="show exactly these iterations")
    parser.add_argument("--duration", type=float, default=7.0, help="simulated time per checkpoint [s]")
    parser.add_argument("--output", type=Path, default=None, help="MP4 file; default: outputs/swingup_video_<run>.mp4")
    args = parser.parse_args()

    runs = args.runs or [max(path.name for path in LOG_DIR.iterdir() if path.is_dir())]
    checkpoints = find_checkpoints(runs, args.every, args.iterations)
    output = args.output or Path("outputs") / f"swingup_video_{runs[-1]}.mp4"
    frames, torques, torque_max, step_dt = record(checkpoints, args.duration)
    from .robot_cfg import MODEL

    speed = round(FPS * steps_per_frame(step_dt) * step_dt, 3)
    labels = [f"iteration {path.stem.removeprefix('model_')}" for path in checkpoints]
    info = [
        f"robot model {MODEL}",
        "runs " + ", ".join(runs),
        f"PPO policy at {1 / step_dt:.0f} Hz, no exploration noise",
        "start: hinge down, rod hanging, at rest",
    ]
    write_video(frames, torques, torque_max, speed, labels, info, output)
    print(f"{len(checkpoints)} checkpoints, {torques.shape[1] / FPS:.1f} s each -> {output}")


if __name__ == "__main__":
    main()
