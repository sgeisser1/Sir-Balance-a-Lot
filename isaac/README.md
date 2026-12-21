# Isaac Lab simulation

Simulation of the disk-rod system in [Isaac Lab](https://isaac-sim.github.io/IsaacLab/) 3.0 with the Newton physics backend.
This folder is its own `uv` project (Python 3.12), separate from the core package in `src/`.
Angle conventions: [dynamics.md](../documentation/dynamics.md#conventions). Tools: [uv](../documentation/uv.md), [Hydra](../documentation/hydra.md).

> **Status:** scaffold only. The task `Sbal-Disk-Rod` still runs the Cartpole example from the Isaac Lab template. See [plan.md](../plan.md#isaac-lab-simulation) for the next steps.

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
uv run isaaclab random_agent --task Sbal-Disk-Rod --num_envs 16    # random actions
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod     # train with PPO
uv run isaaclab play --rl_library rsl_rl --task Sbal-Disk-Rod --checkpoint latest
uv run python -m sbal_isaac.make_urdf                              # regenerate the URDF from the system config
uv run pytest                                                      # tests
uv run ruff check .                                                # lint
```

Add `--viz newton_gl` to open a viewer window, or `--viz none` to run without one.

## Layout
```text
pyproject.toml      dependencies and the link to the Isaac Lab checkout
uv.lock             exact package versions, written by uv
src/sbal_isaac/
  __init__.py       registers the task
  env_cfg.py        the environment: scene, actions, observations, rewards, resets
  agent_cfg.py      training settings (PPO)
  mdp.py            our own observation, reward and event functions
  robot_cfg.py      the robot: loads the URDF, sets friction
  make_urdf.py      writes assets/disk_rod.urdf from configs/system/disk_rod_bench.yml
  assets/           the robot description (URDF)
tests/
  test_urdf.py      names and axes of the URDF
  test_dynamics.py  passive swing compared with the home-made simulation in ../src
```
