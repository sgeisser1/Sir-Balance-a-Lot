# PPO

Proximal Policy Optimization: the learning algorithm we use, as implemented in `rsl_rl`.
Our settings are in [agent_cfg.py](../isaac/src/sbal_isaac/agent_cfg.py).

## In three lines
- Try actions, see which worked better than expected, make those more likely.
- Change the policy only a little per update. Large jumps destroy what was learned.
- "Proximal" means exactly that: stay close to the old policy.

## The loop
![The PPO loop](images/ppo_loop.png)

The numbers are the nine steps of the video.

| Network | Input | Output | Job |
|---|---|---|---|
| **Actor** (the policy) | observation | which action to take | acts. Only this one runs on the real robot. |
| **Critic** | observation | one number $V(s)$ | estimates the reward still to come. Only helps training. |

## Where states and actions are defined
Not in the PPO settings. They belong to the task, in [env_cfg.py](../isaac/src/sbal_isaac/env_cfg.py).

| What | Where | Ours |
|---|---|---|
| Observation (what the actor sees) | `ObservationsCfg.PolicyCfg`, one `ObsTerm` per entry | $\sin\alpha, \cos\alpha, \dot\alpha, \sin\beta, \cos\beta, \dot\beta$ = 6 numbers |
| Action (what the actor sets) | `ActionsCfg`, one term per actuator | motor torque = 1 number in $[-1, 1]$, times `TORQUE_MAX` = 0.2 Nm |
| The functions behind the terms | [mdp.py](../isaac/src/sbal_isaac/mdp.py) or `isaaclab.envs.mdp` | `joint_pos_sin_cos`, `camera_rod_state`, `MotorTorqueAction` |
| Reward | `RewardsCfg` | upright, hinge on top, torque, speed, fallen |

The network sizes follow by themselves: 6 inputs, 1 output.
The simulation knows the full state $[\alpha, \dot\alpha, \beta, \dot\beta]$. The actor only gets the observation, which may be noisy or delayed.

## The policy: discrete and continuous
![Discrete and continuous policy](images/ppo_policy.png)

| | Discrete (the video) | Continuous (ours) |
|---|---|---|
| Actor output | one probability per action | the mean $\mu(s)$ |
| Spread | given by the probabilities | $\sigma$: one learned number per action |
| Pick an action | draw from the probabilities | draw $a \sim \mathcal{N}(\mu(s), \sigma^2)$ |
| $\pi(a \mid s)$ | probability | density $\frac{1}{\sigma\sqrt{2\pi}} \exp\left(-\frac{(a-\mu(s))^2}{2\sigma^2}\right)$ |
| After training | most likely action | $\mu(s)$, no noise |

**About $\sigma$ in `rsl_rl`:**
- It is not an output of the network. It is one extra trainable number per action, so one number for us.
- It is the same in every state. Only $\mu$ depends on the state.
- It starts at `init_std` and is trained by the same loss as the actor. The log prints it as *Mean action std*.
- It is the exploration. The entropy bonus pushes it up, the advantage pulls it down once the policy is sure.
- Alternative: `HeteroscedasticGaussianDistributionCfg` lets the network output $\sigma(s)$ too. Not needed here.

## Formulas
| Step | Name | Formula | Settings |
|---|---|---|---|
| 4 | Return | $R_t = r_t + \gamma r_{t+1} + \gamma^2 r_{t+2} + \dots$ | `gamma` |
| 5 | Advantage | $A_t = R_t - V(s_t)$ | |
| 5 | GAE (what `rsl_rl` uses) | $A_t = \delta_t + (\gamma\lambda)\delta_{t+1} + (\gamma\lambda)^2\delta_{t+2} + \dots$ with $\delta_t = r_t + \gamma V(s_{t+1}) - V(s_t)$ | `gamma`, `lam` |
| 6 | Critic loss | $L^{V} = \big(V(s_t) - R_t\big)^2$ | `value_loss_coef` |
| 7 | Ratio | $r_t = \dfrac{\pi_{new}(a_t \mid s_t)}{\pi_{old}(a_t \mid s_t)}$ | |
| 7 | Clipped objective | $L^{CLIP} = \min\big(r_t A_t,\ \operatorname{clip}(r_t, 1-\varepsilon, 1+\varepsilon)\, A_t\big)$ | `clip_param` = $\varepsilon$ |
| 7 | Entropy | $H = \ln\left(\sigma\sqrt{2\pi e}\right)$ | `entropy_coef` |
| | Total, minimized | $L = -L^{CLIP} + c_V L^{V} - c_H H$ | |

The letter $r_t$ is used twice: in steps 4 and 5 it is the **reward**, in step 7 it is the **ratio**.

## Example: return and advantage
Four steps, $\gamma = 0.9$, then the episode ends. Work backwards: $R_t = r_t + \gamma R_{t+1}$.

| $t$ | reward $r_t$ | return $R_t$ | critic said $V(s_t)$ | advantage $A_t = R_t - V$ | Meaning |
|---|---|---|---|---|---|
| 0 | 1 | $1 + 0.9 \cdot 1.9 = 2.71$ | 2.5 | $+0.21$ | better than expected: more likely |
| 1 | 1 | $1 + 0.9 \cdot 1 = 1.9$ | 2.0 | $-0.10$ | slightly worse: a bit less likely |
| 2 | 1 | $1 + 0.9 \cdot 0 = 1$ | 1.2 | $-0.20$ | worse: less likely |
| 3 | 0 | $0$ | 0.5 | $-0.50$ | much worse: less likely |

![Discount](images/ppo_gamma.png)

$\lambda$ of GAE: $\lambda = 1$ gives $A_t = R_t - V(s_t)$ (trusts the measured rewards, noisy). $\lambda = 0$ gives $A_t = \delta_t$ (trusts the critic after one step, biased).

## Example: the ratio
Old policy: $\mu = 0.30$, $\sigma = 0.25$. The sampled action was $a = 0.05$.

| | $\mu$ | density at $a = 0.05$ | ratio $r$ |
|---|---|---|---|
| old | 0.30 | 0.97 | 1 |
| new, moved towards $a$ | 0.25 | 1.16 | $1.16 / 0.97 = 1.2$ |
| new, moved away from $a$ | 0.35 | 0.78 | $0.78 / 0.97 = 0.8$ |

- $r$ is a quotient of two densities. Both are positive, so **$r$ is always positive**.
- $r = 1$: unchanged. $r = 1.2$: the action is now 20 % more likely. $r = 0.8$: 20 % less likely.
- Here a shift of $\mu$ by 0.05 (0.01 Nm) already reaches the edge of the allowed band.

## The clipped objective
![Clipped objective](images/ppo_clip.png)

**The negative part.** $r$ is never negative. Only the product $r \cdot A$ is negative, and only because $A$ is.
The clip acts on $r$ alone, before the multiplication:

$$\operatorname{clip}(r,\ 0.8,\ 1.2) \cdot A$$

So for a bad action the limit is still there. The sign of $A$ only flips which side of the band is flat.

Insert numbers, $\varepsilon = 0.2$:

| $A$ | $r$ | What happened | $r \cdot A$ | $\operatorname{clip}(r) \cdot A$ | $L$ = min | |
|---|---|---|---|---|---|---|
| $+1$ | 1.5 | good action got more likely: right direction, too far | $1.5$ | $1.2$ | $1.2$ | capped |
| $+1$ | 0.5 | good action got less likely: wrong direction | $0.5$ | $0.8$ | $0.5$ | not capped |
| $-1$ | 0.5 | bad action got less likely: right direction, too far | $-0.5$ | $-0.8$ | $-0.8$ | capped |
| $-1$ | 1.5 | bad action got more likely: wrong direction | $-1.5$ | $-1.2$ | $-1.5$ | not capped |

Row 3 is the flat piece on the negative side: $-0.8$ is smaller than $-0.5$, so the $\min$ picks the clipped value.

- **Capped = flat = zero slope.** The update gets nothing for pushing further. That is the limit.
- **Not capped = full slope.** A step in the wrong direction is always corrected with full force.
- The $\min$ picks the more pessimistic value. Gain is limited, loss is not.

In the video's plot the x-axis is $r \cdot A$. With $A = -1$ this is $-r$, so the left half is the mirrored $r$-axis:
left of $-1.2$ means $r > 1.2$, between $-0.8$ and $0$ means $r < 0.8$.
The video minimizes $-L^{CLIP}$, which is the same as maximizing $L^{CLIP}$.

## Learning rate schedule
`rsl_rl` has no step, linear or cosine schedule as in supervised learning. It has two modes:

| `schedule` | What it does |
|---|---|
| `"adaptive"` (ours) | measures after each mini-batch how much the policy changed (KL divergence) and adjusts |
| `"fixed"` | keeps `learning_rate` constant |

The adaptive rule, with `desired_kl` = 0.01:

| Measured KL | Meaning | Learning rate |
|---|---|---|
| above $2 \cdot$ `desired_kl` = 0.02 | policy changed too much | divide by 1.5 (not below 1e-5) |
| below `desired_kl` $/\,2$ = 0.005 | policy barely changed | multiply by 1.5 (not above 1e-2) |
| in between | fine | keep |

Why not a fixed decay: in RL the data changes with the policy, so there is no fixed plan for when small steps are right.
`learning_rate` is therefore only the start value. Steer with `desired_kl` instead.

## Settings
All in [agent_cfg.py](../isaac/src/sbal_isaac/agent_cfg.py), with a comment on each.

| Group | Setting | Ours | More / higher means | Try |
|---|---|---|---|---|
| Networks | `actor.hidden_dims` | `[32, 32]` | can learn harder tasks, slower | `[64, 64]` |
| | `critic.hidden_dims` | `[32, 32]` | same. May be larger than the actor. | `[128, 128]` |
| | `activation` | `elu` | | `tanh`, `relu` |
| | `obs_normalization` | `False` | `True` scales observations to a similar size | `True` |
| Exploration | `init_std` | 1.0 | more random actions at the start | 0.5 |
| | `entropy_coef` | 0.005 | explores longer; too high never settles | 0 to 0.01 |
| Update size | `desired_kl` | 0.01 | faster, less stable | 0.005, 0.02 |
| | `learning_rate` | 1e-3 | start value only (adaptive) | 3e-4 |
| | `clip_param` | 0.2 | wider allowed band | 0.1 to 0.3 |
| | `max_grad_norm` | 1.0 | weaker protection against huge steps | rarely changed |
| Data | `num_envs` (task) | 4096 | more data per iteration | fewer if memory is short |
| | `num_steps_per_env` | 16 | sees more of what follows an action | 24 to 64 |
| | `num_learning_epochs` | 5 | uses the data harder | 3 to 8 |
| | `num_mini_batches` | 4 | more, smaller gradient steps | 4 to 8 |
| | `max_iterations` | 300 | longer training | more while the curve rises |
| Looking ahead | `gamma` | 0.99 | looks further ahead | 0.995 |
| | `lam` | 0.95 | trusts rewards more, the critic less | 0.9 to 0.98 |
| Critic | `value_loss_coef` | 1.0 | critic loss weighs more | |
| | `use_clipped_value_loss` | `True` | limits the change of $V$ per update | |

## What to change first
1. One setting at a time, and the same `seed` to compare.
2. Rewards and observations in [env_cfg.py](../isaac/src/sbal_isaac/env_cfg.py) usually matter more than PPO settings.
3. Then: `obs_normalization`, network size, `num_steps_per_env`, `gamma`.
4. `desired_kl` and clip only if training is unstable.

For one run, without editing the file (see [hydra.md](hydra.md)):

```bash
uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod \
    agent.actor.hidden_dims="[64, 64]" agent.algorithm.entropy_coef=0.01
```

## Reading the log
| Sign | Likely cause |
|---|---|
| Episode length rises, then collapses, again and again | updates too large: lower `desired_kl` |
| *Mean action std* shrinks fast, result stays poor | stopped exploring too early: raise `entropy_coef` |
| *Mean action std* never shrinks | `entropy_coef` too high, or the reward does not tell good from bad |
| Value loss stays high | critic too small, or rewards of very different sizes |

## References
- J. Schulman, F. Wolski, P. Dhariwal, A. Radford, O. Klimov: *Proximal Policy Optimization Algorithms*, 2017. <https://arxiv.org/abs/1707.06347>
- J. Schulman, P. Moritz, S. Levine, M. Jordan, P. Abbeel: *High-Dimensional Continuous Control Using Generalized Advantage Estimation*, 2016. <https://arxiv.org/abs/1506.02438>
- N. Rudin, D. Hoeller, P. Reist, M. Hutter: *Learning to Walk in Minutes Using Massively Parallel Deep Reinforcement Learning*, 2022 (the origin of `rsl_rl`). <https://arxiv.org/abs/2109.11978>
- `rsl_rl` source: <https://github.com/leggedrobotics/rsl_rl>
