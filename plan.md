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
- [ ] Research [Gymnasium](https://gymnasium.farama.org/) for sim environment --> move it?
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

## RL
- [x] First RL attempt: Proof-of-concept
- [ ] Develop RL training strategy

## Knowledge gap
- [ ] How sim-to-real?

## Hardware
- [x] What hardware to acquire
- [x] Design choice, acquisition and assembly
- [ ] STROBE signal from camera to STM32 for time synchronization (see )Time synchronization: STROBE signal from camera seems to be 1.8V, needs level shifter. Unclear on precision. Needs

## Software hygiene
- [x] Complete `requirements.txt` (torch, tensorboard, tqdm) and drop the unused deps in `setup.py`. Remove remark in `CLAUDE.md` about this.
- [x] Migrate `max/configs` appropriately, see [remark below](#remark-about-configs)
- [ ] Rename `__ini__.py` to `__init__.py` in `physics/`, `systems/`, `utils/`, `visualization/`
- [ ] Add `pytest` with a first independent check, e.g. energy conservation of the frictionless simulation
- [ ] Decide on one package layout; this ties into the `max/` and `stephan/` merge

# Details
## Hardware
### STROBE signal for time synchronization
- Is time synchronization needed if RPi timing seems very consistent?
- STROBE signal from camera seems to be 1.8V, needs level shifter for STM32 to pick up reliably (see [experiment](/documentation/ov9281_setup.md#6-strobe-logic-level))

## Simulation
### Isaac Lab simulation
Rebuild the simulation in Isaac Lab 3.0 with the Newton backend (MJWarp solver), next to the home-made one, which stays as the independent reference.
- Lives in `isaac/` as its own `uv` project (Python 3.12), so the light core package stays untouched.
- The URDF is generated from the system config. Link names (`base`, `disk`, `rod`), joint names (`base_to_disk` = $\alpha$, `disk_to_rod` = $\beta$), axes and zero pose are the contract; a later FreeCAD export keeps them and replaces the file.
- Angles as in the [conventions](documentation/dynamics.md#conventions). The policy sees $\sin$ and $\cos$ of each angle instead of the angle, so there is no jump at $\pm\pi$.
- The rod angle is observed the way the camera delivers it: with noise, offset and delay, all randomized. Mass, inertia, friction and motor torque gain are randomized too.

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