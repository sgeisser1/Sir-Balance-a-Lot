# Kalman filter: quick start
What a Kalman filter does and whether our system needs one. Related: [dynamics](dynamics.md), [hardware research](../research/hardware.md) (timing and camera latency).

# 1. Introduction
**Purpose.** A Kalman filter combines a **model** (what the system should do) with **measurements** (what the sensors say) into one state estimate $\hat x$ and its uncertainty $P$. It smooths noise, infers states nobody measures, compensates known delay, and merges sensors with different rates and delays.

**Model and measurement**, with process noise $w \sim \mathcal N(0, Q)$ and measurement noise $v \sim \mathcal N(0, R)$:

$$x_{k+1} = f(x_k, u_k) + w_k, \qquad z_k = h(x_k) + v_k$$

**Predict** (every step, from the model and the applied torque $u$):

$$\hat x^- = f(\hat x, u), \qquad P^- = F P F^\top + Q$$

**Update** (when a measurement $z$ arrives):

$$K = P^- H^\top (H P^- H^\top + R)^{-1}, \qquad \hat x = \hat x^- + K\,(z - h(\hat x^-))$$

- $F$, $H$ are the Jacobians of $f$, $h$ (plain matrices for a linear system).
- $K$ is the **gain**: a noisy measurement (large $R$) gets a small $K$, an unreliable model (large $Q$) a large $K$.
- $z - h(\hat x^-)$ is the **innovation**. If it is large and one-sided, the model or the noise values are wrong, so it doubles as a diagnostic.
- Tuning is mostly choosing $Q$ and $R$; raising $Q$ absorbs model mismatch.

**Delay.** Run the update at the frame's capture time $t - d$, then predict forward to now with the logged torques. This needs a timestamp per measurement and a torque log (see the sync procedure in the hardware research).

**Variants.**
| Variant | Model | Use when |
|---|---|---|
| Kalman filter (KF) | Linear | Balancing near upright (about 20–30° of tilt) |
| Extended KF (EKF) | Nonlinear, linearized at each step | Swing-up; reuse the simulator's dynamics for $f$ |
| Unscented KF (UKF) | Nonlinear, no Jacobians | Strong nonlinearity, or $F$ hard to derive |

A linear KF is wrong far from upright. Delay compensation by forward simulation works at any angle if $f$ is the nonlinear model.

# 2. Our System
## 2.1 What is measured
State $x = [\alpha, \dot\alpha, \beta, \dot\beta]$, torque $u = Q_\alpha$.

| Quantity | Source | Quality |
|---|---|---|
| $\alpha$, $\dot\alpha$ | Encoder via the STM32 | Accurate, kHz, no delay |
| $\beta$ | Camera, about 120 Hz | Pixel noise, delay of tens of ms |
| $\dot\beta$ | Nothing | Differencing frames amplifies noise |

So the filter's real job is $\beta$ and $\dot\beta$. $\alpha$ comes from the encoder and enters the filter as a known input.

## 2.2 Simulation only
The simulator knows the true state, so **no filter is needed** to train or test a controller.

A filter becomes a component to build and test when the simulation includes sensor effects (the camera model with noise and delay). Then it matters for the following cases:
- a learned agent that receives the filtered state (2.4, route B),
- a rehearsal of the real pipeline before hardware exists.

## 2.3 Real system with LQR
LQR is state feedback, $u = -K_{lqr}\,x$, so it needs the full state and **requires an estimator**. KF plus LQR is called LQG.
- **Valid range:** LQR is designed on the linearization at upright, so it only balances near upright. A **linear KF** matches that range, so it is the natural choice.
- **Delay:** replay the torque log from the frame time to now before computing $u$. Without it the loop sees a state tens of ms old, which cuts the stability margin.
- **Swing-up:** LQR cannot do it. Swing-up needs another controller (energy-based, or learned), so an estimator that works at large angles (EKF) is only needed if that controller needs the state.

## 2.4 Real system with a learned agent (PPO or similar)
The delay makes a single measurement non-Markov: it no longer determines the current state. There are two routes to fix this.

**Route A: no filter, the policy gets history.**
- Observation: the last few $\beta$ and $\alpha$ readings and the last $d$ applied torques. With the torque history, the observation is Markov again.
- Training: randomize delay and measurement noise in simulation, because the real values are still uncertain.
- Pros: fewest components, and one training loop.
- Cons: the policy's internal estimate cannot be inspected, and it fails silently if the real noise or delay is outside the randomized range.

**Route B: a filter feeds the policy.**
- Observation: the filtered estimate $\hat x$ at the current time.
- Training: the same filter must run in the simulation loop, with the same noise models. Otherwise the real input distribution differs from training.
- Pros: debuggable through the innovation; velocity and delay compensation are handled outside the policy, so the network can stay small.
- Cons: one more component to tune ($Q$, $R$); filter errors become observation noise the policy never saw, unless they are simulated.

**Either route:** an asymmetric actor-critic can help. The critic sees the true simulated state, and the actor sees only what will exist on hardware.

**Model mismatch.** Both routes depend on the model. The filter uses it only for short predictions (the delay window and the gaps between frames), so mismatch gives bounded errors that a larger $Q$ absorbs. A learned policy depends on the simulator everywhere, and its failures are not visible. The innovation makes a filter's failures visible.

## 2.5 Choosing an implementation
| Situation | Estimator | Why |
|---|---|---|
| Simulation only, true state | None | Nothing to estimate |
| Simulation with camera model, agent on history | None | History replaces the filter |
| Real, LQR near upright | Linear KF, state $[\beta, \dot\beta]$ with $\alpha$ as input | Linear controller, linear range |
| Real, learned agent on history | None; run a KF alongside for diagnostics | Cheapest start |
| Real, learned agent on filtered state, balance only | Linear KF, simulated in training | Clean inputs, small policy |
| Real, learned agent on filtered state, with swing-up | EKF (UKF if the Jacobian is painful) | Large angles |

**Suggested path:**
1. Build a linear KF for $\beta, \dot\beta$, and test it on logged data against frame differencing.
2. Use it with LQR near upright as a baseline.
3. Train PPO with history first. Add the filtered route only if the history policy shows velocity or delay problems.
4. Add an EKF when swing-up is in scope.

# 3. References
- R. E. Kalman, "A New Approach to Linear Filtering and Prediction Problems", 1960.
- G. Welch and G. Bishop, "An Introduction to the Kalman Filter", UNC TR 95-041. Short and readable.
- S. Thrun, W. Burgard, D. Fox, *Probabilistic Robotics*, ch. 3 (Kalman and extended Kalman filters).
- S. Särkkä, *Bayesian Filtering and Smoothing*, for the unscented filter and delayed measurements.
