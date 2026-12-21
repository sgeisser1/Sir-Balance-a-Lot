# Hydra

## What it is
- A Python library for configuration.
- Parameters live in YAML files, not in code.
- Any parameter can be changed from the command line.

## Why use it
- Try a value without editing a file.
- Switch whole blocks, like the solver or the model, by name.
- Start a series of runs with one command.
- Every run stores the config it used, so it can be repeated.

## Minimal example
```text
conf/
  config.yaml
train.py
```

```yaml
# conf/config.yaml
dt: 0.01
rod:
  mass: 0.05
  length: 0.2
```

```python
# train.py
import hydra
from omegaconf import DictConfig


@hydra.main(version_base=None, config_path="conf", config_name="config")
def main(cfg: DictConfig) -> None:
    print(cfg.rod.mass)


if __name__ == "__main__":
    main()
```

## Overrides
The config is a tree. Every value has a path, like `rod.mass`.

```bash
python train.py                          # values from the file
python train.py rod.mass=0.08            # change one value
python train.py rod.mass=0.08 dt=0.005   # change several
python train.py +rod.color=red           # add a value that is not in the file
python train.py --cfg job                # print the final config and exit
```

## Config groups
A group is a folder with one file per variant.

```text
conf/
  config.yaml
  system/
    bench.yaml
    large.yaml
```

```yaml
# conf/config.yaml
defaults:
  - system: bench
```

```bash
python train.py system=large   # swap the whole block
```

## Series of runs
```bash
python train.py -m rod.mass=0.04,0.05,0.06   # three runs
```

## Where results go
| Mode | Folder |
|---|---|
| single run | `outputs/<date>/<time>/` |
| series (`-m`) | `multirun/<date>/<time>/<number>/` |

Each folder has `.hydra/config.yaml`: the exact config of that run.

## In Isaac Lab
Isaac Lab has Hydra built in. Two things differ:
- The config is Python classes, not YAML.
- Paths start with `env.` (simulation and task) or `agent.` (training).

```bash
# change one value
uv run isaaclab train --rl_library rsl_rl --task Isaac-Cartpole env.sim.dt=0.005 agent.seed=42

# a range: quote it and use square brackets
uv run isaaclab train --rl_library rsl_rl --task Isaac-Cartpole \
    env.events.reset_pole_position.params.position_range="[-0.1, 0.1]"

# presets are Isaac Lab's config groups
uv run isaaclab list_envs --show_presets
uv run isaaclab train --rl_library rsl_rl --task Isaac-Cartpole physics=newton_kamino
```

The path follows the names in the config class:

```python
class EventCfg:
    reset_pole_position = EventTerm(
        params={"position_range": (-0.25 * math.pi, 0.25 * math.pi)},
    )
```

becomes `env.events.reset_pole_position.params.position_range`.

The config of each run is saved in `logs/.../params/env.yaml` and `agent.yaml`.

## Good to know
- Overrides last for one run. The file stays as it is.
- `null` means `None`.
- Hydra has no tuples. Write ranges as lists.
- Values computed from other values do not update when you override the source.
- In Isaac Lab, flags like `--num_envs` and `--seed` win over Hydra overrides.

Docs: <https://hydra.cc/docs/intro/>. Isaac Lab: `docs/source/features/hydra.rst` in its checkout.
