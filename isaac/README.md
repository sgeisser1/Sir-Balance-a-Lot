# Isaac Lab simulation

Simulation of the disk-rod system in [Isaac Lab](https://isaac-sim.github.io/IsaacLab/) 3.0 with the Newton physics backend.
This folder is its own `uv` project (Python 3.12), separate from the core package in `src/`.
Start here: [how the files fit together](../documentation/isaac_overview.html) (open in a browser) [Isaac Lab and Newton in short](../documentation/isaaclab_newton.md) and [PPO and its settings](../documentation/ppo.md).
Angle conventions: [dynamics.md](../documentation/dynamics.md#conventions). Tools: [uv](../documentation/uv.md), [Hydra](../documentation/hydra.md).

> **Status:** the task `Sbal-Disk-Rod` balances the rod from a start near upright. Randomized physics, a motor model and a camera model are built in but switched off by default. With the full camera delay (20 to 60 ms) PPO does not learn to balance yet. See [plan.md](../plan.md#isaac-lab-simulation) for the next steps.

## Setup
Needs an Isaac Lab v3.0.0 source checkout **next to this repository**, because `pyproject.toml` points to `../../IsaacLab`:

```text
git/
  IsaacLab/
  Sir-Balance-a-Lot/
    isaac/      <- you are here
```

```bash
cd isaac
uv sync    # creates .venv/ (about 8 GB)
```

## Run
Run all commands inside `isaac/`.

```bash
uv run isaaclab list_envs                                          # registered tasks
uv run isaaclab zero_agent --task Sbal-Disk-Rod --num_envs 16      # no torque: the rods fall
uv run isaaclab random_agent --task Sbal-Disk-Rod --num_envs 16    # random torque
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod     # train with PPO
uv run isaaclab play --rl_library rsl_rl --task Sbal-Disk-Rod --checkpoint latest
uv run python -m sbal_isaac.make_urdf                              # regenerate the URDF from the system config
uv run python -m sbal_isaac.compare                                # animation: Isaac Lab next to the equations of motion
uv run python -m sbal_isaac.plot_rollout                           # plot: a trained policy with and without dry friction
uv run python -m sbal_isaac.evaluate_swingup                       # numbers and plot: swing-up from hanging, and how calm the rod stands
uv run --with "imageio[ffmpeg]" python -m sbal_isaac.record_swingup  # video: swing-up per checkpoint, with the motor torque
uv run pytest                                                      # tests
uv run ruff check .                                                # lint
```

Add `--viz newton_gl` to open a viewer window, or `--viz none` to run without one.
Training logs go to `logs/`, animations to `outputs/`; neither is in Git.

## Models
The environment variable `SBAL_MODEL` selects the robot (see `src/sbal_isaac/robot_cfg.py`):

| `SBAL_MODEL` | URDF | System config |
|---|---|---|
| `bench` (default) | `src/sbal_isaac/assets/disk_rod.urdf`, simple shapes from `make_urdf.py` | `configs/system/disk_rod_bench.yml` |
| `test_rig` | `cad/urdf/disk_rod.urdf`, the 3D-printed test rig exported from FreeCAD ([cad/README.md](../cad/README.md)) | `configs/system/disk_rod_test_rig.yml` |

```bash
SBAL_MODEL=test_rig uv run isaaclab zero_agent --task Sbal-Disk-Rod --num_envs 16 --viz newton_gl
SBAL_MODEL=test_rig uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod
```

To watch one trained test rig up close and record it (the video goes to `logs/rsl_rl/disk_rod/<run>/videos/play/`; `moviepy` is only needed for the recording):

```bash
SBAL_MODEL=test_rig uv run --with 'moviepy<2' isaaclab play --rl_library rsl_rl --task Sbal-Disk-Rod \
    --checkpoint latest --num_envs 1 --viz newton_gl --video --video_length 1000 \
    "env.sim.default_visualizer_cfg.eye=[0.28,-0.14,0.58]" "env.sim.default_visualizer_cfg.lookat=[0.0,0.0,0.53]"
```

The test rig's masses are estimates until the printed parts are weighed. Its disk is not balanced and its rod is not uniform, so `test_dynamics.py` and `compare` only apply to `bench`: the equations of motion do not describe the test rig exactly.

## Randomization
All ranges are in one block at the top of `src/sbal_isaac/env_cfg.py`, switched off by default, each with a first value to try. The values they scale are in `configs/system/disk_rod_bench.yml`.
Single values can also be changed for one run from the command line (see [Hydra](../documentation/hydra.md)), e.g. a camera delay of 10 ms:

```bash
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod \
    env.observations.policy.rod_camera.delay_min_lag=1 env.observations.policy.rod_camera.delay_max_lag=1
```

## Layout
```text
pyproject.toml      dependencies and the link to the Isaac Lab checkout
uv.lock             exact package versions, written by uv
src/sbal_isaac/
  __init__.py       registers the task
  env_cfg.py        the environment: scene, actions, observations, rewards, resets
  agent_cfg.py      training settings (PPO)
  mdp.py            our own terms: motor model, camera model, sin/cos observation, rewards
  robot_cfg.py      the robot: loads the URDF, sets friction
  compare.py        passive motion in Isaac Lab and in the home-made simulation, with an animation
  plot_rollout.py   angles and motor torque of a trained policy over time, with and without dry friction
  evaluate_swingup.py  share of robots that swing up from hanging and stand calm, with a plot
  record_swingup.py    video of the swing-up for a series of checkpoints, with the motor torque below each robot
  make_urdf.py      writes assets/disk_rod.urdf from configs/system/disk_rod_bench.yml
  assets/           the robot description (URDF)
tests/
  test_urdf.py      names and axes of the URDF
  test_dynamics.py  passive swing compared with the home-made simulation in ../src
  test_env.py       observations, motor torque, randomization and camera delay of the task
```
