# RL algorithms: an overview

The common reinforcement learning algorithms: what kind each is, how it learns step by step,
what it can and cannot do, how it is used on real robots, and how the gap between simulation
and reality is closed. [ppo.md](ppo.md) explains the one we use in detail;
[training_runs.md](training_runs.md) records what we tried on the pendulum.

Contents: [the words](#the-words) · [the four questions](#the-four-questions-that-sort-all-algorithms) ·
[at a glance](#at-a-glance) · [value-based](#1-value-based-learn-q-act-greedily) ·
[policy gradient](#2-policy-gradient-on-policy-improve-the-policy-directly) ·
[off-policy actor-critic](#3-actor-critic-off-policy-reuse-every-step) ·
[model-based](#4-model-based-learn-how-the-world-answers) ·
[without gradients](#5-without-gradients-search-in-the-parameters) ·
[from given data](#6-learning-from-given-data) · [add-ons](#7-add-ons-that-work-with-several-algorithms) ·
[which one when](#which-one-when) · [sim to real](#from-simulation-to-the-real-robot) ·
[our plan](#our-plan-for-the-real-rig) · [references](#references)

## In five lines
- All algorithms answer the same question: which action in which state brings the most reward in the long run?
- They differ mainly in **how often they can reuse a measurement**. That decides where they are used.
- Data is cheap in simulation and expensive on a robot. So simulation mostly uses PPO, real robots mostly use SAC and its relatives.
- Most robots that work today were trained **in simulation only** and transferred with randomization. Learning on the real robot is the exception.
- The algorithm is rarely what makes a transfer work. The model of sensors, motors and delays is.

## The words

| Word | Meaning |
|---|---|
| State $s$, action $a$, reward $r$ | What the robot is in, what it does, the number it gets for it. |
| Policy $\pi(a \mid s)$ | The rule that picks the action. For us a small neural network, the **actor**. |
| Return $G_t = \sum_{k \ge 0} \gamma^k r_{t+k}$ | The reward still to come, later rewards counted less. $\gamma$ is the discount (ours: 0.99). |
| Value $V^\pi(s)$ | Expected return from state $s$ when following $\pi$. "How good is it to be here?" |
| Action value $Q^\pi(s, a)$ | Expected return when taking $a$ in $s$ and following $\pi$ afterwards. "How good is this action here?" Q stands for quality. |
| Advantage $A = Q - V$ | How much better an action is than what the policy does on average. |
| Critic | A network that estimates $V$ or $Q$. It only helps training and does not run on the robot. |
| TD error | "Temporal difference": $r + \gamma V(s') - V(s)$. How much better or worse a step went than the critic expected. Most algorithms learn from this number. |
| Bootstrapping | Using the critic's own estimate of the next state as part of the learning target. Fast, but an error in the critic feeds itself. |
| Replay buffer | A store of past steps $(s, a, r, s')$ from which random batches are drawn for learning. |
| Target network | A slowly updated copy of a critic that provides the learning target, so the critic does not chase itself. |
| Exploration | Trying actions that do not look best yet, to find better ones. |
| Sample efficiency | How few steps in the environment are needed. Not the same as computing time. |
| MDP / POMDP | The problem when the state is fully seen / only partly seen. With unknown friction or a delayed camera ours is a POMDP. |

## The four questions that sort all algorithms

**1. What is learned?**

| Kind | Learns | Policy is |
|---|---|---|
| Value-based | $Q(s, a)$ | "take the action with the largest $Q$" |
| Policy-based | the policy itself | the network output |
| Actor-critic | both | the actor; the critic tells it which way to improve |
| Model-based | a model of the world, usually plus one of the above | planned or learned inside the model |

**2. Whose data may be used?** On-policy algorithms learn only from data of the current policy
and then discard it. Off-policy algorithms learn from any data and keep it in a replay buffer.
Why $Q$ makes off-policy possible: a stored step $(s, a, r, s')$ tells how good the action $a$
was, whoever chose it. $V$ only describes the policy that produced the data, so when the policy
changes, the data is out of date.

**3. Which actions?** Discrete (left, right, nothing) or continuous (a torque). Algorithms with
$\max_a Q(s, a)$ need discrete actions, because with continuous actions that maximum is itself
an optimization problem. Algorithms with an actor network handle continuous actions directly.

**4. Is the policy random or deterministic?** A stochastic policy outputs a distribution (for us
a Gaussian: mean from the network, learned spread) and explores by sampling from it. A
deterministic policy outputs one action and needs noise added from outside to explore. On the
robot both are usually run without noise.

```mermaid
flowchart TD
    RL[Reinforcement learning] --> MF[Model-free]
    RL --> MB[Model-based]
    RL --> GF[Without gradients]
    RL --> DATA[Learning from given data]
    MF --> VB[1 Value-based<br>Q-learning, SARSA, DQN, Rainbow]
    MF --> PG[2 Policy gradient, on-policy<br>REINFORCE, A2C, TRPO, PPO]
    MF --> AC[3 Actor-critic, off-policy<br>DDPG, TD3, SAC, REDQ, DroQ]
    MB --> PLAN[4 Plan with the model<br>MPC, PILCO, PETS, TD-MPC]
    MB --> IMAG[4 Practise in the model<br>Dyna, MBPO, Dreamer]
    GF --> ES[5 CEM, evolution strategies, ARS]
    DATA --> IL[6 Imitation<br>behavior cloning, DAgger, GAIL, AMP]
    DATA --> OFF[6 Offline RL<br>CQL, IQL]
```

## At a glance

| Algorithm | Kind | Actions | Data | Policy | Typical use today |
|---|---|---|---|---|---|
| Q-learning, SARSA | value | discrete | off / on | greedy | teaching, tiny problems |
| DQN, Rainbow | value | discrete | off | greedy | games, discrete decisions |
| REINFORCE | policy | both | on | stochastic | teaching |
| A2C, A3C | actor-critic | both | on | stochastic | baseline |
| TRPO | actor-critic | both | on | stochastic | replaced by PPO |
| **PPO** | actor-critic | both | on | stochastic | **simulation with thousands of parallel robots** |
| DDPG | actor-critic | continuous | off | deterministic | replaced by TD3 and SAC |
| TD3 | actor-critic | continuous | off | deterministic | continuous control with little data |
| **SAC** | actor-critic | continuous | off | stochastic | **learning on a real robot** |
| REDQ, DroQ | actor-critic | continuous | off | stochastic | real robots, fewest steps without a model |
| PILCO, PETS | model, planning | continuous | model | planned | a handful of real trials on small systems |
| MBPO, Dreamer, TD-MPC | model | both | model | learned / planned | very little real data, images |
| CEM, ES, ARS | search | both | on | any | simple policies, non-differentiable problems |
| Behavior cloning, DAgger | imitation | both | demonstrations | any | manipulation from demonstrations |
| GAIL, AMP | imitation + RL | both | demonstrations + on | stochastic | natural-looking motion |
| CQL, IQL | offline | both | a fixed data set | any | learning from logs |

## 1. Value-based: learn Q, act greedily

These algorithms never represent the policy explicitly. They learn how good each action is and
take the best one.

### Q-learning and SARSA
**How one update works.**
1. In state $s$, take the action with the largest $Q$; with a small probability $\varepsilon$ a random one ("$\varepsilon$-greedy").
2. Observe reward $r$ and next state $s'$.
3. Move the table entry towards "reward now plus the best value of the next state":

$$Q(s, a) \leftarrow Q(s, a) + \eta \left[ r + \gamma \max_{a'} Q(s', a') - Q(s, a) \right]$$

SARSA uses the action actually taken next, $Q(s', a')$, in place of the maximum. That makes it
on-policy: it learns the value of the policy including its random steps, and so learns to keep
a safe distance from cliffs that Q-learning walks along.

**Can.** Proven to find the best policy for a table. Off-policy (Q-learning). A dozen lines of code.

**Cannot.** Continuous states or actions, unless cut into bins. The table grows with every
state variable ("curse of dimensionality"): our 4 state variables in 50 bins each are already
6 million states.

**Use.** Understanding. A pendulum with binned angles is the classic exercise.

### DQN and Rainbow
**Idea.** Replace the table by a network $Q_\theta(s, \cdot)$ with one output per action. Similar
states now share what was learned.

**How one update works.**
1. Act $\varepsilon$-greedily, store the step in the replay buffer.
2. Draw a random batch of old steps.
3. Compute the target with the **target network**: $y = r + \gamma \max_{a'} Q_{\bar\theta}(s', a')$.
4. Move $Q_\theta(s, a)$ towards $y$ by gradient descent.
5. Now and then copy $\theta$ into the target network.

The replay buffer breaks the correlation between consecutive steps, the target network keeps
the target from moving with every update. Without the two, learning diverges.

**Improvements, together called Rainbow.** Double DQN (choose the action with one network,
evaluate it with the other: less overestimation), prioritized replay (draw surprising steps
more often), dueling networks (separate outputs for $V$ and advantage), multi-step targets,
distributional RL (learn the distribution of the return, not only its mean), noisy networks.

**Can.** Learn from images. Reuse data. Handle large discrete problems.

**Cannot.** Continuous actions. Fine control: a torque in 5 steps is coarse, in 100 steps slow to learn.

**Use.** Games, scheduling, choosing between a few manoeuvres. In robotics only where actions
are naturally discrete.

## 2. Policy gradient, on-policy: improve the policy directly

These algorithms represent the policy as a network and change its weights in the direction that
makes good actions more likely.

### REINFORCE
**How one update works.**
1. Run whole episodes with the current policy.
2. For each step compute the return $G_t$ that followed.
3. Change the weights so that actions followed by a high return become more likely:

$$\nabla_\theta J = \mathbb{E}\left[ \nabla_\theta \log \pi_\theta(a_t \mid s_t) \, G_t \right]$$

**Can.** Continuous and discrete actions without any trick. Needs no critic.

**Cannot.** Learn quickly: $G_t$ depends on everything that happened after step $t$, so it is
very noisy, and many episodes are needed to see which action was responsible.

**Use.** Teaching: the formula above is the root of everything in this section.

### A2C and A3C
**Idea.** Replace the noisy return by the **advantage** from a critic: "was this action better
than what I expected here?" The actor learns from $A$, the critic $V(s)$ learns from the TD error.
The critic also allows updates after a few steps, without waiting for the end of the episode.
A3C runs several workers that update shared weights; A2C does the same in step.

**Can.** Much calmer than REINFORCE. Parallel data collection.

**Cannot.** Protect itself: one step too large can ruin the policy, and since the next data come
from the ruined policy, it may not recover.

**Use.** Baseline. In practice replaced by PPO.

### TRPO
**Idea.** Take the largest step that keeps the new policy within a fixed distance (KL
divergence) of the old one. Guarantees, in theory, that an update does not make things worse.

**Cannot.** Be implemented simply: it needs second-order mathematics (conjugate gradient, line search).

**Use.** Historical. PPO reaches nearly the same with first-order mathematics.

### PPO
**Idea.** The same goal as TRPO with a simple means: clip the objective so that a change beyond
about 20 % in how likely an action is brings no further gain.

$$L = \mathbb{E}\left[ \min\left( \rho A,\; \mathrm{clip}(\rho, 1 - \epsilon, 1 + \epsilon)\, A \right) \right], \qquad \rho = \frac{\pi_\theta(a \mid s)}{\pi_{\text{old}}(a \mid s)}$$

**How one iteration works.**
1. All robots act for a few steps with the current policy (ours: 4096 robots x 16 steps).
2. Compute advantages with GAE, which blends measured rewards with the critic (setting $\lambda$).
3. Make a few passes over these data (ours: 5), each time improving actor and critic a little.
4. Throw the data away and start over.

**Can.** Stay stable with few settings that matter. Scale: more parallel robots directly give a
better gradient. Discrete and continuous actions, recurrent policies, images.

**Cannot.** Use data sparingly. One of our iterations would take a single real rig 11 minutes
at 100 Hz. Its exploration is plain Gaussian noise whose spread shrinks during training; once it
is small, a new difficulty is hard to learn (we saw this when fine-tuning for friction).

**Use.** The standard for training in simulation: nearly all walking robots, drones and hands
that were trained in simulation and transferred used PPO. Our pendulum too.

## 3. Actor-critic, off-policy: reuse every step

These algorithms combine the replay buffer of DQN with an actor for continuous actions. The
critic is a $Q$ function; the actor is improved by asking the critic which way $Q$ grows.

### DDPG
**How one update works.**
1. Act with the actor plus noise, store the step in the replay buffer.
2. Draw a batch. Target for the critic: $y = r + \gamma Q_{\bar\phi}(s', \mu_{\bar\theta}(s'))$, with target copies of critic and actor.
3. Move $Q_\phi(s, a)$ towards $y$.
4. Move the actor $\mu_\theta$ so that $Q_\phi(s, \mu_\theta(s))$ grows: the gradient flows through the critic into the actor.

**Can.** Continuous control with few steps.

**Cannot.** Be relied on: the critic overestimates some actions, the actor moves exactly there,
learning collapses. Sensitive to settings.

**Use.** Replaced by TD3 and SAC. Worth knowing because both are repairs of it.

### TD3
**Idea.** DDPG with three repairs.
1. **Two critics**, and the smaller value of both in the target. Overestimation becomes mild underestimation.
2. **Delayed actor updates**: the actor is updated less often than the critics, so it follows a critic that has settled.
3. **Noise on the target action**: similar actions must have similar value, which smooths the critic.

**Can.** Deterministic policy, simple, robust.

**Cannot.** Explore by itself: the noise is set by hand.

**Use.** Continuous control with few steps, when a deterministic policy is wanted.

### SAC (soft actor-critic)
**Idea.** Maximize reward **and** randomness of the policy:

$$J = \mathbb{E}\left[ \sum_t r_t + \alpha \, \mathcal{H}\big(\pi(\cdot \mid s_t)\big) \right]$$

$\mathcal{H}$ is the entropy and $\alpha$, the temperature, sets how much randomness is worth;
it is learned as well, towards a target entropy. The policy stays as random as the task allows:
random where the action does not matter, precise where it does.

**Networks.** One actor (mean and spread per state, squashed by tanh to the action limits), two
Q-critics (the smaller value is used), two target critics (slowly updated copies).

**How one update works.**
1. Sample an action from the actor, step, store in the replay buffer.
2. Draw a batch. Target: $y = r + \gamma \left( \min_i Q_{\bar\phi_i}(s', a') - \alpha \log \pi(a' \mid s') \right)$ with $a'$ sampled from the current actor.
3. Move both critics towards $y$.
4. Move the actor towards actions with high $Q$ and high entropy.
5. Adjust $\alpha$. Nudge the target critics towards the critics.

**Can.** Learn from far fewer steps than PPO. Explore well without hand-set noise. Tolerate its settings.

**Cannot.** Run cheaply: one or more gradient steps per environment step. With thousands of
parallel robots PPO finishes sooner on the clock.

**Use.** Learning on a real robot, from scratch or as fine-tuning. In simulation when the
simulator is slow.

### REDQ and DroQ
**Idea.** Make more of each step: update the critics many times per environment step (20
instead of 1). That normally makes them overfit and diverge; REDQ prevents it with an ensemble
of ten critics, DroQ with two critics that use dropout.

**Use.** The fewest real steps without a model. A real quadruped learned to walk in about 20
minutes with DroQ.

### PPO and SAC side by side

| | PPO | SAC |
|---|---|---|
| Data | of the current policy, then discarded | everything ever collected, in a replay buffer |
| Critic | $V(s)$ | $Q(s, a)$, two of them |
| Exploration | learned spread, small bonus | randomness is part of the goal |
| Strength | stable, scales to thousands of robots | needs far fewer steps |
| Weakness | needs very many steps | more computing per step |
| Where | simulation | real robot, slow simulators |

## 4. Model-based: learn how the world answers

These algorithms learn a model $\hat{s}' = f(s, a)$ from data and use it to save real steps.
The danger is the same for all: a policy finds the model's errors and exploits them. So either
the made-up episodes are kept short, or the model's uncertainty is estimated and avoided.

### Dyna and MBPO: practise in the model
**How it works.**
1. Collect real steps with the current policy.
2. Fit the model to all real steps.
3. From real states, let the model produce short made-up episodes (MBPO: 1 to 15 steps).
4. Train a model-free learner (MBPO: SAC) mostly on the made-up data.

**Can.** Reach the result of SAC with roughly a tenth of the real steps.

**Cannot.** Help where the model is wrong, e.g. hard contacts.

### PILCO, PETS, TD-MPC: plan with the model
**How it works.** At every step, try many action sequences in the model, execute the first
action of the best sequence, and plan again at the next step (model-predictive control, MPC).
- **PILCO** uses a Gaussian-process model that knows its own uncertainty. It swung up a real cart-pole after a few trials, under a minute of data. Limited to small problems.
- **PETS** uses several neural networks; where they disagree, the model is uncertain.
- **TD-MPC** plans a short stretch and lets a learned $Q$ function judge what comes after.

**Can.** Learn from a handful of trials. Change the goal without retraining (only the reward in
the planner changes).

**Cannot.** Act cheaply: planning at every step needs computing on the robot.

### Dreamer: practise in a learned compact world
**Idea.** Learn a "world model" that compresses images into a small state and predicts forward
in that state. Actor and critic are trained entirely on imagined rollouts.

**Can.** Learn from pixels with few real steps. One setting for many tasks (DreamerV3). A real
quadruped learned to walk in about an hour without a simulator (DayDreamer).

**Cannot.** Be debugged easily: many parts that depend on each other.

### Related, not learning: classical control
With a model from physics, as in our [dynamics.md](dynamics.md), planning needs no learning at
all. For a pendulum, energy-based swing-up plus LQR at the top is the classical solution and a
yardstick for any learned policy.

## 5. Without gradients: search in the parameters

### CEM, evolution strategies, ARS
**How it works.**
1. Create many slightly changed copies of the policy's weights.
2. Run a whole episode with each and note the total reward.
3. Move the weights towards the copies that did best. Repeat.

**Can.** Work when nothing is differentiable and rewards come only at the end. Run massively in
parallel. Ignore how long the episode is. Augmented random search (ARS) trained linear policies
for walking benchmarks this way.

**Cannot.** Use the structure of the problem: it learns only from episode totals, not from
single steps, and needs very many episodes for large networks.

**Use.** Small policies, tuning controller gains, and inside planners (CEM is the usual search in MPC).

## 6. Learning from given data

### Behavior cloning and DAgger
**How it works.** Supervised learning on demonstrations: state in, the expert's action out. No
reward is needed.

**Cannot.** Recover: small errors lead to states the expert never showed, where the policy has
learned nothing, and errors pile up. **DAgger** repairs this: let the learner act, ask the
expert what it would have done in the states visited, add that to the data, train again.

**Use.** Manipulation from human demonstrations by tele-operation. And inside sim-to-real as
teacher-student training, see below.

### GAIL and AMP
**Idea.** Learn a second network, the discriminator, that tells the policy's motion from the
demonstrations. Its verdict is used as reward: the policy is paid for motion that looks like
the demonstrations. AMP adds this "style" reward to a task reward and trains with PPO.

**Use.** Natural-looking motion of animated characters and legged robots from motion capture,
without writing a reward for every joint.

### Offline RL: CQL and IQL
**Idea.** Learn from a fixed data set without trying anything new. The difficulty: $Q$ is
unreliable for actions that are not in the data, and a normal algorithm would pick exactly
those. CQL deliberately lowers $Q$ for unseen actions; IQL never evaluates them.

**Use.** Learning from logs where trying is dangerous or costly. As a first stage before real
fine-tuning ("offline to online", e.g. RLPD).

## 7. Add-ons that work with several algorithms

| Add-on | What it does | Used with |
|---|---|---|
| Recurrent policy (LSTM, GRU) or observation history | Gives the policy memory, for what cannot be seen in one measurement. | any |
| Asymmetric actor-critic | Critic sees the true state, actor only the sensors. | any actor-critic |
| Hindsight experience replay (HER) | Relabels a failed attempt as a success for the goal that was actually reached. Makes "reach this goal" learnable with rare rewards. | off-policy |
| Curriculum | Raises the difficulty during training. | any |
| Observation normalization | Scales inputs to similar size by running mean and spread. | any |
| Residual policy | Learns only a correction on top of a fixed controller or policy. | any |

## Which one when

| Situation | Usual choice | Why |
|---|---|---|
| Fast simulator, thousands of parallel robots | PPO | steps cost nothing, stability counts |
| Slow simulator | SAC or TD3 | steps are expensive there too |
| Learning on the real robot | SAC and relatives (DroQ, RLPD) | every step costs time and wear |
| Extremely little real data, or images | Dreamer, TD-MPC, MBPO | the model multiplies the data |
| Small system, a handful of trials | PILCO, PETS | the model's uncertainty guides the trials |
| A good physical model exists | MPC, LQR | no learning needed; also the yardstick |
| Demonstrations exist, no reward | behavior cloning, DAgger | supervised learning is simple and stable |
| Only logs, no trying | offline RL | must not leave the data |
| Discrete actions | DQN or PPO | both handle them directly |
| Reward only at the very end, tiny policy | CEM, evolution strategies | need only episode totals |

## From simulation to the real robot

A policy trained in simulation meets a world that differs: other friction, delays, noise,
motors that do not deliver the commanded torque. This is the sim-to-real gap. The tools below
are combined. They belong to the environment and the training setup, not to one algorithm:
domain randomization works the same with PPO, SAC or Dreamer.

### 1. Make the simulation more like reality
| Tool | What it does | On our pendulum |
|---|---|---|
| **System identification** | Measure masses, friction, delays on the rig and put them into the simulation. | Masses weighed; friction and camera delay still to be measured. |
| **Actuator model** | Model the motor: torque limit, gain error, cogging, delay. Where physics is too hard, a small network learned from motor data. | `MotorTorqueAction`: gain and cogging. |
| **Sensor model** | Reproduce what the sensor really delivers: noise, offset, delay, frame rate, and how speeds are computed from angles. | `camera_rod_state`: offset, noise, delay. |

### 2. Make the policy robust to what remains unknown
| Tool | What it does | On our pendulum |
|---|---|---|
| **Domain randomization** | Draw the uncertain quantities anew for each robot, so the policy must work for all of them. The real robot is then one more sample. | Friction x 0.3 to 3, masses, rotor inertia, motor gain, cogging. |
| **Observation noise and delay** | Randomize what the policy sees, not only the physics. | Encoder and camera noise, camera delay. |
| **Curriculum** | Start easy and raise the difficulty during training, by a schedule or automatically when the policy succeeds (automatic domain randomization). | Sensor noise grows from iteration 500 to 3000. |
| **Smooth actions** | Penalize large or fast-changing commands. Jerky policies excite what the simulation does not model. | Penalties on torque and speeds. |

Randomizing too widely has a price: the policy becomes cautious and worse everywhere. Measure
first, then randomize around the measurement.

### 3. Let the policy find out which robot it is on
A policy that sees only the current measurement cannot tell high friction from low. Three ways:

| Tool | What it does | On our pendulum |
|---|---|---|
| **History** | Give the policy the last few observations and commands. From how the robot answered it can infer friction, delay, load. Or use a recurrent network. | Last 5 steps: the first policy that handled the whole friction range. |
| **Asymmetric actor-critic** | The critic gets the true state and the drawn parameters, the actor only the sensors. Costs nothing at deployment, since the critic stays behind. | Critic sees true state and friction. |
| **Teacher-student** | First train a teacher that sees everything (true state, friction, terrain). Then train a student that sees only sensors and history to imitate the teacher (DAgger). RMA is a variant: the student estimates a compact code of the hidden parameters. | Not used. |

### 4. Use real data after the transfer
| Tool | What it does | Remarks |
|---|---|---|
| **Real to sim** | Record data on the rig, adjust the simulation until it reproduces them, train again. | The most common way, and safe. |
| **Fine-tuning on the rig** | Continue learning with an off-policy algorithm such as SAC. | The critic must be learned first while the policy is frozen (warm-up), or it destroys the good policy. |
| **Residual learning** | Keep the transferred policy fixed and learn only a small, limited correction on top. | Safest for hardware: behaviour stays near what works. |
| **Offline to online** | Start from simulation or logged data, then mix in real data (e.g. RLPD). | Needs care with the buffer mix. |

On a real rig, learning also needs what simulation gives for free: automatic resets, limits that
protect the hardware, and a reward computed from sensors only.

### Can SAC be trained in simulation with domain randomization?
Yes. Randomization, sensor noise, history and a critic with the true state all work with SAC
exactly as with PPO. Three ways are in use:

| Way | How | When |
|---|---|---|
| PPO in simulation, nothing on the rig | The standard. | Whenever the transfer works, which with good randomization is the usual case. |
| SAC in simulation, then SAC on the rig | Actor, critics and replay buffer are carried over; real steps are mixed into the buffer and learning simply continues. | When fine-tuning on the rig is planned from the start: no change of algorithm, no critic to rebuild. |
| PPO in simulation, residual SAC on the rig | The PPO policy stays fixed; SAC learns a small correction, after a short warm-up of its critics. | When a PPO policy exists and a remaining gap must be closed with little risk. |

Why PPO still dominates in simulation: with thousands of parallel robots it finishes sooner on
the clock, although it uses more steps. Off-policy algorithms adapted to massively parallel
simulation exist (e.g. parallel Q-learning), but PPO remains the default.

### How it is usually combined
| Field | Usual recipe |
|---|---|
| Walking robots | PPO in a fast simulator, thousands of robots, domain randomization, history or teacher-student, actuator model. Transferred without real training. |
| Drones | PPO in simulation with identified dynamics and randomization. Transferred without real training. |
| Hands, in-hand manipulation | PPO in simulation with very wide, automatically growing randomization and a recurrent policy. |
| Arms, manipulation | Often imitation from demonstrations, or SAC-type learning on the real robot, because contact is hard to simulate. |

## Our plan for the real rig

The order follows what is usual: each stage is tried only if the one before leaves a gap.

| Stage | What | Algorithm | Real data needed |
|---|---|---|---|
| 1 | Train in Isaac Lab with randomized physics and sensors, history, critic with true state. | PPO | none |
| 2 | Run the policy on the rig as it is. Record angles, speeds and commands. | – | minutes |
| 3 | Compare recordings with the simulation: friction, delay, noise, motor gain. Correct the simulation, narrow the randomization around the measurements, train again. Repeat 2 and 3. | PPO | minutes per round |
| 4 | Only if a gap remains that cannot be modelled: learn a limited correction on the rig, with the PPO policy fixed. | residual SAC | tens of minutes |

Stage 3 is where most of the gap is normally closed, and it also teaches the most about the
rig. Stage 4 is a topic of its own: it needs automatic resets (the rod simply falls and is swung
up again, which suits us), a torque limit for the correction, and a reward from encoder and
camera only.

As a yardstick independent of all learning: energy-based swing-up plus LQR, from the equations
in [dynamics.md](dynamics.md).

## References
- Sutton, Barto: *Reinforcement Learning: An Introduction*, 2nd edition, 2018. The textbook; Q-learning, SARSA, policy gradients, Dyna.
- Watkins, Dayan: *Q-learning*, Machine Learning, 1992.
- Mnih et al.: *Human-level control through deep reinforcement learning*, Nature, 2015. DQN.
- van Hasselt, Guez, Silver: *Deep reinforcement learning with double Q-learning*, 2016.
- Hessel et al.: *Rainbow: combining improvements in deep reinforcement learning*, 2018.
- Williams: *Simple statistical gradient-following algorithms for connectionist reinforcement learning*, 1992. REINFORCE.
- Mnih et al.: *Asynchronous methods for deep reinforcement learning*, 2016. A3C, A2C.
- Schulman et al.: *Trust region policy optimization*, 2015. TRPO.
- Schulman et al.: *High-dimensional continuous control using generalized advantage estimation*, 2016. GAE.
- Schulman et al.: *Proximal policy optimization algorithms*, 2017. PPO.
- Lillicrap et al.: *Continuous control with deep reinforcement learning*, 2016. DDPG.
- Fujimoto, van Hoof, Meger: *Addressing function approximation error in actor-critic methods*, 2018. TD3.
- Haarnoja et al.: *Soft actor-critic*, 2018, and *Soft actor-critic algorithms and applications*, 2018. SAC.
- Chen et al.: *Randomized ensembled double Q-learning: learning fast without a model*, 2021. REDQ.
- Hiraoka et al.: *Dropout Q-functions for doubly efficient reinforcement learning*, 2022. DroQ.
- Deisenroth, Rasmussen: *PILCO: a model-based and data-efficient approach to policy search*, 2011.
- Chua et al.: *Deep reinforcement learning in a handful of trials using probabilistic dynamics models*, 2018. PETS.
- Janner et al.: *When to trust your model: model-based policy optimization*, 2019. MBPO.
- Hansen, Wang, Su: *Temporal difference learning for model predictive control*, 2022. TD-MPC.
- Hafner et al.: *Dream to control*, 2020, and *Mastering diverse domains through world models*, 2023. Dreamer.
- Wu et al.: *DayDreamer: world models for physical robot learning*, 2022.
- Salimans et al.: *Evolution strategies as a scalable alternative to reinforcement learning*, 2017.
- Mania, Guy, Recht: *Simple random search provides a competitive approach to reinforcement learning*, 2018. ARS.
- Ross, Gordon, Bagnell: *A reduction of imitation learning and structured prediction to no-regret online learning*, 2011. DAgger.
- Ho, Ermon: *Generative adversarial imitation learning*, 2016. GAIL.
- Peng et al.: *AMP: adversarial motion priors for stylized physics-based character control*, 2021.
- Kumar et al.: *Conservative Q-learning for offline reinforcement learning*, 2020. CQL.
- Kostrikov, Nair, Levine: *Offline reinforcement learning with implicit Q-learning*, 2021. IQL.
- Andrychowicz et al.: *Hindsight experience replay*, 2017. HER.
- Tobin et al.: *Domain randomization for transferring deep neural networks from simulation to the real world*, 2017.
- Peng et al.: *Sim-to-real transfer of robotic control with dynamics randomization*, 2018.
- Pinto et al.: *Asymmetric actor critic for image-based robot learning*, 2018.
- Hwangbo et al.: *Learning agile and dynamic motor skills for legged robots*, Science Robotics, 2019. Actuator network.
- Lee et al.: *Learning quadrupedal locomotion over challenging terrain*, Science Robotics, 2020. Teacher-student.
- Kumar et al.: *RMA: rapid motor adaptation for legged robots*, 2021.
- Rudin et al.: *Learning to walk in minutes using massively parallel deep reinforcement learning*, 2022. PPO with thousands of robots.
- OpenAI: *Solving Rubik's cube with a robot hand*, 2019. Automatic domain randomization.
- Li et al.: *Parallel Q-learning: scaling off-policy reinforcement learning under massively parallel simulation*, 2023.
- Johannink et al.: *Residual reinforcement learning for robot control*, 2019.
- Smith, Kostrikov, Levine: *A walk in the park: learning to walk in 20 minutes with model-free reinforcement learning*, 2022. DroQ on a real quadruped.
- Ball et al.: *Efficient online reinforcement learning with offline data*, 2023. RLPD.
