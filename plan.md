# To Do
In a first step, we want to get a minimal set of the following to work;
- Simulation
- RL policy
- Hardware control

## Documentation
- [x] Annotated image of system with variable definitions

## Experiment repeatability
- [ ] Research 'Hydra' for config management ([guide](documentation/hydra.md))

## Simulation
- [x] Derivation of EoM
- [x] Home-made **ideal** (no friction) simulation environment
- [x] Fix rod inertia in `DiskRod._M` ([details](#rod-inertia-counted-twice))
- [x] Add a bench-sized system config ([details](#bench-sized-config))
- [ ] Wrap the sim in a [Gymnasium](https://gymnasium.farama.org/) env, leaving `sim/` unchanged ([details](#gymnasium-migration))
- [ ] Expand simulation environment with imperfections
  - [ ] Realistic friction, including Coulomb ([details](#friction))
  - [ ] Actuator model: torque limit and voltage mode ([details](#actuator-model))
  - [ ] Delay on rod angle and action ([details](#delay))
- [ ] Isaac Lab 3.0 + Newton simulation ([details](#isaac-lab-simulation))
  - [x] Scaffold Isaac Lab project in `isaac/` ([readme](isaac/README.md))
  - [x] Generate simple disk-rod URDF from the system config
  - [x] Passive swing test, compared against the home-made simulation ([test](isaac/tests/test_dynamics.py))
  - [x] RL environment with `sin`/`cos` angle observations
  - [x] Randomize physics and the camera measurement of the rod angle
  - [ ] Train and play a first PPO policy. Open: no balancing with 20 ms or more camera delay; try observation history and previous action
  - [x] Load the 3D-printed test rig from the FreeCAD export (`SBAL_MODEL=test_rig`)
  - [ ] Test rig: the rod swings back and forth instead of standing still ([finding](#test-rig-dry-friction-in-the-rod-bearing)). Measure the bearing friction on the real rig

## RL
- [x] First RL attempt: Proof-of-concept
- [ ] Develop RL training strategy

## Knowledge gap
- [ ] How sim-to-real?

## Hardware
- [ ] What hardware to acquire
- [ ] Design choice, acquisition and assembly

## Software hygiene
- [x] Complete `requirements.txt` (torch, tensorboard, tqdm) and drop the unused deps in `setup.py`. Remove remark in `CLAUDE.md` about this.
- [x] Migrate `max/configs` appropriately, see [remark below](#remark-about-configs)
- [ ] Rename `__ini__.py` to `__init__.py` in `physics/`, `systems/`, `utils/`, `visualization/`
- [ ] Add `pytest` with a first independent check, e.g. energy conservation of the frictionless simulation
- [ ] Decide on one package layout; this ties into the `max/` and `stephan/` merge

# Details
## Simulation
### Isaac Lab simulation
Rebuild the simulation in Isaac Lab 3.0 with the Newton backend (MJWarp solver), next to the home-made one, which stays as the independent reference.
- Lives in `isaac/` as its own `uv` project (Python 3.12), so the light core package stays untouched.
- The URDF is generated from the system config. Link names (`base`, `disk`, `rod`), joint names (`base_to_disk` = $\alpha$, `disk_to_rod` = $\beta$), axes and zero pose are the contract; a later FreeCAD export keeps them and replaces the file.
- Angles as in the [conventions](documentation/dynamics.md#conventions). The policy sees $\sin$ and $\cos$ of each angle instead of the angle, so there is no jump at $\pm\pi$.
- The rod angle is observed the way the camera delivers it: with noise, offset and delay, all randomized. Mass, inertia, friction and motor torque gain are randomized too.

### Test rig: dry friction in the rod bearing
Finding of 2026-12-25, simulation only, with the policy of a 1000-iteration PPO run on the test rig model.
- With the friction of `configs/system/disk_rod_test_rig.yml` the rod never stands still: it swings about ±10° at about 6 Hz.
- The cause is the dry friction of the rod bearing (`friction_coulomb_beta` = 0.0002 Nm), not that of the motor. 200 robots per case, same start states, 8 s:

| Dry friction | Swing more than 3° | Stand still (below 0.5°) | Fell at least once |
|---|---|---|---|
| as in the config | 100 % | 0 % | 49 % |
| none in the motor | 100 % | 0 % | 43 % |
| none in the rod bearing | 0 % | 100 % | 16 % |

- Likely reason: the rod is light (7.8 g, center of mass 38 mm from the hinge). Gravity turns it with 0.00005 Nm per degree of tilt, so 0.0002 Nm holds it stuck to the disk up to about 4°.
- The 0.0002 Nm is a placeholder, not a measurement. Next: measure it on the real rig (let the rod swing out and look at how the amplitude decays), then decide on a heavier rod tip.
- Update of 2026-12-25: the printed rod weighs only 4 g. The rod now carries an M5 screw with two nuts at its tip (about 5.6 g), and the placeholder is 0.00005 Nm. Gravity then turns the rod with 0.00013 Nm per degree, so it sticks up to about 0.4°. The table above is from before both changes.
- Reproduce one pair of robots as a plot: `SBAL_MODEL=test_rig uv run python -m sbal_isaac.plot_rollout` in `isaac/`.

### Gymnasium migration
Goal: expose the sim through the standard Gymnasium `reset` / `step` interface, so that the same env can later be backed by hardware. Only a thin wrapper is needed; `PhysicsEngine`, `DiskRod` and `rk4_step` stay as they are. `RLPipeline` in [rl_pipeline.py](src/sir_balance_a_lot/rl/rl_pipeline.py) already does most of this job, so the work is mostly moving and renaming.

1. Add `gymnasium` to `requirements.txt` and to the `rl` extra in `pyproject.toml`.
2. Create `src/sir_balance_a_lot/rl/disk_rod_env.py` with `DiskRodEnv(gym.Env)`. The constructor takes `sim_config` and `rl_config`, builds `DiskRod` and `PhysicsEngine` as `RLPipeline` does, and defines the spaces:
   - `observation_space = Box(-inf, inf, shape=(6,), dtype=float32)`, matching `state_to_observation`.
   - `action_space = Box(low, high, shape=(1,), dtype=float32)`, with the torque limits from `rl.yml`.
3. Move the logic out of `RLPipeline` into the env:
   - `reset(seed=None, options=None)` calls `super().reset(seed=seed)` and samples the initial state with `self.np_random` instead of the global `np.random`. It returns `(obs, info)`.
   - `step(action)` returns `(obs, reward, terminated, truncated, info)`. `terminated` means the rod fell. `truncated` means `max_steps` was reached. Today both are merged into one `done`.
   - `_compute_reward` and `_check_done` become private methods of the env.
4. Fix two issues while moving the code. They were found by reading, not yet by running:
   - Pass the action as `np.array([a, 0.0])`. `RLPipeline` passes `[action]`, which numpy broadcasts to both components, so the bearing torque `Q_beta` seems to receive the motor torque too.
   - Wrap angles to `[-π, π)` before checking termination or computing the reward. `wrap_state` currently gives `[0, 2π)`, so a slightly negative `alpha` reads as fallen.
5. Delete `RLPipeline` once nothing imports it.
6. Validate:
   - `gymnasium.utils.env_checker.check_env(DiskRodEnv(...))` passes.
   - A pytest check that two envs with the same seed give identical rollouts.

Not needed now: `gym.register`, vectorised envs, rendering via `render()` (the existing `viz/` stays as it is). Delay, friction and actuator models from the sections below fit later as `gym.Wrapper` classes or inside `DiskRod`.

### Rod inertia counted twice
Fixed in [disk_rod.py](src/sir_balance_a_lot/sim/systems/disk_rod.py): $I_r = m_r L^2/12$, about the center of mass. Still open:
- `rod.position_joint` no longer enters the dynamics, which assume the hinge at the rod's end ($L/2$); it only affects the animation and `rod_diameter`. Set it to 0 and give the drawn rod width its own key.
- The old copy in `max/systems/disk_rod.py` still has the old code.

### Bench-sized config
[disk_rod_default.yml](configs/system/disk_rod_default.yml) describes a large rig ($r = 0.45$ m, $L = 1$ m, $m_r = 0.5$ kg). Holding its rod at 90° takes $m_r g r = 2.2$ Nm, but `torque_alpha_max` in [rl.yml](configs/rl/rl.yml) is 1.0 Nm, so the disk cannot hold beyond about 27°.
- Done: [disk_rod_bench.yml](configs/system/disk_rod_bench.yml) has the dimensions in [hardware.md §4](research/hardware.md#4-minimum-motor-specs): $r = 0.1$ m, $L = 0.2$ m, $m_d = 0.10$ kg, $m_r = 0.05$ kg. Still open: take disk radius and $I_d$ from CAD; the code assumes a uniform disk.
- Set the torque limit to about 0.2 Nm, later to the measured peak.
- The torque limit describes the hardware, so it arguably belongs in the system config rather than the RL config.

### Friction
- `friction_alpha = 0.08` Nms/rad costs 0.8 Nm at 10 rad/s, four times the motor's peak torque target. Both coefficients are placeholders until measured.
- Add Coulomb friction, a constant torque against the motion, which bearings have. A smooth form such as $\tau_c \tanh(\omega/\varepsilon)$ keeps the integrator stable where the speed changes sign.
- Measure it with the decay test in [hardware.md §5](research/hardware.md#5-bench-checks): a linearly shrinking swing means Coulomb friction, an exponentially shrinking one means viscous friction.

### Actuator model
- The torque limit already bounds the actions; update it along with the bench config.
- Without current sensing (voltage mode), the motor gives $\tau \approx K_t (V - K_t\omega)/R$. This adds damping $K_t^2/R$, about 0.001–0.008 Nms/rad for the GM4108H depending on the measured $K_t$.
- Cogging of the GM4108 is noticeable by hand. Model it as $\tau_{cog} = A \sin(N\alpha + \varphi)$ added to the disk torque, with $A$ and $\varphi$ randomized; measure $A$ and $N$ on the motor.
- Torque per amp drifts with winding temperature (about 0.4% per °C), so randomize the torque gain in training, e.g. by ±10%.

### Delay
- The rod angle comes from the camera and arrives late, probably by 20–60 ms (to be measured, see [hardware.md](research/hardware.md#not-yet-revised)). The disk angle from the encoder is nearly instant.
- Add a delay buffer on the rod-angle observation, optionally on the action too, and randomize its length in training. The [TU Darmstadt benchmark](https://www.ias.informatik.tu-darmstadt.de/uploads/Team/FabioMuratore/Menzenbach--BenchmarkingSim2RealAlgorithmsOnRealWorldPlatforms.pdf) varies action delay on a Furuta pendulum.
- With `dt = 0.01` s, delays come in 10 ms steps, so a smaller time step may be needed.