# Training runs of the swing-up task

Which run builds on which, what changed, and what came out. The runs themselves are in
`isaac/logs/rsl_rl/disk_rod/<run>/` and are not in Git, so this file is the only shared record.
All runs here use `SBAL_MODEL=test_rig`, task `Sbal-Disk-Rod`, seed 42 and 4096 robots.

## Which strategy learns to stand

The task with every disturbance on (randomized physics, sensor noise and offset, camera delay)
was tried in three ways. The details are in the result sections further down.

![Reward for standing of the probe runs, grouped by strategy](training_strategies.png)

| Strategy | Runs | Iterations | Reward for standing at the end (of 0.5) | Mean reward at the end |
|---|---|---|---|---|
| 1 Everything on from the start | `28_17-22-40` | 16600 | 0.001 | 11 |
| 1 Sensor noise from the start, no delay | probe B | 3000 | 0.001 | 11.9 |
| 1 Everything on, critic sees the true state | probe D | 3000 | 0.001 | 11.9 |
| 2 No sensor noise, no delay | probes A, F | 3000, 2000 | 0.31, 0.32 | 21.3, 23.3 |
| 2 No sensor noise, delay always 10 ms | probe I | 2000 | 0.33 | 19.6 |
| 2 No sensor noise, delay always 20 ms | probes J, J2 | 6000 | 0.33 | 22.9 |
| 2 No sensor noise, delay 10 or 20 ms | probe G | 2000 | 0.0005 | 11.7 |
| 3 Step by step: delay 20 ms, then 10 or 20 ms, then noise growing to full | probes J, J2, L, M | 11000 | 0.12 | 18.0 |

- Strategy 1 never finds standing. A policy that only swings earns a mean reward of about 12.
- Strategy 2 shows that the delay alone only postpones standing: it appears at about iteration
  750 without delay, 1500 with 10 ms and 2300 with 20 ms.
- Strategy 3 is the only one that stands with everything on. Each new disturbance costs reward
  at first; the stages were too short for the policy to settle.

All numbers are from the training log (with exploration noise), one seed per run. The figure is
made from the TensorBoard logs and is not regenerated automatically.

## Lineage

```
2026-12-25_13-34-34   from scratch, iterations 0 to 9999

2026-12-25_17-19-32   from scratch, iterations 0 to 9999
  └─ 2026-12-25_22-15-35   iterations 10000 to 14998, same settings
       └─ 2026-12-26_11-34-23   iterations 14998 to 19997, friction randomized
            └─ 2026-12-26_12-28-46   iterations 19997 to 24996, standing still rewarded more
                 └─ 2026-12-26_15-25-09   iterations 24996 to 29471 (crashed), a standing rod that falls ends the episode

2026-12-27_22-44-47   from scratch, iterations 0 to 9999, all settings of the runs above
  └─ 2026-12-28_00-34-36   iterations 9999 to 29998, same settings

2026-12-28_14-09-34   from scratch, iterations 0 to 9999, the policy sees its last five steps

2026-12-28_17-22-40   from scratch, iterations 0 to 16600 (stopped), everything randomized

2026-12-28_22-55-12   from scratch, iterations 0 to 3950 (stopped), everything randomized, camera delay about 20 ms

2026-12-28_23-43-02_probeA_physics_only            from scratch, iterations 0 to 2999
2026-12-29_00-19-44_probeB_plus_sensor_noise       from scratch, iterations 0 to 2999
2026-12-29_01-04-33_probeC_plus_delay_10_or_20ms   from scratch, iterations 0 to 2999

2026-12-29_08-44-20_probeD_true_state_critic                from scratch, iterations 0 to 2999
2026-12-29_09-21-35_probeE_critic_and_noise_ramp            from scratch, stopped, not valid (bug)
2026-12-29_10-01-10_probeE2_critic_and_noise_ramp           from scratch, iterations 0 to about 1770 (stopped)
2026-12-29_10-35-01_probeF_critic_no_noise_no_delay         from scratch, iterations 0 to 1999
2026-12-29_11-21-46_probeG_critic_no_noise_delay_10_or_20ms from scratch, iterations 0 to 1999
2026-12-29_12-27-28_probeI_critic_no_noise_delay_10ms_fixed from scratch, iterations 0 to 1999
2026-12-29_12-51-42_probeJ_critic_no_noise_delay_20ms_fixed from scratch, iterations 0 to 1999
  └─ 2026-12-29_13-40-09_probeJ2_from_J_delay_20ms_fixed      iterations 1999 to 5998
       └─ 2026-12-29_14-29-37_probeL_from_J2_delay_10_or_20ms   iterations 5998 to 7997
            └─ 2026-12-29_14-53-54_probeM_from_L_noise_ramp       iterations 7997 to 10996

2026-12-29_12-27-28_probeI_critic_no_noise_delay_10ms_fixed (listed above)
  └─ 2026-12-29_13-14-50_probeK_from_I_delay_10_or_20ms       iterations 1999 to 3998

2026-12-29_19-18-52_stage1_delay_20ms_no_noise   from scratch, iterations 0 to 4999
  └─ 2026-12-29_22-10-28_stage2_delay_10_or_20ms_no_noise   iterations 4999 to 10998
       └─ 2026-12-30_00-32-54_stage3_noise_by_performance              iterations 10998 to 16997

2026-12-30_00-35-41_probeN_delay_mix_with_camera_age                from scratch, iterations 0 to 3999
2026-12-30_02-04-54_probeO_delay_mix_baseline                       from scratch, iterations 0 to 3999
2026-12-30_03-05-44_probeP_one_run_camera_age_noise_by_performance  from scratch, iterations 0 to 3350 (PC hang)
  └─ 2026-12-30_10-51-19_probeP2_continued                             iterations 3350 to 8999
2026-12-30_03-36-28_probeQ_one_run_noise_by_performance                        from scratch, iterations 0 to 2050 (PC hang)
  └─ 2026-12-30_10-53-22_probeQ2_continued                             iterations 2050 to 8999

2026-12-30_12-52-44_speed_from_angle_difference   from scratch, iterations 0 to 8999
2026-12-30_12-55-28_smooth_torque_reward          from scratch, iterations 0 to 8999
2026-12-30_13-15-11_strobe_measurement            from scratch, iterations 0 to 8999
2026-12-30_13-29-20_rod_seen_flag                 from scratch, iterations 0 to 8999
2026-12-30_18-01-32_frame_bursts_with_flag        from scratch, iterations 0 to 8999
2026-12-30_18-01-37_frame_bursts_without_flag     from scratch, iterations 0 to 8999
2026-12-30_21-58-09_encoder_now_frame_bursts      from scratch, iterations 0 to 8999
2026-12-30_21-55-08_encoder_delayed_no_frame_loss from scratch, iterations 0 to 8999

2026-12-31_01-32-32_long_run_40000                from scratch, iterations 0 to 39999
2026-12-31_01-32-33_seed1_encoder_delayed         from scratch, iterations 0 to 2999
2026-12-31_01-32-41_seed2_encoder_delayed         from scratch, iterations 0 to 2999
2026-12-31_01-32-37_seed1_encoder_now             from scratch, iterations 0 to 2999
2026-12-31_01-32-46_seed2_encoder_now             from scratch, iterations 0 to 2999

2026-12-29_10-35-01_probeF_critic_no_noise_no_delay         (listed above)
  └─ 2026-12-29_12-00-08_probeH_from_F_add_delay_10_or_20ms   iterations 1999 to 3998
```

## Runs

| Run | Builds on | Iterations | Code | Change against the run it builds on, or against the run before |
|---|---|---|---|---|
| `2026-12-25_13-34-34` | nothing | 0 to 9999 | `167c68c` | First swing-up setup: starts anywhere on the circle, energy reward, an episode ends only by time. |
| `2026-12-25_17-19-32` | nothing | 0 to 9999 | `18b537e` | New reward `rod_standing_centered` (hinge on top). 10 % of the episodes start hanging at rest. |
| `2026-12-25_22-15-35` | `17-19-32/model_9999` | 10000 to 14998 | `18b537e` | None, only trained longer. |
| `2026-12-26_11-34-23` | `22-15-35/model_14998` | 14998 to 19997 | `2b60e15` plus uncommitted change | `FRICTION_RANGE = (0.3, 3.0)`: each robot gets 0.3 to 3 times the friction of both bearings. |
| `2026-12-26_12-28-46` | `26_11-34-23/model_19997` | 19997 to 24996 | as above, plus command-line overrides | `speed_scale` of `rod_standing` and `rod_standing_centered` from 1.0 to 0.2, set on the command line (`env.rewards.<term>.params.speed_scale=0.2`), not in `env_cfg.py`. |
| `2026-12-26_15-25-09` | `26_12-28-46/model_24996` | 24996 to 29471, crashed | `5ce32ae` plus command-line overrides | Termination `rod_fell` with penalty 5. `speed_scale=0.2` kept on the command line as in the run before. |
| `2026-12-27_22-44-47` | nothing | 0 to 9999 | `5a1a324` | Same settings as `26_15-25-09` (friction randomized, `speed_scale = 0.2` now in `env_cfg.py`, termination `rod_fell`), but from scratch. |
| `2026-12-28_00-34-36` | `27_22-44-47/model_9999` | 9999 to 29998 | `5a1a324` | Nothing, only more iterations, to reach about as many as the chained runs. |
| `2026-12-28_14-09-34` | nothing | 0 to 9999 | `22abc52` | The policy sees the last 5 control steps (0.05 s) instead of one, and in each step also its last motor command: 35 inputs instead of 6. New termination `too_fast` (a joint above 100 rad/s), see below. |
| `2026-12-28_17-22-40` | nothing | 0 to 16600, stopped | `5cc8191` | All randomization on: rod and disk mass x 0.8 to 1.2, rotor inertia x 0.5 to 2, torque gain x 0.9 to 1.1, cogging x 0.5 to 1.5 (nominal 0.01 Nm, a placeholder), encoder speed noise 0.1 rad/s, camera offset +-0.02 rad, angle noise 0.01 rad, speed noise 0.3 rad/s, delay 20 to 60 ms. Friction x 0.3 to 3 as before. |
| `2026-12-28_22-55-12` | nothing | 0 to 3950, stopped | `b0bb8f5` | Camera delay 10 to 30 ms (1 to 3 steps), redrawn at each step with a chance of 0.5, instead of 20 to 60 ms fixed per episode. Everything else as in `28_17-22-40`. |
| `2026-12-28_23-43-02_probeA_physics_only` | nothing | 0 to 2999 | `b0bb8f5` plus command-line overrides | Probe: physics randomized, all sensor disturbances off (noise, offset and delay set to zero on the command line). |
| `2026-12-29_00-19-44_probeB_plus_sensor_noise` | nothing | 0 to 2999 | `b0bb8f5` plus command-line overrides | Probe: as A, plus sensor noise and camera offset. No delay. |
| `2026-12-29_01-04-33_probeC_plus_delay_10_or_20ms` | nothing | 0 to 2999 | `b0bb8f5` plus command-line overrides | Probe: as B, plus a camera delay of 1 or 2 steps, fixed per episode. |
| `2026-12-29_08-44-20_probeD_true_state_critic` | nothing | 0 to 2999 | `b2ac0c5` plus command-line overrides | Probe: the critic sees the true state and the friction (9 numbers) instead of the policy's inputs. Sensor noise full from the start (ramp set to (0, 0)), delay 1 or 2 steps. |
| `2026-12-29_09-21-35_probeE_critic_and_noise_ramp` | nothing | stopped | `b2ac0c5` | Not valid: the noise ramp changed a copy of the configuration that the simulation does not read, so the noise was full from the start and the run repeated probe D number for number. Fixed in `4535eab`. |
| `2026-12-29_10-01-10_probeE2_critic_and_noise_ramp` | nothing | 0 to about 1770, stopped | `4535eab` | Probe: as D, but the sensor noise grows from zero at iteration 500 to full at iteration 3000. Delay 1 or 2 steps from the start. |
| `2026-12-29_10-35-01_probeF_critic_no_noise_no_delay` | nothing | 0 to 1999 | `4535eab` plus command-line overrides | Probe: critic with true state, no sensor noise (ramp start moved to step 1e8), no delay. Probe A with the new critic. |
| `2026-12-29_11-21-46_probeG_critic_no_noise_delay_10_or_20ms` | nothing | 0 to 1999 | `4535eab` plus command-line overrides | Probe: as F, plus the camera delay of 1 or 2 steps, fixed per episode. |
| `2026-12-29_12-00-08_probeH_from_F_add_delay_10_or_20ms` | `probeF/model_1999` | 1999 to 3998 | `86b11f3` plus command-line overrides | Probe: the standing policy of F gets the camera delay of 1 or 2 steps. No sensor noise. |
| `2026-12-29_12-27-28_probeI_critic_no_noise_delay_10ms_fixed` | nothing | 0 to 1999 | `86b11f3` plus command-line overrides | Probe: as G, but the delay is always 1 step (10 ms). |
| `2026-12-29_12-51-42_probeJ_critic_no_noise_delay_20ms_fixed` | nothing | 0 to 1999 | `48f03d6` plus command-line overrides | Probe: as I, but the delay is always 2 steps (20 ms). |
| `2026-12-29_13-14-50_probeK_from_I_delay_10_or_20ms` | `probeI/model_1999` | 1999 to 3998 | `48f03d6` plus command-line overrides | Probe: the policy of I, which stands with 10 ms, gets the delay of 1 or 2 steps. No sensor noise. |
| `2026-12-29_13-40-09_probeJ2_from_J_delay_20ms_fixed` | `probeJ/model_1999` | 1999 to 5998 | `f4418f2` plus command-line overrides | Probe: J continued with the same settings (delay always 20 ms, no sensor noise). |
| `2026-12-29_14-29-37_probeL_from_J2_delay_10_or_20ms` | `probeJ2/model_5998` | 5998 to 7997 | `c605dfb` plus command-line overrides | Probe: the policy that stands with 20 ms gets the delay of 1 or 2 steps, fixed per episode. No sensor noise. |
| `2026-12-29_14-53-54_probeM_from_L_noise_ramp` | `probeL/model_7997` | 7997 to 10996 | `c605dfb` plus command-line overrides | Probe: sensor noise grows from zero to full over the first 2000 iterations of this run (`start_step=0 end_step=32000`), then 1000 iterations with full noise. Delay 1 or 2 steps. |
| `2026-12-29_19-18-52_stage1_delay_20ms_no_noise` | nothing | 0 to 4999 | `928720b` plus command-line overrides | Long run, stage 1: delay always 20 ms (`rod_camera.delay_min_lag=2 delay_max_lag=2`), no sensor noise (ramp start moved to step 1e8). Strategy 3 with longer stages. |
| `2026-12-29_22-10-28_stage2_delay_10_or_20ms_no_noise` | stage 1, last checkpoint | 4999 to 10998 | `928720b` plus command-line overrides | Long run, stage 2: delay 1 or 2 steps, still no sensor noise. 6000 iterations instead of the 2000 of probe L, which had not settled. The noise follows in a later stage. |
| `2026-12-30_00-32-54_stage3_noise_by_performance` | stage 2, `model_10998` | 10998 to 16997 | `ad232cb` | Long run, stage 3: the sensor noise grows by performance (`adapt_sensor_noise`): every 100 iterations by 0.05 if the reward for an upright rod is above 0.85, back by 0.05 below 0.75. Delay 1 or 2 steps. No overrides. |
| `2026-12-30_00-35-41_probeN_delay_mix_with_camera_age` | nothing | 0 to 3999 | `2645a97` plus an uncommitted change and a command-line override | Probe: the policy gets one more input per step, the age of the camera measurement (lag divided by 2), 40 inputs instead of 35. Delay 1 or 2 steps from the start, no sensor noise (`grow_above=10`). The change exists only in a scratch copy of the code. |
| `2026-12-30_02-04-54_probeO_delay_mix_baseline` | nothing | 0 to 3999 | `2645a97` plus a command-line override | Probe: as N without the age input. This is probe G with twice the iterations. |
| `2026-12-30_03-05-44_probeP_one_run_camera_age_noise_by_performance` | nothing | 0 to 8999 | `2645a97` plus the uncommitted change of N | Probe: everything in one run: delay 1 or 2 steps from the start, age input, sensor noise by performance. |
| `2026-12-30_03-36-28_probeQ_one_run_noise_by_performance` | nothing | 0 to 8999 | `46f40d0` | Probe: as P without the age input, i.e. the code as committed, no overrides. |
| `2026-12-30_12-52-44_speed_from_angle_difference` | nothing | 0 to 8999 | `59d15ad` | The camera's rod speed is the difference of two successive measured angles divided by 10 ms, as on the real rig, instead of the true speed plus 0.3 rad/s of noise. With the angle noise of 0.01 rad this is a speed noise of 1.4 rad/s. Compare with probe Q. |
| `2026-12-30_12-55-28_smooth_torque_reward` | nothing | 0 to 8999 | `6049901` | As the run before, plus: new reward `torque_change` (squared change of the policy output, weight -0.1), and `speed_scale` of both standing rewards from 0.2 to 0.5 rad/s. Two changes at once. |
| `2026-12-30_13-15-11_strobe_measurement` | nothing | 0 to 8999 | `60cbfdc` | As the run before, plus: the disk angle and speed are delayed like the rod (the encoder is read at the camera's strobe), and 1 % of the camera frames are lost (the rod values of the frame before are repeated). Two changes at once. |
| `2026-12-30_13-29-20_rod_seen_flag` | nothing | 0 to 8999 | `2577b8b` | As the run before, plus one more input per step: `rod_seen`, 0 when the camera lost the rod in that frame. 40 inputs instead of 35, so earlier checkpoints do not fit this code. |
| `2026-12-30_18-01-32_frame_bursts_with_flag` | nothing | 0 to 8999 | `7eb4da6` | As the run before, but the camera loses the rod for 1 to 3 frames in a row, about 5 % of all frames instead of 1 %. |
| `2026-12-30_18-01-37_frame_bursts_without_flag` | nothing | 0 to 8999 | `7eb4da6` | As the run before with `env.observations.policy.sensors.params.report_lost_frames=false`: `rod_seen` is always 1, so the policy is not told about lost frames. Started 5 s later, same seed. |
| `2026-12-30_21-58-09_encoder_now_frame_bursts` | nothing | 0 to 8999 | `b32dbf3` + patch | Probe: as `frame_bursts_with_flag`, but the disk angle and speed reach the policy without delay. Code not in the repository (`isaac/outputs/encoder_now_experiment.patch`, not in git). |
| `2026-12-30_21-55-08_encoder_delayed_no_frame_loss` | nothing | 0 to 8999 | `b32dbf3` | Probe: as `frame_bursts_with_flag` with `env.observations.policy.sensors.params.frame_loss_prob=0.0`: no frame is lost. |
| `2026-12-31_01-32-32_long_run_40000` | nothing | 0 to 39999 | `a7cc645` | The code as committed (encoder delayed, about 5 % of frames lost, flag), 40000 iterations: does the standing get calmer with much more training? |
| `2026-12-31_01-32-33_seed1_encoder_delayed`, `..._seed2_encoder_delayed` | nothing | 0 to 2999 | `a7cc645` | Probes: the code as committed with `agent.seed=1` and `agent.seed=2` instead of 42. |
| `2026-12-31_01-32-37_seed1_encoder_now`, `..._seed2_encoder_now` | nothing | 0 to 2999 | `a7cc645` + patch | Probes: as `encoder_now_frame_bursts` with `agent.seed=1` and `agent.seed=2`. |

The run `2026-12-25_16-38-42` was stopped right after its start and is not used.

## Results

Measured from the hanging pose (alpha = pi, beta = 0, at rest), 64 robots, each start shifted by
up to 0.2 rad, without exploration noise. "Swing" is the distance between the two turning points
during the last 3 of 10 s.

| Checkpoint | Stand at the end | Time until up (median) | Rod swing | Disk swing | Note |
|---|---|---|---|---|---|
| `13-34-34/model_9999` | 64 of 64 | 0.91 s | not measured | not measured | Disk rests up to 19° off the top. |
| `17-19-32/model_9999` | 64 of 64 | 0.99 s | not measured | not measured | Disk rests about 11° off the top. |
| `22-15-35/model_14998` | 64 of 64 | not measured | 1.27° | 20.7° | Slow stick-slip motion, period about 3.3 s. |
| `26_11-34-23/model_19997` | 0 of 64 | not measured | – | – | Stands still for about 4 s, then lets the rod fall and swings up again, over and over. |
| `26_12-28-46/model_24996` | 64 of 64 | not measured | 0.06° | 6.4° | Each robot lets the rod fall once between 2 and 7 s and swings up again. Disk rests about 14° off the top. |
| `26_15-25-09/model_29300` | 3 of 64 | not measured | – | – | Each robot lets the rod fall twice between 2 and 10 s. Disk rests about 35° off the top. |
| `27_22-44-47/model_9999` | 64 of 64 | not measured | 0.80° | 37.3° | No robot lets the rod fall. The disk swings slowly around the top, period about 3 s. |
| `28_00-34-36/model_29998` | 64 of 64 | not measured | 0.99° | 23.4° | 2 of 64 robots let the rod fall once. Disk swings slowly, period about 3 s, about 18° off the top. |
| `28_14-09-34/model_9999` | 64 of 64 | not measured | 0.47° | 3.7° | No robot lets the rod fall. Disk rests about 2° off the top. |
| `28_17-22-40/model_16600` | not measured | – | – | – | Did not learn to stand, see below. |
| `28_22-55-12/model_3950` | not measured | – | – | – | Did not learn to stand, see below. |

The first two rows ran for 9 s instead of 10 s.

### What the friction does to `22-15-35/model_14998`

The same checkpoint, with the friction scaled after training:

| Friction | Stand at the end | Rod swing | Disk swing |
|---|---|---|---|
| as trained | 64 of 64 | 1.27° | 20.7° |
| disk only x 0.05 | 64 of 64 | 1.07° | 17.1° |
| rod bearing only x 0.05 | 64 of 64 | 0.28° | 8.9° |
| both x 0.05 | 64 of 64 | 0.06° | 1.3° |
| both x 3 | 0 of 64 | – | – |

The residual motion comes mostly from the dry friction of the rod bearing (0.00005 Nm, a
placeholder until the real bearing is measured). With three times the friction the policy fails,
which is why the next run randomizes the friction.

### Friction randomization, first attempt (`26_11-34-23/model_19997`)

Friction of both bearings set to a fixed factor after training, same test as above:

| Friction | `22-15-35/model_14998` (no randomization) | `26_11-34-23/model_19997` (randomized 0.3 to 3) |
|---|---|---|
| x 0.3 | 64 of 64, rod swing 0.35°, disk swing 9.8° | 64 of 64, rod swing 0.31°, disk swing 5.8° |
| x 0.6 | not measured | 64 of 64, rod swing 0.64°, disk swing 16.4° |
| x 1 | 64 of 64, rod swing 1.27°, disk swing 20.7° | 0 of 64 |
| x 2 | not measured | 0 of 64 |
| x 3 | 0 of 64 | 0 of 64 |

"0 of 64" for the randomized policy at x 1 does not mean it never stands: every robot is up
after 2 s and stands very still, but the disk creeps away (about 5° to 20° within 2.5 s), the rod
falls and the policy swings it up again, roughly every 4.5 s. So after 5000 more iterations the
policy got better at low friction and worse at the nominal and at high friction. The mean
training reward did not show this (26.1 at the start of the run, 26.4 at the end).

The randomization itself works as intended: over 2000 robots the dry friction of the disk spans
0.0006 to 0.006 Nm and that of the rod bearing 0.000015 to 0.00015 Nm, with the median at the
nominal value.

A likely reason, not tested: the policy sees only the current angles and speeds, so it cannot
tell how much friction its robot has and must use one behavior for all of them.

### Standing still rewarded more (`26_12-28-46/model_24996`)

| Friction | Stand during the last 3 s | Rod swing | Disk swing | Falls per robot after the first 2 s |
|---|---|---|---|---|
| x 0.3 | 64 of 64 | 0.05° | 12.6° | 0 |
| x 1 | 64 of 64 | 0.06° | 6.4° | 1 |
| x 3 | 0 of 64 | – | – | 4 |

The rod now stands much calmer (0.06° instead of 1.27° at the nominal friction), but the policy
still lets it fall and swings up again: once in 10 s at the nominal friction, four times at three
times the friction. The mean training reward (25.2 at the end) is not comparable with the earlier
runs, because the reward changed.

### A standing rod that falls ends the episode (`26_15-25-09/model_29300`)

| Friction | Stand during the last 3 s | Rod swing | Disk swing | Falls per robot after the first 2 s |
|---|---|---|---|---|
| x 0.3 | 64 of 64 | 0.12° | 6.4° | 0 |
| x 1 | 3 of 64 | – | – | 2 |
| x 3 | 0 of 64 | – | – | 4 |

The termination with its penalty did not help within 4300 iterations: at the nominal friction
the rod falls twice in 10 s instead of once. During training the share of episodes that ended by
a fall stayed between 1 % and 3 % and did not go down.

The run crashed at iteration 29471 with `RuntimeError: normal expects all elements of std >= 0.0`.
In the 100 iterations before, the mean reward dropped from 24 to 8 and the exploration noise
rose from 0.01 to 0.06. `model_29300` is the last checkpoint before that; the later ones should
not be used.

### From scratch with all settings (`27_22-44-47/model_9999`)

| Friction | Stand during the last 3 s | Rod swing | Disk swing | Falls per robot after the first 2 s |
|---|---|---|---|---|
| x 0.3 | 64 of 64 | 0.30° | 3.0° | 0 |
| x 1 | 64 of 64 | 0.80° | 37.3° | 0 |
| x 3 | 0 of 64 | – | – | 4 |

The run finished without a crash (mean training reward 23.5, exploration noise 0.01, 0.5 % of
the episodes ended by a fall). At the nominal friction no robot lets the rod fall any more, which
none of the three fine-tuned runs reached. The price is a large slow motion of the disk (37°
between the turning points, period about 3 s) while the rod stays within 0.8°. At 0.3 times the
friction the disk rests about 15° off the top. Three times the friction still fails.

So starting from scratch helped where fine-tuning did not, which fits the explanation with the
shrunk exploration noise, but one run with one seed does not prove it.

### From scratch, continued to 30000 iterations (`28_00-34-36/model_29998`)

| Friction | Stand during the last 3 s | Rod swing | Disk swing | Falls per robot after the first 2 s |
|---|---|---|---|---|
| x 0.3 | 64 of 64 | 0.30° | 5.2° | 0 |
| x 1 | 64 of 64 | 0.99° | 23.4° | 0 (2 of 64 robots fall once) |
| x 3 | 0 of 64 | – | – | 2 |

20000 more iterations changed little. The mean training reward stayed flat between 24.3 and 24.9
from iteration 12000 on (24.4 at the end). At the nominal friction the disk moves less (23° instead
of 37°) but rests about 18° off the top, and two robots let the rod fall once. Three times the
friction still fails, with two falls in 10 s instead of four. The run did not crash.

So more training time is not what is missing. With the same number of iterations, the run from
scratch is clearly better than the chained runs (`26_15-25-09/model_29300`: 3 of 64 stand at the
nominal friction).

### The policy sees its last five steps (`28_14-09-34/model_9999`)

| Friction | Stand during the last 3 s | Rod swing | Disk swing | Falls per robot after the first 2 s |
|---|---|---|---|---|
| x 0.3 | 64 of 64 | 0.16° | 1.5° | 0 |
| x 1 | 64 of 64 | 0.47° | 3.7° | 0 |
| x 3 | 64 of 64 | 1.76° | 10.0° | 0 |

The first policy that handles the whole friction range: no robot lets the rod fall at any of the
three friction levels, and the disk rests within about 2° of the top. At the nominal friction the
disk moves 3.7° instead of 37° (`27_22-44-47/model_9999`, same number of iterations, no memory).
The slow motion with a period of about 3 s is gone; what remains is a small motion at about
1.3 Hz that grows with the friction. The mean training reward ended at 25.1 (without memory:
23.5 after 10000 and 24.4 after 30000 iterations).

This fits the explanation that a policy without memory cannot tell the friction of its robot. It
is one run with one seed, and it changed three things at once (five steps instead of one, the
last motor command as an input, the termination `too_fast`), so it does not show which of them
is needed.

### Everything randomized at once (`28_17-22-40`, stopped)

The run did not learn: the mean training reward stayed between 10 and 11 from the start to
iteration 16600, where it was stopped, and the reward for standing stayed near zero. The run
with memory and only the friction randomized had 25 after 10000 iterations.

To find the cause, `28_14-09-34/model_9999` (trained with randomized friction only) was tested
against each disturbance alone, at the nominal friction, 64 robots from the hanging pose, 10 s:

| Disturbance | Stand during the last 3 s | Rod swing | Robots without a fall after the first 2 s |
|---|---|---|---|
| none | 64 of 64 | 0.47° | 64 |
| rod and disk mass x 0.8 to 1.2 | 64 of 64 | 0.44° | 64 |
| rotor inertia x 0.5 to 2 | 64 of 64 | 0.38° | 64 |
| torque gain x 0.9 to 1.1 | 64 of 64 | 0.44° | 64 |
| cogging x 0.5 to 1.5 | 64 of 64 | 0.73° | 64 |
| encoder speed noise 0.1 rad/s | 64 of 64 | 3.0° | 64 |
| camera angle noise 0.01 rad | 64 of 64 | 1.3° | 64 |
| camera offset +-0.02 rad | 54 of 64 | 2.2° | 50 |
| camera speed noise 0.3 rad/s | 59 of 64 | 9.6° | 55 |
| camera delay 20 to 60 ms | 0 of 64 | – | 0 (about 17 falls per robot) |

The camera delay stands out. The test shows what upsets a policy that never saw the disturbance;
that the delay also keeps a new policy from learning is likely, not proven. The next run keeps
everything on and shortens the delay to about 20 ms with jitter, the estimate for the real camera.

### Which group of disturbances stops the learning (probes A, B, C)

The run with the shorter camera delay (`28_22-55-12`) got stuck like the one before (mean reward
11.7 at iteration 3000). Three probes of 3000 iterations each then narrowed it down:

| Probe | Switched on | Mean reward at 1000 / 2000 / 3000 | Reward for standing at the end |
|---|---|---|---|
| A | physics only | 19.8 / 21.4 / 21.3 | 0.31 |
| B | A plus sensor noise and camera offset | 11.5 / 11.0 / 11.9 | 0.001 |
| C | B plus camera delay of 10 or 20 ms | 11.7 / 12.3 / 12.0 | 0.001 |

The randomized physics is learnable. The sensor noise and offset alone stop the learning; the
delay is not needed for that.

### How much reward a standing policy earns under sensor noise

`28_14-09-34/model_9999` stands well but never saw sensor noise. 512 robots, 10 s, starts as in
training, no delay, friction randomized, on the CPU:

| Sensor disturbance | Reward per 10 s | Reward for standing (of 0.5) | Falls per robot | Rod speed (median) |
|---|---|---|---|---|
| none | 22.9 | 0.30 | 0.01 | 0.05 rad/s |
| camera angle noise 0.01 rad | 21.1 | 0.21 | 0.00 | 0.17 rad/s |
| encoder speed noise 0.1 rad/s | 19.2 | 0.12 | 0.01 | 0.38 rad/s |
| camera offset +-0.02 rad | 18.8 | 0.17 | 0.14 | 0.30 rad/s |
| camera speed noise 0.3 rad/s | 15.8 | 0.04 | 0.28 | 0.99 rad/s |
| all four | 13.9 | 0.03 | 0.57 | 1.16 rad/s |

With all four the rod is still up most of the time (reward for upright 0.92 of 1.0), but the
noise in the speeds shakes it at about 1.2 rad/s. The reward for standing asks for less than
0.2 rad/s (`speed_scale`), so it pays almost nothing, and the falls cost 2.9 per 10 s. A policy
that stands this way earns 13.9, the stuck policies that only swing earn about 12. So with these
noise levels standing is hardly worth more than swinging, and trying to stand is punished by the
fall penalty. This explains why the learning stops, as far as a test with a policy that was not
trained for the noise can. The camera speed noise has the largest share.

### Critic with the true state, growing noise, and the delay alone (probes D to G)

Two measures were built in: the critic sees the true state and the friction instead of the
policy's noisy inputs, and the sensor noise can grow during the training (`ramp_sensor_noise`).

| Probe | Critic | Sensor noise | Camera delay | Mean reward at 1000 / 2000 / 3000 | Reward for standing at the end |
|---|---|---|---|---|---|
| D | true state | full | 10 or 20 ms | 11.4 / 11.8 / 11.9 | 0.001 |
| E2 | true state | zero until iteration 500, then growing | 10 or 20 ms | about 10 to 12.5 until the stop at 1770 | 0.001 |
| F | true state | none | none | 20.6 / 23.3 / - | 0.32 |
| G | true state | none | 10 or 20 ms | 12.3 / 11.7 / - | 0.0005 |

- The new critic does no harm: F learns like probe A, even a little faster (23.3 against 21.4 at
  iteration 2000).
- The critic alone does not help against the noise (D).
- A camera delay of one or two steps alone stops the learning from scratch (G), without any
  noise. E2 never stood for the same reason, so it says nothing about the noise ramp.
- So there are two separate obstacles: the sensor noise (probe B, no delay) and the delay
  (probe G, no noise). Each one alone is enough.

Two more probes on the delay, both without sensor noise:

| Probe | Start | Camera delay | Mean reward at 500 / 1000 / 1500 / 2000 (iterations of this run) | Reward for standing at the end |
|---|---|---|---|---|
| H | standing policy of F | 10 or 20 ms | 11.5 / 9.2 / 10.4 / 8.8 | 0.002 |
| I | from scratch | always 10 ms | 11.7 / 12.7 / 16.2 / 19.6 | 0.33 |

- A fixed delay of 10 ms is learnable (I), but standing appears later: between iteration 1250
  and 1500 instead of 500 and 1000.
- The delay of 10 or 20 ms breaks the standing policy of F (reward 7.6 at the start of H) and it
  does not recover in 2000 iterations. Starting from a standing policy is not enough.

To separate the 20 ms as such from not knowing whether the delay is 10 or 20 ms:

| Probe | Start | Camera delay | Mean reward at 500 / 1000 / 1500 / 2000 (iterations of this run) | Reward for standing at the end |
|---|---|---|---|---|
| J | from scratch | always 20 ms | 11.8 / 12.1 / 11.8 / 12.5 | 0.001 |
| K | policy of I (stands with 10 ms) | 10 or 20 ms | 11.4 / 14.4 / 12.1 / 10.7 | 0.05 |

- A fixed delay of 20 ms is not learned within 2000 iterations (J), but it is learned soon
  after: the continuation J2 reaches a mean reward of 21.9 at iteration 2500 and stays at 22.6
  to 23.6 up to iteration 6000, reward for standing 0.33, as good as without delay. So the delay
  does not make standing impossible, it makes it later to find: about iteration 750 without
  delay, 1400 with 10 ms, 2000 to 2500 with 20 ms. Probes of 2000 iterations were too short.
- K stands a little (0.05 of 0.5), presumably the robots with 10 ms, and gets worse over time.
- A rough estimate of why 20 ms are hard: the rod alone (11.2 g, centre of mass 66 mm from the
  hinge) falls with a time constant of about 0.1 s, and faster on the light disk, whose inertia
  is about that of the rod. A delay of 20 ms plus the 10 ms control step is a third of that or
  more. That is tight but, as J2 shows, enough.

Building up in steps from the policy that stands with 20 ms:

| Probe | Start | Added | Mean reward at 500 / 1000 / 2000 / 3000 (iterations of this run) | Reward for standing at the end | Share of episodes ended by a fall |
|---|---|---|---|---|---|
| L | J2 (stands with 20 ms) | delay 10 or 20 ms | 15.9 / 13.6 / 18.3 / - | 0.18 | 0.08 |
| M | L | sensor noise growing to full | 18.4 / 17.8 / 16.6 / 18.0 | 0.12 | 0.06 |

- M is the first policy that stands with every disturbance on: randomized physics, sensor noise
  and offset, and a delay of 10 or 20 ms. The reward for standing falls from 0.17 to 0.08 while
  the noise grows and recovers to 0.12 in the 1000 iterations after; it was still rising.
- L dips to a reward of 10 at iteration 1500 before it recovers, so it had not settled when M
  started. Both would need more iterations.
- What made the difference to the stuck runs: the order. Standing is learned first, with a fixed
  delay and without noise, and the disturbances are added to a policy that stands. From scratch
  with everything on, standing was not found in 16600 iterations.
- These are numbers from the training log, with exploration noise. M is not measured from the
  hanging pose yet. Whether the earlier mixed probes (G, H, K) only needed more iterations is
  not tested.

All probes are one seed each.

### Long run in stages, stage 1 (`29_19-18-52_stage1_delay_20ms_no_noise`)

Delay always 20 ms, no sensor noise, 5000 iterations from scratch. Standing appears between
iteration 2200 and 2400, as in probes J and J2 (same seed and settings, so this is a repetition,
not an independent confirmation). At the end: mean reward 23.2, reward for standing 0.34, share
of episodes ended by a fall 0.012.

### Long run in stages, stage 2 (`29_22-10-28_stage2_delay_10_or_20ms_no_noise`)

Delay 10 or 20 ms, fixed per episode, no sensor noise, 6000 iterations on top of stage 1.

| Iteration | 5500 | 6000 | 6500 | 7000 | 8000 | 9000 | 10000 | 11000 |
|---|---|---|---|---|---|---|---|---|
| Mean reward | 14.3 | 12.4 | 12.5 | 18.1 | 21.0 | 20.5 | 20.7 | 20.3 |
| Reward for standing | 0.15 | 0.11 | 0.16 | 0.21 | 0.25 | 0.27 | 0.28 | 0.27 |
| Share of episodes ended by a fall | 0.14 | 0.33 | 0.50 | 0.11 | 0.04 | 0.07 | 0.05 | 0.04 |

- The switch costs about 2000 iterations: the policy gets worse first (half of the episodes end
  with a fall at iteration 6500) and then recovers. Probe L was stopped in exactly this phase.
- From iteration 8000 on it is stable, but below stage 1: reward for standing 0.27 instead of
  0.34, falls in 4 % of the episodes instead of 1 %. Not knowing the delay has a lasting cost.

### Long run in stages, stage 3 (`30_00-32-54_stage3_noise_by_performance`)

Sensor noise by performance (`adapt_sensor_noise`), delay 10 or 20 ms, 6000 iterations on top of
stage 2. Nothing was set by hand.

| Iteration | 11500 | 12000 | 12500 | 13000 | 13500 | 14000 | 15000 | 16000 | 17000 |
|---|---|---|---|---|---|---|---|---|---|
| Share of the full sensor noise | 0.15 | 0.40 | 0.55 | 0.70 | 0.90 | 1.0 | 1.0 | 1.0 | 1.0 |
| Reward for an upright rod | 0.92 | 0.89 | 0.87 | 0.88 | 0.88 | 0.92 | 0.93 | 0.94 | 0.92 |
| Reward for standing | 0.27 | 0.19 | 0.14 | 0.11 | 0.08 | 0.08 | 0.09 | 0.12 | 0.12 |
| Mean reward | 20.9 | 18.5 | 16.7 | 16.9 | 17.0 | 17.1 | 17.4 | 17.9 | 17.7 |
| Share of episodes ended by a fall | 0.05 | 0.12 | 0.14 | 0.11 | 0.15 | 0.12 | 0.07 | 0.07 | 0.07 |

- The noise reached its full size after about 3000 iterations, a little slower than the fastest
  possible 2000: the curriculum paused a few times when the reward for an upright rod was at the
  threshold of 0.85.
- The end result equals probe M (mean reward 18.0, standing 0.12): the curriculum by performance
  gets to the same place without a schedule set by hand.
- The rod stays up (0.92 of 1.0) but not still: the reward for standing drops from 0.27 to 0.12.
  This matches the earlier measurement that the sensor noise shakes the rod faster than the
  0.2 rad/s the standing reward allows.

Measured from the hanging pose with `evaluate_swingup.py` (256 robots, 10 s, all sensor
disturbances at full size, no exploration noise):

| Checkpoint | Stands at the end | Time until up (median) | Calm (swing below 1 deg) |
|---|---|---|---|
| stage 3, `model_16997` | 99.6 % | 0.94 s | 23.0 % |
| stage 2, `model_10998` (never trained with sensor noise) | 49.2 % | 5.33 s | 3.5 % |

So the policy of stage 3 swings up and stands with every disturbance on; what is left is that
only a quarter of the robots stand calmly.

### Does it help the policy to know the camera delay (probes N, O)

Delay 10 or 20 ms from scratch, no sensor noise, 4000 iterations. N gets the age of the camera
measurement as an input, O does not.

| Probe | Age input | Mean reward at 1500 / 2000 / 2500 / 3000 / 4000 | Reward for standing at 2500 / 3000 / 4000 | Share of episodes ended by a fall at the end |
|---|---|---|---|---|
| N | yes | 12.2 / 19.8 / 22.6 / 22.6 / 23.0 | 0.31 / 0.31 / 0.31 | 0.03 |
| O | no | 12.4 / 11.7 / 19.0 / 20.1 / 19.3 | 0.15 / 0.19 / 0.18 | 0.04 |

- The mixed delay is learnable from scratch even without the age input (O): standing appears
  between iteration 2000 and 2500. Probe G was stopped at 2000, just before. So the stage with a
  fixed delay (J, stage 1) was not needed; what the stuck probes lacked was iterations.
- With the age input the policy stands earlier (before iteration 2000) and better: mean reward
  23.0 instead of 19.3, reward for standing 0.31 instead of 0.18. That is as good as with a fixed
  delay of 20 ms (stage 1: 23.2 and 0.34).
- One seed each. On the real rig the age comes from a timestamp on the camera frame.

### Everything in one run (probes P, Q)

From scratch with delay 10 or 20 ms from the start and sensor noise by performance, 9000
iterations. P gets the camera age as input, Q is the code as committed, started without any
override. Both were stopped by a PC hang (P at iteration 3350, Q at 2050) and continued from
the last checkpoint as `probeP2_continued` and `probeQ2_continued`; the share of the noise is
not stored in a checkpoint, so it started at zero again.

![Reward for standing and share of the sensor noise of the runs of the night](training_night.png)

| Probe | Age input | Full noise from iteration | Mean reward at the end | Reward for an upright rod | Reward for standing | Share of episodes ended by a fall |
|---|---|---|---|---|---|---|
| P | yes | about 5500 | 18.4 | 0.89 to 0.95 | 0.14 | 0.02 |
| Q | no | about 4300 | 19.0 | 0.87 to 0.95 | 0.14 | 0.03 |

Q measured from the hanging pose (`model_8999`, 256 robots, 10 s, full sensor disturbances):
99.6 % stand at the end, 0.97 s until up (median), 13.3 % calm.

- One training command without options now gives a policy that swings up and stands with every
  disturbance on. The chain of three stages reaches the same (99.6 %, 0.94 s) and is calmer
  (23.0 % calm), but it trained for 17000 iterations instead of 9000.
- Under full noise the age input makes no visible difference: both end at a reward for standing
  of 0.14. Its clear advantage without noise (probes N, O) does not carry over. P is not
  measured from hanging: the evaluation script does not know the extra input.
- In all three runs with full noise (stage 3, P, Q) the reward for standing ends at 0.12 to
  0.14. The limit is now the noise against the standing reward, not the delay.

### The rod speed as on the real rig, and a reward for smooth torque

![Standing, falls and share of the sensor noise of the runs of 2026-12-30](training_sensor_runs.png)

The figure covers this section and the three after it.

Two runs from scratch, 9000 iterations, no overrides, started three minutes apart on a shared
GPU. The first computes the camera's rod speed from two successive measured angles (code
`59d15ad`); the second adds the reward `torque_change` and asks for less stillness
(`speed_scale` 0.5 instead of 0.2 rad/s, code `6049901`). Measured from the hanging pose with
`model_8999`, 256 robots, 10 s, full sensor disturbances; probe Q for comparison.

| Run | Stands from iteration | Full noise from iteration | Stand at the end | Time until up (median) | Calm |
|---|---|---|---|---|---|
| probe Q | about 2300 | about 4300 | 99.6 % | 0.97 s | 13.3 % |
| `speed_from_angle_difference` | about 8300 | never (share 0 at the end) | 25.8 % | 7.16 s | 0.0 % |
| `smooth_torque_reward` | about 2900 | about 5000 | 99.6 % | 0.99 s | 28.5 % |

- `smooth_torque_reward` is the best single run so far: as many robots stand as in probe Q and
  twice as many stand calm, although the rod speed is now the noisier difference of two angles.
  It changed two settings at once, so the run does not say which of the two helped.
- `speed_from_angle_difference` began to stand only at iteration 8300 and never met noise in
  training, so its measurement under full noise says nothing about the new speed signal. It
  ran out of iterations. Whether the late start is chance (one seed) or the old standing reward
  with the new speed signal is open; the second run has the same speed signal and stood at 2900.
- The reward for standing of the two runs in the training log (0.14 and 0.24) cannot be
  compared with earlier runs, because `speed_scale` changed. The share of calm robots can.

### The encoder read at the strobe, lost frames, and a flag for them

Two more runs from scratch, 9000 iterations, no overrides. `strobe_measurement` (code
`60cbfdc`) delays the disk angle and speed like the rod and loses 1 % of the camera frames;
`rod_seen_flag` (code `2577b8b`) also tells the policy in which frames the rod was lost.
Measured from the hanging pose with `model_8999`, 256 robots, 10 s, full sensor disturbances.
Each run is measured with its own code, so these two are measured with the delayed encoder and
the lost frames, and `smooth_torque_reward` is not.

| Run | Stands from iteration | Full noise from iteration | Stand at the end | Time until up (median / slowest) | Calm |
|---|---|---|---|---|---|
| `smooth_torque_reward` | about 2900 | about 5000 | 99.6 % | 0.99 s / 8.93 s | 28.5 % |
| `strobe_measurement` | about 1050 | about 3100 | 99.6 % | 0.83 s / 8.71 s | 9.0 % |
| `rod_seen_flag` | about 1150 | about 3200 | 99.6 % | 1.08 s / 2.43 s | 9.8 % |

- With the encoder delayed and frames lost, the policy still swings up and stands in 99.6 % of
  the robots. Both runs stand at about iteration 1100, earlier than any run before. One seed
  each, so the earlier start may be chance.
- Fewer robots stand calm (9 to 10 % instead of 28.5 %). The disk state is now 10 or 20 ms old
  as well, and the measurement includes the lost frames, so the task is harder; the runs do not
  separate the two causes.
- The flag makes no visible difference at a frame loss of 1 %: 9.8 % calm against 9.0 %, the
  same share standing. The flag stays, because it costs one input and the real pipeline can
  deliver it. A test with more lost frames, or with several in a row, would show whether the
  policy uses it.

### Frames lost in a row: is the flag worth it

Two runs from scratch with the same seed, 9000 iterations, code `7eb4da6`: the camera loses the
rod for 1 to 3 frames in a row, about 5 % of all frames. One policy gets `rod_seen`, for the
other it is always 1. Until the noise begins the two runs are identical (same numbers at
iteration 500). Measured from the hanging pose with `model_8999`, 256 robots, 10 s, full sensor
disturbances, each as it was trained.

| Run | Stands from iteration | Share of episodes ended by a fall (iteration 2500 / end) | Reward for standing at the end | Stand at the end | Time until up (median) | Calm |
|---|---|---|---|---|---|---|
| `frame_bursts_with_flag` | about 700 | 0.06 / 0.04 | 0.21 | 99.2 % | 0.94 s | 6.2 % |
| `frame_bursts_without_flag` | about 700 | 0.21 / 0.07 | 0.18 | 93.8 % | 1.06 s | 5.9 % |

- With the flag more robots stand at the end (254 against 240 of 256), and in training half as
  many episodes end with a fall. The gap is largest while the noise grows (iterations 2000 to
  4000) and narrows afterwards; it had not closed at 9000 iterations.
- The flag does not make the standing calmer: about 6 % calm in both. Against the runs with
  1 % single lost frames (9 to 10 % calm) the longer losses cost some calmness.
- One seed, so the size of the gap is uncertain. The direction fits the expectation: without
  the flag a repeated measurement looks like a rod that stopped moving.

### Encoder delay and lost frames, one at a time

Since the encoder is delayed and frames are lost, fewer robots stand calm (6 to 10 % instead of
28.5 %). Two probes of 9000 iterations from scratch take one of the two away each. Measured
from the hanging pose with `model_8999`, 256 robots, 10 s, full sensor disturbances, each as it
was trained.

| Run | Encoder | Frames lost | Stands from iteration | Stand at the end | Time until up (median) | Calm |
|---|---|---|---|---|---|---|
| `frame_bursts_with_flag` | delayed | about 5 % | about 700 | 99.2 % | 0.94 s | 6.2 % |
| `encoder_delayed_no_frame_loss` | delayed | none | about 700 | 98.4 % | 1.02 s | 9.0 % |
| `encoder_now_frame_bursts` | not delayed | about 5 % | never | 0.0 % | – | 0.0 % |
| `smooth_torque_reward` | not delayed | none | about 2900 | 99.6 % | 0.99 s | 28.5 % |

- The lost frames cost little: without them 9.0 % stand calm instead of 6.2 %.
- So the drop from 28.5 % comes with the delayed encoder, not with the lost frames. The probe
  that should show it directly, the encoder without delay, did not learn to stand at all.
- The failure of that probe is chance, not a property of the measurement. At first it looked
  like a pattern (all runs with disk and rod measured at the same moment stood by iteration
  1150, the runs with a current encoder at 2900, 8300 or never), so both variants were repeated
  with two other seeds, 3000 iterations each:

  | Encoder | Stands from iteration, seed 42 | seed 1 | seed 2 |
  |---|---|---|---|
  | delayed (code as committed) | about 700 | 1250 | 1470 |
  | not delayed | never (9000 iterations) | 840 | 640 |

  With the other seeds the current encoder stands earlier, not later. When a run discovers
  standing varies by thousands of iterations between seeds, and that spread is larger than
  any difference between the variants. The late start of `speed_from_angle_difference` (8300)
  is explained the same way.
- Consequence for reading this document: the iteration at which a single run begins to stand
  says nothing about its settings. Comparisons need several seeds, or a measurement after the
  training that does not depend on when standing began.
- Open: at the end of these short runs (sensor noise at 65 to 85 % of its full size) the runs
  with the current encoder fall more often in training (0.17 of the episodes against 0.06).
  Two seeds, and the runs were not trained to the end.

### Does much more training make the standing calmer (`31_01-32-32_long_run_40000`)

The code as committed (encoder delayed, about 5 % of frames lost, flag), 40000 iterations from
scratch, 8.4 hours. Measured from the hanging pose, 256 robots, 10 s, full sensor disturbances.

![Training curves of the long run and the share of calm robots at four checkpoints](training_long_run.png)

| Checkpoint | Stand at the end | Time until up (median / slowest) | Calm |
|---|---|---|---|
| `model_9000` | 99.2 % | 0.92 s / 9.01 s | 11.3 % |
| `model_20000` | 100.0 % | 0.71 s / 8.11 s | 16.4 % |
| `model_30000` | 98.8 % | 0.71 s / 8.00 s | 9.8 % |
| `model_39999` | 99.2 % | 0.70 s / 7.85 s | 13.7 % |

- No. The share of calm robots moves between 10 and 16 % without a trend. Training time is not
  what limits the calmness with this measurement chain.
- What the extra training does buy: a faster swing-up (0.92 to 0.70 s), fewer falls in training
  (0.03 to 0.02 of the episodes) and a slowly rising reward for standing (0.21 to 0.24). Most of
  that is reached by iteration 20000.
- So the calmness has to come from somewhere else: less noise in the rod speed (it is the
  difference of two noisy angles, 1.4 rad/s), a filter or estimator in front of the policy, a
  longer history, or a reward that asks for it more strictly.

### Why the termination `too_fast` exists

The first two attempts of the run with memory (`2026-12-28_13-59-15` and `2026-12-28_14-02-10`)
stopped after two iterations with "observation contains NaN values". The cause was not the memory
but the simulation: with the random actions of an untrained policy a disk can reach several
hundred rad/s within a second, and from about 200 rad/s on the simulation with its 1 ms step
becomes unstable, until the speeds of a single robot are infinite. Ending the episode at 100 rad/s
prevents this; a trained swing-up stays below 25 rad/s. The earlier runs from scratch could have
hit the same problem and did not, by chance.

## Open questions

- How does the rod stand calmly under sensor noise? With full noise only 13 to 23 % of the robots
  stand calmly. Still to test: speeds computed from the angles as on the real rig, a reward for
  smooth actions instead of a rod slower than 0.2 rad/s.
- Is the camera age worth adding as an input? It helps clearly without noise and not visibly
  with noise; one seed each.
- All results since the probes are one seed. Do they repeat with another seed?
- What are the real noise levels of encoder and camera? All current values are guesses.
- The policy with memory handles the whole friction range. Which part is needed: the five steps,
  the last motor command, or both? And is a history of five steps the right length?
- Would the randomized run recover with more iterations or a narrower range, e.g. (0.5, 2.0)?
- The run from scratch stands at the nominal friction but fails at three times the friction and
  moves the disk by 37°. Is the upper end of the range too hard for a policy without memory, or
  only for 10000 iterations?
- A larger `gamma` (0.995) may help, since the disk creeps for longer than the policy looks ahead
  (about 1 s).
- Why did the last run blow up, and does a smaller learning rate or `desired_kl` prevent it?

## How to add a run

1. Change one thing per run and commit it before the run starts, so the "Code" column is a commit.
2. To build on a checkpoint, pass it to the training; without `--checkpoint` a run starts from scratch:

   ```bash
   SBAL_MODEL=test_rig uv run isaaclab train --rl_library rsl_rl --task Sbal-Disk-Rod --viz none \
       --checkpoint logs/rsl_rl/disk_rod/<run>/model_<iteration>.pt agent.max_iterations=5000
   ```

3. Add a line to the lineage, the run table and the result table.

Every run folder also keeps its own record, useful to check an entry here:

- `params/agent.yaml`, line `load_checkpoint`: the checkpoint it was built on (`model_.*.pt` means from scratch).
- `params/env.yaml`: all settings of the environment, including rewards and randomization.
- `git/Sir-Balance-a-Lot.diff`: the commit and every uncommitted change at the start of the run.

Changing observations, actions or the network size makes old checkpoints unusable; such a run
starts from scratch.
