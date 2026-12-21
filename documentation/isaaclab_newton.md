# Isaac Lab and Newton

How our own files use them: [isaac_overview.html](isaac_overview.html).

## What they are
| Name | What it is | Made by |
|---|---|---|
| **Isaac Lab** | Framework for robot learning. Builds the task around a physics engine and runs thousands of copies at once. | NVIDIA, open source |
| **Newton** | Physics engine that runs on the GPU. | NVIDIA, Google DeepMind, Disney Research; open source |
| **MJWarp** | One of Newton's solvers: MuJoCo, rewritten for the GPU. The one we use. | Google DeepMind, NVIDIA |
| **Warp** | Python library that turns Python functions into GPU code. Newton is built on it. | NVIDIA |
| **Isaac Sim** | NVIDIA's full simulator with PhysX physics and photo-real rendering. Optional since Isaac Lab 3.0. We do not use it. | NVIDIA |
| **rsl_rl** | Small library with the PPO learning algorithm. | ETH Zurich |
| **Gymnasium** | Standard interface for RL environments (`reset`, `step`) and a register of task names. | Farama Foundation |

## Who does what
```text
rsl_rl        learns: observations in, actions out
   |
Isaac Lab     the task: actions, observations, rewards, resets, randomization
   |
Newton        the physics: how bodies move in the next millisecond
   |
Warp          runs it on the GPU
```

## Why so many copies
- RL needs millions of tries.
- One GPU simulates thousands of independent robots in the same time as one.
- So every value is a table: one row per copy. `joint_pos` has the shape `(num_envs, num_joints)`.
- Copies never touch each other. Each has its own random parameters.

## Words you will meet
| Word | Meaning |
|---|---|
| environment, env | One copy of the task. Also: the whole thing with all copies. |
| `num_envs` | How many copies run at once. |
| articulation | Bodies connected by joints. Our disk and rod are one. |
| link, body | One rigid part. |
| joint | Connection between two bodies. Ours are revolute: they turn about one axis. |
| actuator | What drives a joint. Also where joint friction and rotor inertia are set. |
| effort | Force or torque on a joint. |
| armature | Extra inertia added to a joint, e.g. the motor's rotor. |
| URDF | Text file describing a robot: links, joints, masses. |
| USD | Scene file format Isaac Lab loads. Our URDF is converted to USD automatically. |
| `sim.dt` | Length of one physics step. Ours: 1 ms. |
| decimation | Physics steps per policy step. Ours: 10, so the policy acts every 10 ms. |
| episode | One try, from reset until time is up or the rod has fallen. |
| policy | The neural network that chooses the action. |
| iteration | One learning update, after all copies made 16 steps. |
| checkpoint | A saved policy (`model_100.pt`). |
| domain randomization | Varying physics and sensor errors, so the policy works on a real system that differs from the model. |
| manager | The part of Isaac Lab that handles one block of the task, e.g. all rewards. |
| term | One line in a block: a function plus its settings. |

## Two ways to write a task
| | Manager-based (ours) | Direct |
|---|---|---|
| You write | Lists of terms in config classes | One class with `_get_observations`, `_get_rewards`, ... |
| Good for | Swapping and randomizing parts | Full control, unusual tasks |
| Example in Isaac Lab | `core/cartpole/cartpole_manager_env_cfg.py` | `core/cartpole/cartpole_direct_env.py` |

## A term
A term names a function and its settings. Isaac Lab calls the function for all copies at once.

```python
rod_upright = RewTerm(func=upright, weight=1.0, params={"asset_cfg": BOTH})
```

The function gets the environment and returns one number per copy:

```python
def upright(env, asset_cfg):
    angle = env.scene["robot"].data.joint_pos.torch[:, asset_cfg.joint_ids].sum(dim=1)
    return 0.5 * (1.0 + torch.cos(angle))
```

## When things are randomized
| Mode | When | We use it for |
|---|---|---|
| `startup` | Once, when the simulation starts | mass, friction, rotor inertia |
| `reset` | Each time a copy starts a new episode | start angles and speeds |
| `interval` | Every few seconds | not used |

Observation noise is set on the observation term (`noise=`), delay too (`delay_min_lag`, `delay_max_lag`).

## Newton's solvers
| Solver | For |
|---|---|
| MJWarp | Robots with joints. Accurate joint dynamics. Our choice. |
| Kamino | Mechanisms, including closed loops of links. |
| VBD, MPM | Cloth, soft bodies, granular material. |

Newton has no built-in notion of a "task". It only answers: given state and torques, what is the state one step later?

## Reading robot state in code
```python
robot = env.scene["robot"]
robot.joint_names                    # ['base_to_disk', 'disk_to_rod']
robot.data.joint_pos.torch           # angles [rad], shape (num_envs, 2)
robot.data.joint_vel.torch           # speeds [rad/s]
robot.data.applied_torque.torch      # torque on each joint [Nm]
robot.data.body_mass.torch           # masses [kg], shape (num_envs, 3)
```

`.torch` gives the data as a PyTorch tensor on the GPU.

## Commands
Run inside `isaac/`.

```bash
uv run isaaclab list_envs                                        # tasks Isaac Lab knows
uv run isaaclab zero_agent   --task Sbal-Disk-Rod --num_envs 16  # run with zero action
uv run isaaclab random_agent --task Sbal-Disk-Rod --num_envs 16  # run with random actions
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod   # train
uv run isaaclab play  --rl_library rsl_rl --task Sbal-Disk-Rod --checkpoint latest --num_envs 16
```

| Option | Effect |
|---|---|
| `--viz newton_gl` | open a 3D window |
| `--viz none` | no window, fastest |
| `--num_envs 16` | number of copies |
| `--max_iterations 300` | length of the training |
| `--device cpu` | run without GPU |
| `env.<path>=<value>` | change one setting for this run, see [hydra.md](hydra.md) |

## What a training run leaves behind
```text
isaac/logs/rsl_rl/disk_rod/<date_time>/
  model_0.pt, model_50.pt, ...   saved policies
  params/env.yaml                every setting of the task in this run
  params/agent.yaml              every setting of the training
  events.out.tfevents...         curves for TensorBoard
```

```bash
uv run tensorboard --logdir logs/rsl_rl/disk_rod
```

## Reading the training log
| Line | Meaning | Good sign |
|---|---|---|
| Mean episode length | Policy steps until an episode ends. Maximum: 1000 (10 s). | rises to 1000 |
| Mean reward | Sum of all reward terms per episode. | rises |
| `Episode_Reward/...` | Each reward term on its own. | shows which term drives the total |
| `Episode_Termination/...` | Share of episodes ended by each cause. | `time_out` rises, `rod_fallen` drops |
| Mean action std | How much the policy still explores. | shrinks slowly |
| Steps per second | Simulation speed over all copies. | |

## Where to look things up
In the Isaac Lab checkout next to this repository:

| Topic | File |
|---|---|
| Our model for a task: Cartpole | `source/isaaclab_tasks/isaaclab_tasks/core/cartpole/` |
| Ready-made observation, reward and event functions | `source/isaaclab/isaaclab/envs/mdp/` |
| Tuning the MJWarp solver | `docs/source/how-to/solver_tuning_mjwarp.rst` |
| Preparing a robot model for Newton | `docs/source/how-to/prepare_asset_for_newton.rst` |
| Importing URDF | `docs/source/how-to/import_new_asset.rst` |
| Command-line overrides | `docs/source/features/hydra.rst` |

Online: <https://isaac-sim.github.io/IsaacLab/> and <https://newton-physics.github.io/newton/stable/>.
