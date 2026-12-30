# Late, noisy and badly timed measurements: what they do to a controller and what to do about it

A guide for this project: what happens when measurements arrive late, with jitter, with noise and
with different ages, how classical control and reinforcement learning deal with it, and what of
that fits the disk and rod. The references at the end are written from memory and were not checked
online; verify a title before citing it.

## 1. What goes wrong between the world and the policy

A policy never sees the state. It sees numbers that were true some time ago, with errors.

```mermaid
flowchart LR
    W[True state at time t] --> S1[Encoder: read in under 1 ms]
    W --> S2[Camera: exposure, readout, image processing]
    S1 --> P[Policy step]
    S2 --> P
    P --> A[Motor driver: command to torque]
    A --> W
```

| Effect | What it is | Typical size | On our rig |
|---|---|---|---|
| Latency (dead time) | A measurement or command arrives a fixed time late | camera 10 to 50 ms, encoder below 1 ms, motor driver 1 to 5 ms | camera about 10 to 20 ms (guess) |
| Jitter | The latency changes from step to step | fractions of a ms with a real-time loop, several ms without | expected below 1 ms |
| Skew between sensors | Two measurements in the same control step have different ages | the difference of the latencies | disk angle is fresh, rod angle is 10 to 20 ms old |
| Sample-and-hold | The command stays constant for one control step | half a control step of extra delay on average | 5 ms at 100 Hz |
| Noise | Random error on each value | sensor dependent | camera angle about 0.01 rad (guess) |
| Offset (bias) | A constant error, e.g. from mounting or calibration | sensor dependent | camera up to 0.02 rad (guess) |
| Differentiation | A speed computed from two angles amplifies the noise | $\sigma_v = \sqrt{2}\,\sigma_\theta / \Delta t$ | 0.01 rad at 100 Hz gives 1.4 rad/s |
| Quantization, dropped frames | Finite resolution, a missing image | sensor dependent | not modelled yet |

In the language of reinforcement learning, all of this turns the Markov decision process (MDP)
into a partially observable one (POMDP): the current observation alone no longer determines what
happens next.

## 2. How much delay is too much

For an unstable system the delay is not a nuisance but a hard limit. Linearized around upright,
the rod falls as $e^{p t}$ with the unstable pole

$$p = \sqrt{\frac{m g l}{I}},$$

where $m$ is the rod's mass, $l$ the distance from the hinge to its centre of mass and $I$ its
inertia about the hinge. Our rod (11.2 g, $l$ = 66 mm, $I$ = 6.9e-5 kg m²) has $p \approx 10$ rad/s
with a fixed hinge; on the light disk the coupled pole is faster.

During a dead time $\tau$ the controller is blind, and an error grows by $e^{p\tau}$. Two rules of
thumb from control theory:

- A loop with dead time $\tau$ loses a phase of $\omega_c \tau$ at its crossover frequency
  $\omega_c$. To stabilize an unstable pole the crossover has to be above $p$, roughly $2p$ or more.
- Together this gives the requirement $p\,\tau \lesssim 0.3$ for a comfortable design, and
  stabilization becomes impossible in practice as $p\,\tau$ approaches 1 (Stein, "Respect the
  Unstable").

With a total delay of 20 ms camera plus 5 ms hold and $p$ = 10 to 15 rad/s we are at
$p\,\tau \approx 0.25$ to $0.4$: feasible, with little margin. This fits what the probes showed:
standing is learned with 20 ms, but found much later than without delay.

Two levers follow directly from the formula: make $\tau$ smaller (faster camera, faster loop) or
make $p$ smaller (longer rod, more mass at the tip).

## 3. The classical toolbox

These methods need a model, but only a simple one, and they are what an experienced engineer
would do before any learning.

### 3.1 Measure and timestamp

- **Timestamp at the source.** Record when the measurement was taken (camera: middle of the
  exposure, ideally hardware-triggered), not when the software received it. Every later method
  depends on knowing the age of a measurement.
- **Measure the latency end to end.** Classic test: switch an LED in view of the camera and
  measure the time until the software sees it. Or move the system and cross-correlate the camera
  angle with the encoder angle; the shift of the correlation peak is the latency difference.
- **Measure the noise.** Record the sensors at rest: the standard deviation is the noise, the mean
  error against a reference is the offset.

### 3.2 Bring all measurements to the same time

- **Buffer the fast sensor.** Keep the last encoder values with timestamps. When a camera frame
  with timestamp $t_c$ arrives, combine it with the encoder value at $t_c$, not with the newest
  one. This removes the skew between the sensors exactly, at no cost. On our rig this matters:
  with the disk at 5 rad/s, 10 ms of skew shift the rod's absolute angle by 0.05 rad (3°).
- **Interpolate or resample** sensors with different rates to the control times.

### 3.3 Predict from the measurement time to now

- **Dead reckoning.** Advance the old measurement with the measured speed:
  $\hat\theta(t) = \theta(t-\tau) + \dot\theta(t-\tau)\,\tau$. Cheap, and good for small $\tau$.
- **Model-based prediction (Smith predictor idea).** Simulate the model from the measurement time
  to now, applying the commands that were sent in between. The controller then acts on the
  predicted present state as if there were no delay. It needs the buffered commands and a model;
  model errors limit how far one can predict.

### 3.4 Estimate the state with a filter

- **Kalman filter (or extended Kalman filter).** Combines a model prediction with noisy
  measurements, weighted by their uncertainties. It delivers speeds without differentiating raw
  angles, which avoids the $\sqrt{2}\sigma/\Delta t$ noise.
- **Delayed and out-of-sequence measurements.** Standard solutions: (a) keep a short history of
  states and inputs, apply the late measurement at its true time and replay the model forward;
  (b) augment the state with past states, so a delayed measurement is a normal measurement of the
  augmented state.
- **Complementary filter.** A simple alternative: trust the fast sensor at high frequencies and
  the slow, absolute one at low frequencies.
- **Filtered differentiation.** If a speed must come from angle differences, low-pass it, and
  account for the delay the filter adds (a first-order filter with time constant $T$ adds about
  $T$ of delay).

## 4. The learning toolbox

These methods make a learned policy cope with what remains after section 3, or replace parts of
it when no good model exists.

### 4.1 Make the problem Markov again

- **History of observations and actions.** A system with a delay of $d$ steps becomes a normal
  MDP if the state is extended by the last $d$ actions (Katsikopoulos and Engelbrecht; Walsh et
  al.). In practice: feed the last $n \ge d$ observations and actions to the policy. This is what
  our policy does with five steps.
- **Recurrent policies** (LSTM, GRU) learn their own memory instead of a fixed window. More
  flexible, harder to train; common when the needed history is long or unknown.
- **Give the age as an input.** If the delay is measured per sample (timestamps), pass it to the
  policy. Then it does not have to guess the delay from the history.

### 4.2 Train with the disturbances

- **Domain randomization** of latency, noise and offsets: per episode for quantities that are
  constant but unknown on the real robot (mean latency, offset), per step for those that change
  (jitter, noise). Tan et al. found that modelling latency was necessary for a quadruped to
  transfer; OpenAI randomized latencies for the robot hand.
- **Model the sensors as on the real system.** If the real speed comes from angle differences,
  compute it the same way in simulation, from the noisy and delayed angles. Then the noise has the
  right size and the right correlation, instead of an independent guess per channel.
- **Model the actuator.** Delay and dynamics between command and torque; learned from data
  (actuator network, Hwangbo et al.) or as a simple low-pass plus dead time.

### 4.3 Help the optimization

Randomization makes the task harder to learn; these methods keep it learnable.

- **Asymmetric actor-critic (privileged critic).** The critic gets the true, noise-free state; the
  actor only what the real robot has (Pinto et al.). Built in here.
- **Teacher-student.** First train a teacher that sees everything, then train a student with real
  sensors to imitate it (Lee et al.; RMA by Kumar et al., where the student estimates a latent
  description of the environment from its history).
- **Concurrent state estimator.** Train a network to estimate the true state from the history and
  feed its output to the policy (Ji et al.).
- **Curriculum.** Start easy and raise the difficulty: by a fixed schedule, by performance (Rudin
  et al. for terrains), or automatically per parameter (automatic domain randomization, OpenAI).
  Our probes showed that this decides between learning and not learning.
- **Smoothness of the action.** Noise in the observation passes through the policy to the motor.
  Penalize the change of the action between steps (action rate), or regularize the policy to be
  smooth in time and in its inputs (CAPS, Mysore et al.), or low-pass the action. A reward that
  demands a perfectly still system punishes the policy for noise it cannot remove.

### 4.4 Algorithms that treat delay explicitly

- **Real-time RL** (Ramstedt and Pal): the environment moves on while the policy computes, so the
  action is always one step late; they reformulate the MDP accordingly.
- **RL with random delays** (Bouteiller et al.): off-policy learning with randomly delayed
  observations and actions, with a correction that reuses old data properly.
- **Delay-aware model-based RL** (Chen et al.): the learned model includes the delay.

These are research methods. In robotics practice, history plus randomization (4.1 and 4.2) is the
standard answer.

### 4.5 Close the loop with real data

- **System identification / real-to-sim.** Measure latency, noise, friction and actuator response
  on the real system and set the simulation accordingly; randomize narrowly around the measured
  values instead of widely around guesses.
- **Tune the randomization with real rollouts** (SimOpt, Chebotar et al.): compare real and
  simulated trajectories and shift the parameter distributions until they match.
- **Fine-tune on the real system**, see `rl_algorithms.md`.

## 5. What works well together

A common recipe, from cheap to expensive:

1. Measure latency and noise; timestamp; align the sensors in time (3.1, 3.2). This removes error
   instead of teaching the policy to live with it.
2. Model the sensors and the actuator in simulation as they really are (4.2).
3. Give the policy history and its last actions (4.1).
4. Randomize around the measured values (4.2), with a curriculum and a privileged critic (4.3).
5. Reward smooth actions instead of a perfectly still system (4.3).
6. Only if a gap remains: estimator or teacher-student, then fine-tuning on the real system.

Two general lessons:

- Wide randomization is not free. Each randomized quantity makes the task harder and the policy
  more cautious. Randomize what matters for the transfer (Xie et al. found for a quadruped that
  few quantities, latency among them, carried most of the effect) and measure the rest.
- Removing an error at its source beats learning around it. A latency that is measured and
  compensated costs nothing in performance; one that is randomized costs margin.

## 6. Where this project stands

| Method | State here |
|---|---|
| History of observations and actions | built in: five steps, with the last motor command |
| Randomized latency, per episode | built in: 10 or 20 ms |
| Sensor noise and offset | built in, sizes are guesses |
| Privileged critic | built in |
| Curriculum | built in for the noise, by performance; the delay is switched by hand |
| Measure latency and noise on the real rig | open |
| Align disk angle and camera frame in time | built in: the encoder is read at the camera's strobe, disk and rod have the same delay |
| Rod speed from angle differences, as on the real rig | built in for the camera; the encoder speed still has its own independent noise |
| Lost camera frames | built in: the rod is lost for 1 to 3 frames in a row, about 5 % of the frames; the rod values of the last good frame are repeated and the policy gets a flag |
| Action-rate reward | built in (`torque_change`); the standing reward now allows 0.5 rad/s |
| Age of the camera frame as policy input | open |
| Actuator delay | not modelled |

The two cheapest steps with the largest expected effect are the time alignment (it removes the
skew that the policy currently has to infer) and the realistic speed computation with a
smoothness reward (it removes the conflict between sensor noise and the standing reward, see
`training_runs.md`).

## References

- G. Stein, "Respect the Unstable", IEEE Control Systems Magazine, 2003.
- O. J. M. Smith, "Closer control of loops with dead time", Chemical Engineering Progress, 1957.
- Y. Bar-Shalom, "Update with out-of-sequence measurements in tracking: exact solution", IEEE
  Transactions on Aerospace and Electronic Systems, 2002.
- K. V. Katsikopoulos, S. E. Engelbrecht, "Markov decision processes with delays and asynchronous
  cost collection", IEEE Transactions on Automatic Control, 2003.
- T. J. Walsh, A. Nouri, L. Li, M. L. Littman, "Learning and planning in environments with delayed
  feedback", Autonomous Agents and Multi-Agent Systems, 2009.
- J. Tan et al., "Sim-to-Real: Learning Agile Locomotion For Quadruped Robots", RSS 2018.
- X. B. Peng et al., "Sim-to-Real Transfer of Robotic Control with Dynamics Randomization", ICRA
  2018.
- L. Pinto et al., "Asymmetric Actor Critic for Image-Based Robot Learning", RSS 2018.
- OpenAI, "Learning Dexterous In-Hand Manipulation", 2018, and "Solving Rubik's Cube with a Robot
  Hand", 2019.
- J. Hwangbo et al., "Learning agile and dynamic motor skills for legged robots", Science Robotics,
  2019.
- Y. Chebotar et al., "Closing the Sim-to-Real Loop: Adapting Simulation Randomization with Real
  World Experience", ICRA 2019.
- S. Ramstedt, C. Pal, "Real-Time Reinforcement Learning", NeurIPS 2019.
- J. Lee et al., "Learning quadrupedal locomotion over challenging terrain", Science Robotics, 2020.
- A. Kumar et al., "RMA: Rapid Motor Adaptation for Legged Robots", RSS 2021.
- Z. Xie et al., "Dynamics Randomization Revisited: A Case Study for Quadrupedal Locomotion", ICRA
  2021.
- Y. Bouteiller et al., "Reinforcement Learning with Random Delays", ICLR 2021.
- B. Chen et al., "Delay-Aware Model-Based Reinforcement Learning for Continuous Control",
  Neurocomputing, 2021.
- S. Mysore et al., "Regularizing Action Policies for Smooth Control with Reinforcement Learning",
  ICRA 2021.
- N. Rudin et al., "Learning to Walk in Minutes Using Massively Parallel Deep Reinforcement
  Learning", CoRL 2021.
- G. Ji et al., "Concurrent Training of a Control Policy and a State Estimator for Dynamic and
  Robust Legged Locomotion", IEEE Robotics and Automation Letters, 2022.
