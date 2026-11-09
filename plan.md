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
- [ ] Expand simulation environment with imperfections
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