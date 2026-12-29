# RL algorithms: an overview

The common reinforcement learning algorithms: how each works, what it is good at, how it is
used on real robots, and how the gap between simulation and reality is closed.
[ppo.md](ppo.md) explains the one we use in detail; [training_runs.md](training_runs.md) records
what we tried on the pendulum.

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
| On-policy | Learns only from data the current policy collected. Old data is thrown away. |
| Off-policy | Learns from any data, also old. Data is kept in a **replay buffer** and reused many times. |
| Model-free | Learns the policy directly from trial and error. |
| Model-based | Also learns (or is given) a model that predicts the next state, and plans or practises in it. |
| Sample efficiency | How few steps in the environment are needed. Not the same as computing time. |
| MDP / POMDP | The problem when the state is fully seen / only partly seen. With unknown friction or a delayed camera ours is a POMDP. |

Why $Q$ makes off-policy learning possible: a stored step $(s, a, r, s')$ tells how good the
action $a$ was, whoever chose it. $V$ only describes the policy that produced the data, so
when the policy changes, the data is out of date.

## The families

```mermaid
flowchart TD
    RL[Reinforcement learning] --> MF[Model-free]
    RL --> MB[Model-based]
    RL --> DATA[Learning from given data]
    MF --> VB[Value-based<br>Q-learning, DQN]
    MF --> PG[Policy gradient, on-policy<br>REINFORCE, A2C, TRPO, PPO]
    MF --> AC[Actor-critic, off-policy<br>DDPG, TD3, SAC]
    MB --> PLAN[Plan with the model<br>MPC, PETS, TD-MPC]
    MB --> IMAG[Practise in the model<br>MBPO, Dreamer]
    DATA --> IL[Imitation<br>behavior cloning, DAgger]
    DATA --> OFF[Offline RL<br>CQL, IQL]
```

## At a glance

| Algorithm | Actions | Data use | Reuses data | Typical use today |
|---|---|---|---|---|
| Q-learning (table) | discrete | off-policy | yes | teaching, tiny problems |
| DQN | discrete | off-policy | yes | games, discrete decisions |
| REINFORCE, A2C | both | on-policy | no | teaching, baseline |
| TRPO | both | on-policy | no | replaced by PPO |
| **PPO** | both | on-policy | a few times | **simulation with thousands of parallel robots** |
| DDPG | continuous | off-policy | yes | replaced by TD3 and SAC |
| TD3 | continuous | off-policy | yes | continuous control with little data |
| **SAC** | continuous | off-policy | yes | **learning on a real robot** |
| MBPO, Dreamer, TD-MPC | both | model-based | yes, plus made-up data | very little real data, images as input |
| Behavior cloning, DAgger | both | given demonstrations | – | manipulation from human demonstrations |
| Offline RL (CQL, IQL) | both | a fixed data set | – | learning from logs, start for real fine-tuning |

## Value-based: learn Q, act greedily

### Q-learning
**Idea.** Keep a table with one number $Q(s, a)$ per state and action. After each step, move the
entry towards "reward now plus the best value of the next state":

$$Q(s, a) \leftarrow Q(s, a) + \eta \left[ r + \gamma \max_{a'} Q(s', a') - Q(s, a) \right]$$

The policy is: take the action with the largest $Q$, and a random one now and then to explore.

**What marks it.** Simple, off-policy, proven to converge for a table. Needs discrete states and
actions; the table grows with every state variable, so it does not reach beyond toy problems.

**Use.** Understanding. A pendulum with angles cut into bins is a classic exercise.

### DQN (deep Q-network)
**Idea.** Replace the table by a neural network $Q_\theta(s, a)$ with one output per action. Two
tricks made this stable: a **replay buffer** (learn from shuffled old steps) and a **target
network** (a slowly updated copy that provides the learning target).

**What marks it.** The first algorithm that learned Atari games from pixels. Still needs discrete
actions, because of the $\max_{a'}$: with continuous actions that maximum is itself an
optimization problem. Tends to overestimate $Q$; Double DQN and the collection "Rainbow" fix this.

**Use.** Discrete decisions: games, scheduling, choosing between a few manoeuvres. In robotics
only where actions are naturally discrete or made so (e.g. torque in a few steps).

## Policy gradient, on-policy: improve the policy directly

### REINFORCE and A2C
**Idea.** Run the policy, then make the actions that led to a high return more likely:

$$\nabla_\theta J = \mathbb{E}\left[ \nabla_\theta \log \pi_\theta(a \mid s) \, A(s, a) \right]$$

REINFORCE uses the measured return in place of $A$, which is very noisy. A2C adds a critic
$V(s)$ and uses the advantage, which is much calmer. A3C is A2C with several workers.

**What marks it.** Works with continuous actions without any trick, since the policy is a
distribution (for us a Gaussian: mean from the network, learned spread). One step too large can
ruin the policy, and nothing prevents that.

**Use.** Teaching and as a baseline. In practice PPO has replaced it.

### TRPO
**Idea.** Take the largest policy step that keeps the new policy within a fixed distance
(KL divergence) of the old one. Stable, but needs second-order mathematics that is awkward to
implement.

**Use.** Historical. PPO reaches the same with much less effort.

### PPO
**Idea.** The same goal as TRPO with a simple means: clip the objective so that a change beyond
about 20 % in how likely an action is brings no further gain.

$$L = \mathbb{E}\left[ \min\left( \rho A,\; \mathrm{clip}(\rho, 1 - \epsilon, 1 + \epsilon)\, A \right) \right], \qquad \rho = \frac{\pi_\theta(a \mid s)}{\pi_{\text{old}}(a \mid s)}$$

Because steps are small, the same data can be used for a few passes (ours: 5) before it is
thrown away. Advantages come from GAE, which blends measured rewards with the critic.

**What marks it.** Robust, few settings that matter, and it scales: with 4096 parallel robots
one iteration gives 65 536 steps in about half a second. It wastes data, which does not matter
when data is that cheap.

**Use.** The standard for training in simulation: nearly all walking robots, drones and hands
that were trained in simulation and transferred used PPO. Our pendulum too.

**On a real robot.** Rarely trained there. One of our iterations would take a single real rig
about 11 minutes at 100 Hz.

## Actor-critic, off-policy: reuse every step

### DDPG
**Idea.** DQN for continuous actions. An actor network outputs the action directly
(deterministic), a critic $Q(s, a)$ judges it, and the actor is moved in the direction in which
the critic says $Q$ grows. Exploration comes from noise added to the action.

**What marks it.** Data-efficient but fragile: the critic overestimates, the actor exploits the
error, learning collapses.

**Use.** Replaced by TD3 and SAC.

### TD3
**Idea.** DDPG with three repairs: two critics and the smaller value of both (against
overestimation), slower actor updates, and noise on the target action.

**What marks it.** Deterministic policy, simple, robust. Exploration noise is set by hand.

**Use.** Continuous control with few steps, when a deterministic policy is wanted.

### SAC (soft actor-critic)
**Idea.** Maximize reward **and** randomness of the policy:

$$J = \mathbb{E}\left[ \sum_t r_t + \alpha \, \mathcal{H}\big(\pi(\cdot \mid s_t)\big) \right]$$

$\mathcal{H}$ is the entropy and $\alpha$, the temperature, sets how much randomness is worth;
it is learned as well. The policy stays as random as the task allows, which explores well and
makes learning robust.

**Networks.** One actor (mean and spread per state, squashed by tanh), two Q-critics (the
smaller value is used), two target critics (slowly updated copies).

**What marks it.** Among the model-free algorithms the usual choice when steps are expensive.
Per step it computes far more than PPO. Newer variants (REDQ, DroQ) update the critics many
times per step and need even fewer steps.

**Use.** Learning on a real robot, either from scratch (a quadruped learning to walk in about
20 minutes was shown with DroQ) or as fine-tuning. Also in simulation when the simulator is
slow, so that steps are expensive there too.

### PPO and SAC side by side

| | PPO | SAC |
|---|---|---|
| Data | of the current policy, then discarded | everything ever collected, in a replay buffer |
| Critic | $V(s)$ | $Q(s, a)$, two of them |
| Exploration | learned spread, small bonus | randomness is part of the goal |
| Strength | stable, scales to thousands of robots | needs far fewer steps |
| Weakness | needs very many steps | more computing per step, more sensitive settings |
| Where | simulation | real robot, slow simulators |

## Model-based: learn how the world answers

**Idea.** Learn a model $\hat{s}' = f(s, a)$ from data. Then either **plan** with it at every
step (try many action sequences in the model, execute the first action of the best one: MPC,
PETS, TD-MPC) or **practise** in it (generate made-up experience for a model-free learner:
MBPO, Dreamer).

**What marks it.** The fewest real steps of all, because one real step is used to improve a
model that then produces many made-up ones. The price: errors of the model. A policy finds and
exploits them, so the made-up episodes are kept short or the model's uncertainty is estimated
(several models that must agree).

**Use.** Very expensive data, or images as input (Dreamer learns a compact state from pixels).
Dreamer has taught a real quadruped to walk in about an hour without a simulator.

**Related, not learning: classical MPC.** With a model from physics, as in our
[dynamics.md](dynamics.md), planning needs no learning at all. For a pendulum, energy-based
swing-up plus LQR at the top is the classical solution and a good yardstick for any learned policy.

## Learning from given data

### Imitation: behavior cloning and DAgger
**Idea.** Learn from demonstrations with ordinary supervised learning: state in, the expert's
action out. No reward needed.

**Weakness.** Small errors lead to states the expert never showed, where the policy has learned
nothing, and errors pile up. DAgger repairs this: let the learner act, ask the expert what it
would have done in those states, add that to the data.

**Use.** Manipulation from human demonstrations (tele-operation). And inside sim-to-real as
**teacher-student** training, see below.

### Offline RL (CQL, IQL)
**Idea.** Learn from a fixed data set without trying anything new. The difficulty: $Q$ is
unreliable for actions that are not in the data, and a normal algorithm would pick exactly
those. CQL deliberately lowers $Q$ for unseen actions; IQL avoids evaluating them.

**Use.** Learning from logs where trying things is dangerous or costly. As a first stage
before real fine-tuning ("offline to online").

## Which one when

| Situation | Usual choice | Why |
|---|---|---|
| Fast simulator, thousands of parallel robots | PPO | steps cost nothing, stability counts |
| Slow simulator | SAC or TD3 | steps are expensive there too |
| Learning on the real robot | SAC and relatives (DroQ, RLPD) | every step costs time and wear |
| Extremely little real data, or images | Dreamer, TD-MPC, MBPO | the model multiplies the data |
| A good physical model exists | MPC, LQR | no learning needed; also the yardstick |
| Demonstrations exist, no reward | behavior cloning, DAgger | supervised learning is simple and stable |
| Only logs, no trying | offline RL | must not leave the data |
| Discrete actions | DQN or PPO | both handle them directly |

## From simulation to the real robot

A policy trained in simulation meets a world that differs: other friction, delays, noise,
motors that do not deliver the commanded torque. This is the sim-to-real gap. The tools below
are combined; none is tied to one algorithm.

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
| **History** | Give the policy the last few observations and commands. From how the robot answered it can infer friction, delay, load. Or use a recurrent network (LSTM, GRU). | Last 5 steps: the first policy that handled the whole friction range. |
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

### How it is usually combined
| Field | Usual recipe |
|---|---|
| Walking robots | PPO in a fast simulator, thousands of robots, domain randomization, history or teacher-student, actuator model. Transferred without real training. |
| Drones | PPO in simulation with identified dynamics and randomization. Transferred without real training. |
| Hands, in-hand manipulation | PPO in simulation with very wide, automatically growing randomization and a recurrent policy. |
| Arms, manipulation | Often imitation from demonstrations, or SAC-type learning on the real robot, because contact is hard to simulate. |
| Our pendulum | PPO in Isaac Lab, randomized physics and sensors, history, critic with true state. Real data go back into the simulation; residual learning with SAC is the fallback. |

## References
- Sutton, Barto: *Reinforcement Learning: An Introduction*, 2nd edition, 2018. The textbook; Q-learning and policy gradients.
- Watkins, Dayan: *Q-learning*, Machine Learning, 1992.
- Mnih et al.: *Human-level control through deep reinforcement learning*, Nature, 2015. DQN.
- Williams: *Simple statistical gradient-following algorithms for connectionist reinforcement learning*, 1992. REINFORCE.
- Mnih et al.: *Asynchronous methods for deep reinforcement learning*, 2016. A3C, A2C.
- Schulman et al.: *Trust region policy optimization*, 2015. TRPO.
- Schulman et al.: *High-dimensional continuous control using generalized advantage estimation*, 2016. GAE.
- Schulman et al.: *Proximal policy optimization algorithms*, 2017. PPO.
- Lillicrap et al.: *Continuous control with deep reinforcement learning*, 2016. DDPG.
- Fujimoto, van Hoof, Meger: *Addressing function approximation error in actor-critic methods*, 2018. TD3.
- Haarnoja et al.: *Soft actor-critic*, 2018, and *Soft actor-critic algorithms and applications*, 2018. SAC.
- Chua et al.: *Deep reinforcement learning in a handful of trials using probabilistic dynamics models*, 2018. PETS.
- Janner et al.: *When to trust your model: model-based policy optimization*, 2019. MBPO.
- Hafner et al.: *Dream to control*, 2020, and *Mastering diverse domains through world models*, 2023. Dreamer.
- Wu et al.: *DayDreamer: world models for physical robot learning*, 2022.
- Ross, Gordon, Bagnell: *A reduction of imitation learning and structured prediction to no-regret online learning*, 2011. DAgger.
- Kumar et al.: *Conservative Q-learning for offline reinforcement learning*, 2020. CQL.
- Kostrikov, Nair, Levine: *Offline reinforcement learning with implicit Q-learning*, 2021. IQL.
- Tobin et al.: *Domain randomization for transferring deep neural networks from simulation to the real world*, 2017.
- Peng et al.: *Sim-to-real transfer of robotic control with dynamics randomization*, 2018.
- Pinto et al.: *Asymmetric actor critic for image-based robot learning*, 2018.
- Hwangbo et al.: *Learning agile and dynamic motor skills for legged robots*, Science Robotics, 2019. Actuator network.
- Lee et al.: *Learning quadrupedal locomotion over challenging terrain*, Science Robotics, 2020. Teacher-student.
- Kumar et al.: *RMA: rapid motor adaptation for legged robots*, 2021.
- Rudin et al.: *Learning to walk in minutes using massively parallel deep reinforcement learning*, 2022. PPO with thousands of robots.
- OpenAI: *Solving Rubik's cube with a robot hand*, 2019. Automatic domain randomization.
- Johannink et al.: *Residual reinforcement learning for robot control*, 2019.
- Smith, Kostrikov, Levine: *A walk in the park: learning to walk in 20 minutes with model-free reinforcement learning*, 2022. DroQ on a real quadruped.
- Ball et al.: *Efficient online reinforcement learning with offline data*, 2023. RLPD.
