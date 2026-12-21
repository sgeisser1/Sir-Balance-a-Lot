# Sir Balance-a-Lot 🏰️🤖

**Learning Reinforcement Learning from Scratch – Ground to Sim to Real**

**Sir Balance-a-Lot** is a playful yet serious project where we aim to *understand and build up reinforcement learning from the ground up*. Starting with basic inverted pendulum control in simulation, our goal is to explore how well policies can transfer to real-world setups — bridging the **sim-to-real gap**.

The project is structured to help us **learn how RL really works**, from first principles to practical deployment. For this, we use a simple system, similar to cart-pole but easier to assemble with hardware.
The system is shown in the figure below; it consist of a disk, actuated through a motor. At the edge of the disk, a rigid rod hinged. A RL goal could be to swing the rod upright and balance it continuously.

<img src="./documentation/system.jpg" 
     alt="System figure" 
     title="System Overview"
     style="max-width: 500px; width: 100%; height: auto; display: block; margin: 0 auto;">


<img src="./documentation/SirBalanceALot_Cover2.png" 
     alt="Sir Balance-a-Lot Cover" 
     title="Adventure Cover"
     style="max-width: 500px; width: 100%; height: auto; display: block; margin: 0 auto;">

---

## Status

From simulation environment, policy, hardware and transfer, we have thus far:

* Created home-made sim environment at `src/sir_balance_a_lot/sim`
* Demoed PPO policy to balance rod upright in (ideal) simulation

This video shows simulation without friction given a random initial state:
<video src="./animations/withFriction2.mp4" 
       alt="Simulation Demo" 
       title="Simulation Demo"
       style="max-width: 500px; width: 100%; height: auto; display: block; margin: 0 auto;" controls></video>

This video shows a trained PPO policy, balancing the rod upright in simulation: