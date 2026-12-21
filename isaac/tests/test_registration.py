"""Test that the task is registered and points to existing config classes."""

import gymnasium as gym
from isaaclab.utils.string import string_to_callable

import sbal_isaac  # noqa: F401  (registers the task)


def test_task_registration() -> None:
    """The task must be registered and its config entry points must resolve."""
    kwargs = gym.spec("Sbal-Disk-Rod").kwargs
    for key in ("env_cfg_entry_point", "rsl_rl_cfg_entry_point"):
        assert callable(string_to_callable(kwargs[key]))
