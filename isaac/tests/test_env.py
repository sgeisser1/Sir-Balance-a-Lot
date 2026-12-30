"""Test the balancing environment: observations, motor torque and randomization."""

import math

import gymnasium as gym
import pytest
import torch

import sbal_isaac  # noqa: F401  (registers the task)
from sbal_isaac import env_cfg, mdp
from sbal_isaac.env_cfg import OBSERVATION_HISTORY
from sbal_isaac.robot_cfg import SYSTEM_CONFIG

NUM_ENVS = 8
DISK, ROD = 0, 1  # joint order
OBSERVATION_SIZE = 8  # numbers the policy sees per remembered control step
# Randomization used in these tests. It is switched on here, whatever env_cfg.py has as default.
ROD_MASS_RANGE = (0.8, 1.2)
FRICTION_RANGE = (0.3, 3.0)
TORQUE_GAIN_RANGE = (0.9, 1.1)
COGGING_AMPLITUDE_RANGE = (0.005, 0.015)  # [Nm]
CAMERA_DELAY_STEPS = (2, 6)


@pytest.fixture(scope="module")
def env():
    """Create the environment once for all tests in this file."""
    cfg = env_cfg.DiskRodEnvCfg()
    cfg.scene.num_envs = NUM_ENVS
    cfg.sim.device = "cpu"
    for reset in (cfg.events.reset_disk, cfg.events.reset_rod):
        reset.params["position_range"] = (-0.3, 0.3)  # start near upright, so the rod falls without torque
    cfg.events.reset_hanging.params["share"] = 0.0
    cfg.events.rod_mass.params["mass_distribution_params"] = ROD_MASS_RANGE
    cfg.events.friction.params["friction_distribution_params"] = FRICTION_RANGE
    cfg.actions.motor_torque.gain_range = TORQUE_GAIN_RANGE
    cfg.actions.motor_torque.cogging_amplitude_range = COGGING_AMPLITUDE_RANGE
    cfg.observations.policy.sensors.delay_min_lag = CAMERA_DELAY_STEPS[0]
    cfg.observations.policy.sensors.delay_max_lag = CAMERA_DELAY_STEPS[1]
    environment = gym.make("Sbal-Disk-Rod", cfg=cfg)
    yield environment
    environment.close()


def robot_data(env):
    """Return the simulation data of the robot."""
    return env.unwrapped.scene["robot"].data


def run(env, action_value: float, steps: int = 5) -> tuple[torch.Tensor, torch.Tensor]:
    """Reset and apply a constant action.

    Returns:
        The change of alpha_dot and the motor torque at the end [Nm], each of shape ``(NUM_ENVS,)``.
    """
    torch.manual_seed(0)  # same random start state and motor parameters on every call
    env.reset()
    start = robot_data(env).joint_vel.torch[:, DISK].clone()
    action = torch.full((NUM_ENVS, 1), action_value, device=env.unwrapped.device)
    for _ in range(steps):
        env.step(action)
    data = robot_data(env)
    return data.joint_vel.torch[:, DISK] - start, data.applied_torque.torch[:, DISK].clone()


def test_observation(env) -> None:
    """The policy sees eight finite numbers per remembered step; sine and cosine lie on the unit circle."""
    obs, _ = env.reset()
    # per step: [sin alpha, cos alpha, alpha_dot, sin beta, cos beta, beta_dot, rod seen, last command]
    policy_obs = obs["policy"]
    assert policy_obs.shape == (NUM_ENVS, OBSERVATION_HISTORY * OBSERVATION_SIZE)
    assert torch.isfinite(policy_obs).all()
    steps = policy_obs.reshape(NUM_ENVS, OBSERVATION_HISTORY, OBSERVATION_SIZE)
    for sin, cos in ((0, 1), (3, 4)):
        assert torch.allclose(steps[..., sin] ** 2 + steps[..., cos] ** 2, torch.ones_like(steps[..., 0]), atol=1e-5)


def test_observation_history(env) -> None:
    """The newest step comes last and holds the limited command given one step earlier."""
    env.reset()
    for command in (0.1, 0.2, 50.0):  # the last one is far beyond the largest torque
        obs, *_ = env.step(torch.full((NUM_ENVS, 1), command, device=env.unwrapped.device))
    steps = obs["policy"].reshape(NUM_ENVS, OBSERVATION_HISTORY, OBSERVATION_SIZE)
    assert torch.allclose(steps[:, -3:, 7], torch.tensor([0.1, 0.2, 1.0]).expand(NUM_ENVS, 3))


def test_critic_sees_true_state(env) -> None:
    """The critic gets angles, speeds, last command and friction, exact and without delay."""
    env.reset()
    for _ in range(5):
        obs, *_ = env.step(torch.full((NUM_ENVS, 1), 0.3, device=env.unwrapped.device))
    critic = obs["critic"]  # [sin alpha, sin beta, cos alpha, cos beta, alpha_dot, beta_dot, command, 2 x friction]
    assert critic.shape == (NUM_ENVS, 9)
    data = robot_data(env)
    assert torch.allclose(critic[:, 0:2], torch.sin(data.joint_pos.torch), atol=1e-5)
    assert torch.allclose(critic[:, 2:4], torch.cos(data.joint_pos.torch), atol=1e-5)
    assert torch.allclose(critic[:, 4:6], data.joint_vel.torch, atol=1e-5)
    assert torch.allclose(critic[:, 6], torch.full((NUM_ENVS,), 0.3))
    low, high = (math.log(x) for x in FRICTION_RANGE)
    assert (critic[:, 7:9] >= low - 1e-3).all() and (critic[:, 7:9] <= high + 1e-3).all()
    assert critic[:, 7:9].abs().max() > 0.01  # the friction is randomized, so not all at the nominal value


def test_sensor_noise_follows_the_reward(env) -> None:
    """The sensor disturbances grow while the episodes earn enough, shrink when they earn too little."""
    unwrapped = env.unwrapped
    policy = unwrapped.observation_manager.cfg.policy  # the copy the observations are computed from
    sums = unwrapped.reward_manager._episode_sums["rod_upright"]
    step, interval = env_cfg.SENSOR_NOISE_STEP, env_cfg.SENSOR_NOISE_INTERVAL
    steps_before, sums_before = unwrapped.common_step_counter, sums.clone()
    no_torque = torch.zeros(NUM_ENVS, 1, device=unwrapped.device)

    def share_after(reward: float, counter: int) -> float:
        """Let all episodes end with the given reward per second at the given training step."""
        sums[:] = reward * unwrapped.max_episode_length_s
        unwrapped.common_step_counter = counter
        unwrapped.curriculum_manager.compute()
        return unwrapped.curriculum_manager._curriculum_state["sensor_noise"]["share"]

    def encoder_error() -> torch.Tensor:
        """Step once and return the largest difference of measured and true disk speed."""
        env.step(no_torque)
        term = sensors_term(env)
        measured = term.func(unwrapped, **term.params)
        return (measured[:, 2] - robot_data(env).joint_vel.torch[:, DISK]).abs().max()

    try:
        assert encoder_error() < 1e-5  # no noise at the start
        counter = 10 * interval
        assert share_after(0.95, counter) == pytest.approx(step)  # good enough: grows
        assert share_after(0.95, counter + 1) == pytest.approx(step)  # but only once per interval
        sensors = policy.sensors.params
        assert sensors["encoder_speed_noise_std"] == pytest.approx(step * env_cfg.ENCODER_SPEED_NOISE)
        assert sensors["angle_noise_std"] == pytest.approx(step * env_cfg.CAMERA_ANGLE_NOISE)
        assert sensors["frame_loss_prob"] == pytest.approx(step * env_cfg.CAMERA_FRAME_LOSS)
        offset = sensors["angle_offset_range"]
        assert offset == pytest.approx(tuple(step * x for x in env_cfg.CAMERA_ANGLE_OFFSET_RANGE))
        unwrapped.common_step_counter = counter + 1  # keep the next step inside the interval
        assert encoder_error() > 1e-5  # the observation itself is off now
        assert share_after(0.80, counter + 2 * interval) == pytest.approx(step)  # in between: stays
        assert share_after(0.50, counter + 4 * interval) == pytest.approx(0.0)  # too little: shrinks
    finally:
        sums[:] = sums_before
        unwrapped.common_step_counter = steps_before


def test_positive_action_turns_disk_counter_clockwise(env) -> None:
    """A positive torque must increase alpha_dot, a negative one decrease it."""
    assert (run(env, 1.0)[0] - run(env, 0.0)[0] > 0).all()
    assert (run(env, -1.0)[0] - run(env, 0.0)[0] < 0).all()


def test_torque_is_limited(env) -> None:
    """An action far beyond 1 must act like 1, and the torque must stay within gain error and cogging."""
    speed_at_limit, _ = run(env, 1.0)
    speed_beyond, torque_beyond = run(env, 50.0)
    assert torch.allclose(speed_at_limit, speed_beyond, atol=1e-4)
    assert (torque_beyond.abs() <= TORQUE_GAIN_RANGE[1] * env_cfg.TORQUE_MAX + COGGING_AMPLITUDE_RANGE[1]).all()


def test_cogging_acts_without_command(env) -> None:
    """With zero command the motor still applies the cogging torque, and nothing more."""
    _, torque = run(env, 0.0)
    assert (torque.abs() <= COGGING_AMPLITUDE_RANGE[1]).all()
    assert torque.abs().max() > 0


def test_physics_is_randomized(env) -> None:
    """Mass and friction must differ between environments and stay inside their ranges."""
    data = robot_data(env)
    rod_mass = data.body_mass.torch[:, env.unwrapped.scene["robot"].body_names.index("rod")]
    nominal = SYSTEM_CONFIG["rod"]["mass"]
    low, high = ROD_MASS_RANGE
    assert rod_mass.min() >= low * nominal - 1e-6 and rod_mass.max() <= high * nominal + 1e-6
    assert rod_mass.max() - rod_mass.min() > 0

    rod_friction = data.joint_viscous_friction_coeff.torch[:, ROD]
    nominal = SYSTEM_CONFIG["rod"]["friction_beta"]
    low, high = FRICTION_RANGE
    assert rod_friction.min() >= low * nominal * 0.999 and rod_friction.max() <= high * nominal * 1.001
    assert rod_friction.max() - rod_friction.min() > 0


def test_energy_reward(env) -> None:
    """The energy reward must be 0 for a hanging rod and 1 for an upright one, both at rest."""
    unwrapped = env.unwrapped
    robot = unwrapped.scene["robot"]
    env.reset()
    asset_cfg = unwrapped.reward_manager.get_term_cfg("rod_energy").params["asset_cfg"]
    joint_pos = torch.zeros(NUM_ENVS, 2)
    joint_pos[: NUM_ENVS // 2, ROD] = torch.pi  # first half hangs, second half stands
    robot.write_joint_position_to_sim_index(position=joint_pos)
    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros(NUM_ENVS, 2))
    reward = mdp.pendulum_energy(unwrapped, asset_cfg)
    assert torch.allclose(reward[: NUM_ENVS // 2], torch.zeros(NUM_ENVS // 2), atol=1e-4)
    assert torch.allclose(reward[NUM_ENVS // 2 :], torch.ones(NUM_ENVS // 2), atol=1e-4)


def test_centered_reward(env) -> None:
    """A standing rod must earn the centered reward with the hinge on top, and none with the hinge far to the side."""
    unwrapped = env.unwrapped
    robot = unwrapped.scene["robot"]
    env.reset()
    term = unwrapped.reward_manager.get_term_cfg("rod_standing_centered")
    joint_pos = torch.zeros(NUM_ENVS, 2)
    joint_pos[NUM_ENVS // 2 :, DISK] = 1.0  # second half: disk turned by 1 rad, rod still upright in the world
    joint_pos[NUM_ENVS // 2 :, ROD] = -1.0
    robot.write_joint_position_to_sim_index(position=joint_pos)
    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros(NUM_ENVS, 2))
    reward = mdp.standing_centered(unwrapped, **term.params)
    assert torch.allclose(reward[: NUM_ENVS // 2], torch.ones(NUM_ENVS // 2), atol=1e-4)
    assert (reward[NUM_ENVS // 2 :] < 1e-4).all()


def test_some_start_hanging(env) -> None:
    """With a share of 1 every chosen robot must be put at alpha = pi, beta = 0, at rest."""
    unwrapped = env.unwrapped
    env.reset()
    asset_cfg = unwrapped.event_manager.get_term_cfg("reset_hanging").params["asset_cfg"]
    chosen = torch.arange(NUM_ENVS // 2, device=unwrapped.device)
    mdp.reset_some_to_hanging(unwrapped, chosen, share=1.0, asset_cfg=asset_cfg)
    data = robot_data(env)
    expected = torch.tensor([torch.pi, 0.0]).repeat(len(chosen), 1)
    assert torch.allclose(data.joint_pos.torch[chosen], expected, atol=1e-5)
    assert torch.allclose(data.joint_vel.torch[chosen], torch.zeros_like(expected), atol=1e-6)
    assert not torch.allclose(data.joint_pos.torch[NUM_ENVS // 2 :, DISK], torch.full((NUM_ENVS // 2,), torch.pi))


def test_fallen_rod_ends_episode(env) -> None:
    """Only a rod that stood before may end the episode by falling, and that costs the penalty."""
    unwrapped = env.unwrapped
    robot = unwrapped.scene["robot"]
    upright = torch.zeros(NUM_ENVS, 2, device=unwrapped.device)
    sideways = upright.clone()
    sideways[:, ROD] = math.pi / 2
    at_rest = torch.zeros_like(upright)
    no_torque = torch.zeros(NUM_ENVS, 1, device=unwrapped.device)

    def step_from(position: torch.Tensor) -> torch.Tensor:
        """Place the robots, step once and return the reward."""
        robot.write_joint_position_to_sim_index(position=position)
        robot.write_joint_velocity_to_sim_index(velocity=at_rest)
        return env.step(no_torque)[1]

    # a rod that never stood may lie sideways
    env.reset()
    step_from(sideways)
    assert not unwrapped.termination_manager.get_term("rod_fell").any()

    # hold all rods upright for longer than STANDS_TIME, then drop the first one
    env.reset()
    for _ in range(round(env_cfg.STANDS_TIME / unwrapped.step_dt) + 5):
        step_from(upright)
    assert not unwrapped.termination_manager.get_term("rod_fell").any()
    position = upright.clone()
    position[0] = sideways[0]
    reward = step_from(position)
    fell = unwrapped.termination_manager.get_term("rod_fell")
    assert fell[0] and not fell[1:].any()
    assert reward[0] < reward[1:].min() - 0.9 * env_cfg.FALL_PENALTY

    # the reset has cleared the memory: the first rod may lie sideways again
    step_from(position)
    assert not unwrapped.termination_manager.get_term("rod_fell")[0]


def test_too_fast_joint_ends_episode(env) -> None:
    """A joint above the speed limit ends the episode of that robot only."""
    unwrapped = env.unwrapped
    env.reset()
    robot = unwrapped.scene["robot"]
    velocity = torch.zeros(NUM_ENVS, 2, device=unwrapped.device)
    velocity[0, DISK] = 2 * env_cfg.SPEED_MAX
    robot.write_joint_velocity_to_sim_index(velocity=velocity)
    env.step(torch.zeros(NUM_ENVS, 1, device=unwrapped.device))
    too_fast = unwrapped.termination_manager.get_term("too_fast")
    assert too_fast[0] and not too_fast[1:].any()


def sensors_term(env):
    """Return the configuration of the observation term ``sensors`` that the environment computes from."""
    manager = env.unwrapped.observation_manager
    return manager._group_obs_term_cfgs["policy"][manager.active_terms["policy"].index("sensors")]


def test_camera_speed_is_difference_of_angles(env) -> None:
    """The rod speed of the camera is the difference of two successive measured angles over the time step."""
    unwrapped = env.unwrapped
    term = sensors_term(env)
    torque = torch.full((NUM_ENVS, 1), 0.3, device=unwrapped.device)
    env.reset()
    env.step(torque)
    before = term.func(unwrapped, **term.params)  # a second call in the same step repeats the frame
    env.step(torque)
    now = term.func(unwrapped, **term.params)
    turned = torch.atan2(now[:, 3], now[:, 4]) - torch.atan2(before[:, 3], before[:, 4])
    turned = torch.atan2(torch.sin(turned), torch.cos(turned))
    alive = unwrapped.episode_length_buf > 1  # an episode that just started has no frame before
    assert alive.any()
    assert torch.allclose(now[alive, 5], turned[alive] / unwrapped.step_dt, atol=1e-3)
    assert (now[alive, 5].abs() > 1e-3).any()


def test_lost_frame_repeats_the_rod(env) -> None:
    """Without a new frame the rod values stay, the disk values go on, and the next speed spans the gap."""
    unwrapped = env.unwrapped
    term = sensors_term(env)
    torque = torch.full((NUM_ENVS, 1), 0.3, device=unwrapped.device)
    env.reset()
    env.step(torque)
    seen = term.func(unwrapped, **term.params)
    max_frames = term.params["frame_loss_max_frames"]
    try:
        term.params["frame_loss_prob"] = 1.0
        term.params["frame_loss_max_frames"] = 1
        for _ in range(2):
            env.step(torque)
        lost = term.func(unwrapped, **term.params)
    finally:
        term.params["frame_loss_prob"] = 0.0
        term.params["frame_loss_max_frames"] = max_frames
    env.step(torque)
    found = term.func(unwrapped, **term.params)
    alive = unwrapped.episode_length_buf > 3  # no reset in between
    assert alive.any()
    assert torch.equal(lost[alive, 3:6], seen[alive, 3:6])
    assert (seen[alive, 6] == 1).all() and (lost[alive, 6] == 0).all() and (found[alive, 6] == 1).all()
    assert (lost[alive, 2] - seen[alive, 2]).abs().min() > 1e-3  # the disk speeds up under the torque
    turned = torch.atan2(found[:, 3], found[:, 4]) - torch.atan2(seen[:, 3], seen[:, 4])
    turned = torch.atan2(torch.sin(turned), torch.cos(turned))
    assert torch.allclose(found[alive, 5], turned[alive] / (3 * unwrapped.step_dt), atol=1e-3)


def test_frames_are_lost_in_a_row(env) -> None:
    """One loss lasts one to three frames without a gap, and not every loss has the same length."""
    unwrapped = env.unwrapped
    term = sensors_term(env)
    torque = torch.zeros((NUM_ENVS, 1), device=unwrapped.device)
    env.reset()
    env.step(torque)
    max_frames = term.params["frame_loss_max_frames"]
    seen = []
    try:
        term.params["frame_loss_max_frames"] = 3
        for step in range(5):
            term.params["frame_loss_prob"] = 1.0 if step == 0 else 0.0
            env.step(torque)
            seen.append(term.func(unwrapped, **term.params)[:, 6])
    finally:
        term.params["frame_loss_prob"] = 0.0
        term.params["frame_loss_max_frames"] = max_frames
    seen = torch.stack(seen, dim=1)  # (envs, steps)
    lost_frames = (seen == 0).sum(dim=1)
    assert lost_frames.min() >= 1 and lost_frames.max() <= 3
    assert len(lost_frames.unique()) >= 2
    assert (seen.diff(dim=1) >= 0).all()  # once the rod is seen again it stays seen
    assert (seen[:, 3:] == 1).all()


def test_disk_and_rod_have_the_same_delay(env) -> None:
    """The policy gets the whole measurement of one earlier frame, the disk as old as the rod."""
    unwrapped = env.unwrapped
    term = sensors_term(env)
    lags = unwrapped.observation_manager._group_obs_term_delay_buffer["policy"]["sensors"].time_lags
    torque = torch.full((NUM_ENVS, 1), 0.3, device=unwrapped.device)
    env.reset()
    frames = []
    for _ in range(CAMERA_DELAY_STEPS[1] + 3):
        obs, *_ = env.step(torque)
        frames.append(term.func(unwrapped, **term.params))
    assert (unwrapped.episode_length_buf > CAMERA_DELAY_STEPS[1]).all()  # no reset in between
    assert lags.min() >= CAMERA_DELAY_STEPS[0] and lags.max() <= CAMERA_DELAY_STEPS[1]
    newest = obs["policy"].reshape(NUM_ENVS, OBSERVATION_HISTORY, OBSERVATION_SIZE)[:, -1, :7]
    for env_id, lag in enumerate(lags.tolist()):
        assert torch.allclose(newest[env_id], frames[-1 - lag][env_id], atol=1e-5)
        assert not torch.allclose(newest[env_id, :3], frames[-1][env_id, :3], atol=1e-4)  # the disk is old too
