# uv

## What it is
- A tool that installs Python packages and manages the environment.
- Replaces `pip` and `venv`. Much faster.
- It can also install Python itself.

## Why use it
- One command sets up everything.
- Everyone gets the same package versions.
- No need to activate an environment.

## The three files
| File | What it holds | Edited by | In Git |
|---|---|---|---|
| `pyproject.toml` | Which packages we need | us | yes |
| `uv.lock` | Exact versions of every package | uv | yes |
| `.venv/` | The installed packages | uv | no |

## Start a new project
```bash
uv init my_project        # creates pyproject.toml and a sample script
cd my_project
uv add numpy              # first package; creates uv.lock and .venv/
```

## Daily commands
Run these in the folder that holds the `pyproject.toml`.

```bash
uv sync                   # install everything from uv.lock into .venv/
uv run python script.py   # run a script inside the environment
uv run pytest             # run any tool inside the environment
uv add numpy              # add a package (updates pyproject.toml and uv.lock)
uv remove numpy           # remove a package
uv lock --upgrade         # move all packages to their newest allowed versions
```

## Extras
Extras are optional package groups, defined in `pyproject.toml`.

```bash
uv sync --extra viz               # also install the group named "viz"
uv run --extra viz python ...     # use an extra for one command only
```

## Python versions
```bash
uv python install 3.12    # download Python 3.12
uv python pin 3.12        # use it in this project
```

## In Isaac Lab
Isaac Lab 3.0 uses uv by default. Its command line tool is `isaaclab`.

```bash
uv run isaaclab list_envs                                   # show all tasks
uv run isaaclab random_agent --task <TASK> --num_envs 16    # test a task
uv run isaaclab train --rl_library rsl_rl --task <TASK>     # train
uv run isaaclab play --rl_library rsl_rl --task <TASK> --checkpoint latest
```

## Compared to pip
| pip and venv | uv |
|---|---|
| `python -m venv .venv` | done by `uv sync` |
| `source .venv/bin/activate` | not needed, use `uv run` |
| `pip install -r requirements.txt` | `uv sync` |
| `pip install numpy` | `uv add numpy` |

## Good to know
- Delete `.venv/` any time. `uv sync` rebuilds it.
- Never edit `uv.lock` by hand.
- `uv run` syncs first, so the environment always matches `uv.lock`.
- `uv pip install ...` works like pip, but skips `uv.lock`. Avoid it in a project.

Docs: <https://docs.astral.sh/uv/>
