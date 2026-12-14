# To Do
In a first step, we want to get a minimal set of the following to work;
- Simulation
- RL policy
- Hardware control

## Documentation
- [ ] Annotated image of system with variable definitions

## Experiment repeatability
- [ ] Research 'Hydra' for config management

## Simulation
- [x] Derivation of EoM
- [x] Home-made **ideal** (no friction) simulation environment
- [ ] Fix rod inertia in `DiskRod._M` ([details](#rod-inertia-counted-twice))
- [ ] Add a bench-sized system config ([details](#bench-sized-config))
- [ ] Research [Gymnasium](https://gymnasium.farama.org/) for sim environment --> move it?
- [ ] Expand simulation environment with imperfections
  - [ ] Realistic friction, including Coulomb ([details](#friction))
  - [ ] Actuator model: torque limit and voltage mode ([details](#actuator-model))
  - [ ] Delay on rod angle and action ([details](#delay))
- [ ] Explore alternative simulation environments (ex. Isaac Sim)?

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
### Rod inertia counted twice
[dynamics.md](documentation/dynamics.md) writes the rod's kinetic energy as $\frac12 m_r v_{cm}^2 + \frac12 I_r \omega^2$, so $I_r$ must be about the rod's center of mass, $m_r L^2/12$. `_calculate_rod_inertia` in [disk_rod.py](src/sir_balance_a_lot/sim/systems/disk_rod.py) returns it about the hinge, so `_M` counts the offset term twice. The simulated rod falls too slowly: with the dimensions in [hardware.md §4](research/hardware.md#4-minimum-motor-specs), the upright unstable pole is 9.2 rad/s in code against 12.7 rad/s with the correct inertia.
- Use $I_r = m_r L^2/12$.
- `rod.position_joint` only enters the inertia, while `_M`, `_C` and `_G` assume the hinge at the rod's end ($L/2$). Either set it to 0, or use the hinge-to-center distance everywhere.
- The old copy in `max/systems/disk_rod.py` has the same code.

### Bench-sized config
[disk_rod_default.yml](configs/system/disk_rod_default.yml) describes a large rig ($r = 0.45$ m, $L = 1$ m, $m_r = 0.5$ kg). Holding its rod at 90° takes $m_r g r = 2.2$ Nm, but `torque_alpha_max` in [rl.yml](configs/rl/rl.yml) is 1.0 Nm, so the disk cannot hold beyond about 27°.
- Add a config with the dimensions in [hardware.md §4](research/hardware.md#4-minimum-motor-specs): $r = 0.1$ m, $L = 0.2$ m, $m_d = 0.10$ kg, $m_r = 0.05$ kg. Take disk radius and $I_d$ from CAD; the code assumes a uniform disk.
- Set the torque limit to about 0.2 Nm, later to the measured peak.
- The torque limit describes the hardware, so it arguably belongs in the system config rather than the RL config.

### Friction
- `friction_alpha = 0.08` Nms/rad costs 0.8 Nm at 10 rad/s, four times the motor's peak torque target. Both coefficients are placeholders until measured.
- Add Coulomb friction, a constant torque against the motion, which bearings have. A smooth form such as $\tau_c \tanh(\omega/\varepsilon)$ keeps the integrator stable where the speed changes sign.
- Measure it with the decay test in [hardware.md §5](research/hardware.md#5-bench-checks): a linearly shrinking swing means Coulomb friction, an exponentially shrinking one means viscous friction.

### Actuator model
- The torque limit already bounds the actions; update it along with the bench config.
- Without current sensing (voltage mode), the motor gives $\tau \approx K_t (V - K_t\omega)/R$. This adds damping $K_t^2/R$, about 0.001–0.008 Nms/rad for the GM4108H depending on the measured $K_t$.
- Torque per amp drifts with winding temperature (about 0.4% per °C), so randomize the torque gain in training, e.g. by ±10%.

### Delay
- The rod angle comes from the camera and arrives late, probably by 20–60 ms (to be measured, see [hardware.md](research/hardware.md#not-yet-revised)). The disk angle from the encoder is nearly instant.
- Add a delay buffer on the rod-angle observation, optionally on the action too, and randomize its length in training. The [TU Darmstadt benchmark](https://www.ias.informatik.tu-darmstadt.de/uploads/Team/FabioMuratore/Menzenbach--BenchmarkingSim2RealAlgorithmsOnRealWorldPlatforms.pdf) varies action delay on a Furuta pendulum.
- With `dt = 0.01` s, delays come in 10 ms steps, so a smaller time step may be needed.