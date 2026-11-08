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
- [ ] Migrate `max/configs` appropriately, see [remark below](#remark-about-configs)
- [ ] Rename `__ini__.py` to `__init__.py` in `physics/`, `systems/`, `utils/`, `visualization/`
- [ ] Add `pytest` with a first independent check, e.g. energy conservation of the frictionless simulation
- [ ] Decide on one package layout; this ties into the `max/` and `stephan/` merge


# Remark about configs
Where do the configs go?
Use two different homes, because they play two different roles.

- Configs live outside the package, in a top-level configs/ folder of the repo (for example configs/system/disk_rod_default.yml and configs/rl/ppo_default.yml). They are experiment inputs and not code. You'll create many variants, and each one should be a git-tracked file with a name. Don't bury them in site-packages.
- The library never reads files. It takes dicts. RLPipeline(sim_config=..., rl_config=...) already does this, which is good. Only the scripts load YAML, via --config path/to/file.yml (argparse). This removes the current-directory problem in every 'max/configs/...' path.
- Snapshot the config actually used into each run's output folder (runs/<run>/config.yml, trained_models/<run>/config.yml). Your visualizer already does this for animations. This is what makes experiments reproducible months later, even after the default file has changed. It also matters for sim-to-real, where you need to know which simulated parameters produced which policy.
- Outputs are not configs. runs/, trained_models/, animations/ and max/data/*.mp4 should be in .gitignore. Right now max/data/ has committed videos and CSVs.