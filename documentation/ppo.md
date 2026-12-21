# PPO

Proximal Policy Optimization: the learning algorithm we use, as implemented in `rsl_rl`.
Our settings are in [agent_cfg.py](../isaac/src/sbal_isaac/agent_cfg.py).

## The idea
- Try actions, see which worked better than expected, make those more likely.
- Change the policy only a little per update. Large jumps destroy what was learned.
- "Proximal" means exactly that: stay close to the old policy.

## Two networks
| Network | Input | Output | Job |
|---|---|---|---|
| **Actor** (the policy) | observation | which action to take | acts. Only this one runs on the real robot. |
| **Critic** | observation | one number $V(s)$ | estimates the reward still to come from here. Only helps training. |

## Discrete and continuous actions
| | Discrete (the video: left, right, up, down) | Continuous (ours: motor torque) |
|---|---|---|
| Actor output | one probability per action | the mean $\mu(s)$ of a normal distribution |
| Spread | given by the probabilities | a standard deviation $\sigma$: one learned number per action, the same in every state |
| Pick an action | draw from the probabilities | draw $a \sim \mathcal{N}(\mu(s), \sigma^2)$ |
| "Probability" of the action | $\pi(a \mid s)$ | density $\pi(a \mid s) = \frac{1}{\sigma\sqrt{2\pi}} \exp\left(-\frac{(a-\mu(s))^2}{2\sigma^2}\right)$ |
| After training | take the most likely action | take $\mu(s)$, no noise |

Everything else in PPO is the same for both.
$\sigma$ is the exploration: it starts at `init_std` and shrinks as the policy gets sure. The log prints it as *Mean action std*.

## One iteration, step by step
The step numbers follow the video.

**1, 2. Create actor and critic.** Small networks with random weights.

**3. Collect data.** Every copy of the task runs `num_steps_per_env` steps with the current policy.
Stored per step: observation, action, its log-probability, reward, critic value.
Ours: 4096 copies × 16 steps = 65 536 samples.

**4. Rewards to go.** How much reward followed after step $t$, with later rewards counting less:

$$R_t = r_t + \gamma r_{t+1} + \gamma^2 r_{t+2} + \dots$$

**5. Advantage.** Was the action better or worse than the critic expected?

$$A_t = R_t - V(s_t)$$

- $A_t > 0$: better than expected. Make this action more likely.
- $A_t < 0$: worse than expected. Make it less likely.

`rsl_rl` uses a smoother version, *generalized advantage estimation* (GAE). With $\delta_t = r_t + \gamma V(s_{t+1}) - V(s_t)$:

$$A_t = \delta_t + (\gamma\lambda)\,\delta_{t+1} + (\gamma\lambda)^2\,\delta_{t+2} + \dots$$

$\lambda = 1$ gives the formula above (little bias, noisy). $\lambda = 0$ trusts the critic after one step (less noise, more bias).

**6. Train the critic.** Move $V(s_t)$ towards the observed return:

$$L^{V} = \big(V(s_t) - R_t\big)^2$$

**7. Train the actor.** With the probability ratio

$$r_t = \frac{\pi_{new}(a_t \mid s_t)}{\pi_{old}(a_t \mid s_t)}$$

maximize the clipped objective ($\varepsilon$ = `clip_param` = 0.2):

$$L^{CLIP} = \min\Big(r_t A_t,\ \operatorname{clip}(r_t,\ 1-\varepsilon,\ 1+\varepsilon)\, A_t\Big)$$

$r_t = 1$ means "unchanged", $r_t = 1.2$ means "this action is now 20 % more likely".

**8. Repeat 6 and 7** on the same data: `num_learning_epochs` passes, each split into `num_mini_batches` parts.

**9. Repeat 3 to 8** with fresh data: `max_iterations` times.

## The clipped objective
![Clipped objective](ppo_clip.png)

Left: $L$ over the ratio $r$. Right: the same, drawn over $r \cdot A$ as in the video.

Read the left plot first. The grey band is the allowed change, $0.8 \le r \le 1.2$.

| | What we want | Inside the band | Moved in the right direction, past the band | Moved in the wrong direction |
|---|---|---|---|---|
| **Good action** ($A > 0$, green) | raise $r$ | $L = rA$, rises with $r$ | flat at $1.2A$: no extra gain | $L = rA$, keeps falling: full penalty |
| **Bad action** ($A < 0$, red) | lower $r$ | $L = rA$, rises as $r$ drops | flat at $0.8A$: no extra gain | $L = rA$, keeps falling: full penalty |

Why: the $\min$ always takes the more pessimistic of the two values.
- Flat means zero slope, so no push. The update stops rewarding a change once it is 20 % large.
- A mistake is never capped. If an update made a bad action more likely, the full slope pushes it back.

**The negative half of the video's plot.** There $A = -1$, so the x-axis is $rA = -r$:
- left of $-1.2$: $r > 1.2$, the bad action became more likely. $L = -r$ falls without limit. Not capped.
- between $-1.2$ and $-0.8$: inside the band, $L = -r$.
- between $-0.8$ and $0$: $r < 0.8$, the bad action already became 20 % less likely. $L$ stays at $-0.8$. Capped.

So the flat piece on the negative side is not "bad": it is the point where reducing a bad action stops paying off for this update.
The video minimizes $-L^{CLIP}$, which is the same as maximizing $L^{CLIP}$.

## The full loss
`rsl_rl` minimizes

$$L = -L^{CLIP} + c_V\, L^{V} - c_H\, H$$

$H$ is the entropy of the action distribution, for a normal distribution $H = \ln\left(\sigma\sqrt{2\pi e}\right)$.
The term rewards a large $\sigma$ and so keeps the policy exploring.

## Settings
All in [agent_cfg.py](../isaac/src/sbal_isaac/agent_cfg.py). "Ours" is the current value.

### Networks
| Setting | Ours | Meaning | Try |
|---|---|---|---|
| `actor.hidden_dims` | `[32, 32]` | layers and neurons of the actor | `[64, 64]`, `[128, 128]` if it cannot learn the task |
| `critic.hidden_dims` | `[32, 32]` | same for the critic. May be larger than the actor. | `[128, 128]` |
| `activation` | `elu` | nonlinearity between layers | `tanh`, `relu` |
| `obs_normalization` | `False` | scale observations by their running mean and spread | `True` when observations have very different sizes, as ours do (sine and cosine up to 1, speeds of 10 rad/s and more) |

### Exploration
| Setting | Ours | Meaning | Try |
|---|---|---|---|
| `init_std` | 1.0 | $\sigma$ at the start, in action units. 1.0 = the full torque range. | 0.5 for calmer first tries |
| `entropy_coef` | 0.005 | $c_H$: how strongly a large $\sigma$ is rewarded | 0 to 0.01. Higher explores longer; too high never settles. |

### Size of an update
| Setting | Ours | Meaning | Try |
|---|---|---|---|
| `learning_rate` | 1e-3 | step size of the optimizer | 3e-4 if training is unstable |
| `schedule` | `adaptive` | adapts the learning rate so that the policy changes by `desired_kl` per update | `fixed` |
| `desired_kl` | 0.01 | target change per update (KL divergence between old and new policy) | 0.005 calmer, 0.02 faster |
| `clip_param` | 0.2 | $\varepsilon$ in $L^{CLIP}$ | 0.1 to 0.3 |
| `max_grad_norm` | 1.0 | upper limit for the gradient size | rarely changed |

### Data
| Setting | Ours | Meaning | Try |
|---|---|---|---|
| `num_envs` (task) | 4096 | copies running in parallel | fewer if GPU memory is short |
| `num_steps_per_env` | 16 | steps per copy before an update. With 10 ms steps: 0.16 s. | 24 to 64: sees more of what follows an action |
| `num_learning_epochs` | 5 | passes over the data per iteration | 3 to 8 |
| `num_mini_batches` | 4 | parts the data is split into per pass | 4 to 8 |
| `max_iterations` | 300 | length of the training | more, as long as the curve still rises |

### Looking ahead
| Setting | Ours | Meaning | Try |
|---|---|---|---|
| `gamma` | 0.99 | $\gamma$: how much later rewards count. Horizon about $1/(1-\gamma)$ = 100 steps = 1 s. | 0.995 to look 2 s ahead |
| `lam` | 0.95 | $\lambda$ of GAE | 0.9 to 0.98 |

### Critic
| Setting | Ours | Meaning |
|---|---|---|
| `value_loss_coef` | 1.0 | $c_V$: weight of the critic loss |
| `use_clipped_value_loss` | `True` | limits the change of $V$ per update, like the clip for the actor |

## What to change first
1. One setting at a time, and the same `seed` to compare.
2. Rewards and observations in [env_cfg.py](../isaac/src/sbal_isaac/env_cfg.py) usually matter more than PPO settings.
3. Then: `obs_normalization`, network size, `num_steps_per_env`, `gamma`.
4. Learning rate and clip only if training is unstable.

For one run, without editing the file (see [hydra.md](hydra.md)):

```bash
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod \
    agent.actor.hidden_dims="[64, 64]" agent.algorithm.entropy_coef=0.01
```

## Reading the log
| Sign | Likely cause |
|---|---|
| Episode length rises, then collapses, again and again | updates too large: lower `learning_rate` or `desired_kl` |
| *Mean action std* shrinks fast, result stays poor | stopped exploring too early: raise `entropy_coef` |
| *Mean action std* never shrinks | `entropy_coef` too high, or the reward does not tell good from bad |
| Value loss stays high | critic too small, or rewards of very different sizes |

## References
- J. Schulman, F. Wolski, P. Dhariwal, A. Radford, O. Klimov: *Proximal Policy Optimization Algorithms*, 2017. <https://arxiv.org/abs/1707.06347>
- J. Schulman, P. Moritz, S. Levine, M. Jordan, P. Abbeel: *High-Dimensional Continuous Control Using Generalized Advantage Estimation*, 2016. <https://arxiv.org/abs/1506.02438>
- N. Rudin, D. Hoeller, P. Reist, M. Hutter: *Learning to Walk in Minutes Using Massively Parallel Deep Reinforcement Learning*, 2022 (the origin of `rsl_rl`). <https://arxiv.org/abs/2109.11978>
- `rsl_rl` source: <https://github.com/leggedrobotics/rsl_rl>
