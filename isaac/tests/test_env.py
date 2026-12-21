"""Test the balancing environment: observations, torque direction and torque limit."""

import gymnasium as gym
import pytest
import torch

import sbal_isaac  # noqa: F401  (registers the task)
from sbal_isaac.env_cfg import DiskRodEnvCfg

NUM_ENVS = 8


@pytest.fixture(scope="module")
def env():
    """Create the environment once for all tests in this file."""
    cfg = DiskRodEnvCfg()
    cfg.scene.num_envs = NUM_ENVS
    cfg.sim.device = "cpu"
    environment = gym.make("Sbal-Disk-Rod", cfg=cfg)
    yield environment
    environment.close()


def disk_speed_after(env, action_value: float, steps: int = 5) -> torch.Tensor:
    """Reset, apply a constant action and return the change of alpha_dot, shape ``(NUM_ENVS,)``."""
    torch.manual_seed(0)  # same random start state on every call
    obs, _ = env.reset()
    start = obs["policy"][:, 4].clone()
    action = torch.full((NUM_ENVS, 1), action_value, device=env.unwrapped.device)
    for _ in range(steps):
        obs, *_ = env.step(action)
    return obs["policy"][:, 4] - start


def test_observation(env) -> None:
    """The policy sees six finite numbers; sine and cosine of each angle lie on the unit circle."""
    obs, _ = env.reset()
    policy_obs = obs["policy"]
    assert policy_obs.shape == (NUM_ENVS, 6)
    assert torch.isfinite(policy_obs).all()
    sin, cos = policy_obs[:, 0:2], policy_obs[:, 2:4]
    assert torch.allclose(sin**2 + cos**2, torch.ones_like(sin), atol=1e-5)


def test_positive_action_turns_disk_counter_clockwise(env) -> None:
    """A positive torque must increase alpha_dot, a negative one decrease it."""
    assert (disk_speed_after(env, 1.0) - disk_speed_after(env, 0.0) > 0).all()
    assert (disk_speed_after(env, -1.0) - disk_speed_after(env, 0.0) < 0).all()


def test_torque_is_limited(env) -> None:
    """An action far beyond 1 must act like 1: the motor torque is cut off at its maximum."""
    assert torch.allclose(disk_speed_after(env, 1.0), disk_speed_after(env, 50.0), atol=1e-4)
