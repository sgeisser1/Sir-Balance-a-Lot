# Sir Balance-a-Lot 🏰️🤖

**Learning Reinforcement Learning from Scratch – Ground to Sim to Real**

**Sir Balance-a-Lot** is a playful yet serious project where we aim to *understand and build up reinforcement learning from the ground up*. Starting with basic inverted pendulum control in simulation, our goal is to explore how well policies can transfer to real-world setups — bridging the **sim-to-real gap**.

The project is structured to help us **learn how RL really works**, from first principles to practical deployment. Over time, we plan to scale from single pendulums to **more complex systems**, including:

* Pendulums with **different sizes and mass distributions** (for generalization)
* **Dual pendulums** and more unstable configurations


<img src="./documentation/SirBalanceALot_Cover2.png" 
     alt="Sir Balance-a-Lot Cover" 
     title="Adventure Cover"
     style="max-width: 500px; width: 100%; height: auto; display: block; margin: 0 auto;">

---

## 📆 Project Structure (WIP)

We're building this as a Python package, with clear separation between core logic, simulation, and hardware. Outside the package, there's space for research and team-specific work.

```
│
├── sir_balance_a_lot/  # Sir Balance-a-Lot package directory
│   ├──core/            # RL algorithms, agent logic, policy training
│       └── ...
│   ├── sim/            # Simulation environments and wrappers
│       └── ...
│   ├── real/           # Real-world control interfaces (e.g., microcontroller code, ROS)
│       └── ...
│   ├── utils/          # Logging, visualization, helper functions
│       └── ...
│   ├── models/         # Trained models, checkpoints, and exports
│       └── ...
│
├── research/           # Research notes, papers, documentation
├── documentation/      # Images and other things for README
│
├── max/                # Experimental work / notes (Max)
├── stephan/            # Experimental work / notes (Stephan)
│
├── requirements.txt    # Lists essential dependencies for running the project
├── setup.py            # Defines the package for development and distribution
└── README.md
```

---

## 🧐 Project Goals

* Learn how reinforcement learning works by building up everything ourselves
* Understand and test the **sim-to-real transfer** of RL agents
* Explore **generalization** across different pendulum setups
* Deploy learned policies to real hardware in a reproducible way

---

## 🏗️ Current Status

We are currently in the **research & exploration phase**:

* Reviewing RL methods suitable for control tasks
* Designing our simulation & real-world environments
* Defining what experiments and extensions (e.g. dual pendulums) are feasible
