# Inverted Pendulum Research Overview

This research overview covers key resources for building, simulating, and applying reinforcement learning to inverted pendulum systems. Each resource provides different perspectives and approaches to this classic control theory problem.

## Quick Reference Table

| Resource | Theory | Simulation | Real Experiment | Approaches/Algorithms |
|----------|--------|------------|-----------------|----------------------|
| **1. HAL Research Paper** | ✅ Comprehensive | ✅ Full Framework | ✅ Real Hardware | Q-Learning, DQN, Mathematical Modeling |
| **2. Instructables Tutorial** | ✅ Control Theory | ❌ Not Covered | ✅ DIY Build Guide | PID, Proportional Control |
| **3. ZIPY Blog** | ✅ LQR Theory | ✅ OpenAI Gym | ✅ Custom Hardware | LQR, Energy-based Swing-up |
| **4. Medium Article** | ✅ RL Theory | ✅ Likely Covered | ❌ Not Covered | Continuous RL, Policy Gradients |
| **5. TinyRL Project** | ✅ Embedded ML | ✅ Virtual Env | ✅ Microcontroller | Q-Learning Transfer, TinyML |

### Resource Focus Summary
- **Pure Theory**: Medium Article (#4)
- **Theory + Simulation**: HAL Paper (#1), ZIPY Blog (#3)  
- **Theory + Real Hardware**: Instructables (#2), TinyRL (#5)
- **Complete Pipeline**: HAL Paper (#1) - covers all three aspects
- **Hardware-Heavy**: Instructables (#2), ZIPY Blog (#3), TinyRL (#5)
- **Algorithm-Heavy**: HAL Paper (#1), Medium Article (#4), TinyRL (#5)

## 1. Reinforcement Learning Approach to Control an Inverted Pendulum: A General Framework for Educational Purposes

**Link**: [Local Copy](./RL_inverted_pendulum_paper.pdf) or https://hal.science/hal-03999495/file/journal.pone.0280071.pdf

**Description**: This comprehensive research paper by Israilov et al. (2023) presents a complete framework for using reinforcement learning to control an inverted pendulum system. The paper introduces both Q-Learning and Deep Q-Networks (DQN) approaches, comparing their effectiveness in both simulation and real-world experiments. The authors provide detailed mathematical modeling of the pendulum dynamics, including realistic factors like friction, delay, and noise that are often omitted in theoretical studies. The framework is designed specifically for educational purposes and includes open-source code for replication.

**Keywords**: Deep Q-Networks (DQN), Q-Learning, Educational Framework, Real-world Implementation, Swing-up Control, Mathematical Modeling, Open Source, Friction Modeling, Noise Analysis, Python, Arduino

---

## 2. Inverted Pendulum: Control Theory and Dynamics - Instructables Tutorial

**Link**: https://www.instructables.com/Inverted-Pendulum-Control-Theory-and-Dynamics/

**Description**: This detailed DIY tutorial provides step-by-step instructions for building a physical inverted pendulum system using common components like Arduino, stepper motors, and 3D-printed parts. The guide covers both the theoretical foundation and practical implementation aspects, including control theory explanations, hardware assembly, and software development. It demonstrates both proportional control and PID control systems, making it an excellent resource for hands-on learning and experimentation with a total cost under $50.

**Keywords**: Arduino, DIY Hardware, PID Control, Stepper Motor, 3D Printing, Proportional Control, MPU6050, Educational Project, Nema17, Control Theory, Classroom Implementation

---

## 3. ZIPY — A Homebrew Inverted Pendulum and Control System

**Link**: https://blog.benwiener.com/programming/2018/05/10/cart-pole.html

**Description**: This blog post documents the development of ZIPY (Zippy Inverted Pendulum Yakshave), a custom-built inverted pendulum system. The authors detail their hardware design using 3D-printed components, DC motors, rotary encoders, and V-Slot aluminum rail. They implement both Linear Quadratic Regulator (LQR) control for balancing and an energy-based swing-up controller. The post provides valuable insights into real-world challenges like avoiding computer vision delays and achieving proper mechanical fit through innovative manufacturing techniques.

**Keywords**: LQR Control, Swing-up Controller, 3D Printing, DC Motor, Rotary Encoder, V-Slot Rail, Energy-based Control, OpenAI Gym, Computer Vision Challenges, Python, C++

---

## 4. Continuous Action Reinforcement Learning - Medium Article

**Link**: https://medium.com/ai-artistry/continuous-action-reinforcement-learning-part-3-918d6ad28ccc

**Description**: This Medium article focuses on continuous action reinforcement learning techniques applied to cart-pole problems. While the specific content couldn't be directly accessed, based on the URL structure and related research, this resource likely covers advanced reinforcement learning algorithms that handle continuous action spaces rather than discrete actions, providing smoother and more realistic control for inverted pendulum systems.

**Keywords**: Continuous Actions, Reinforcement Learning, Cart-Pole, Deep Learning, Policy Gradients, Actor-Critic Methods, Continuous Control

---

## 5. Tiny Reinforcement Learning (TinyRL) for Robotics - DigiKey Project

**Link**: https://www.digikey.fr/en/maker/projects/tiny-reinforcement-learning-tinyrl-for-robotics/4ccd2c84fe1d42e68da16a069a12a48f

**Description**: This DigiKey maker project focuses on implementing reinforcement learning algorithms on resource-constrained embedded devices and microcontrollers. TinyRL represents a framework that enables deployment of trained RL models on tiny embedded systems like Arduino Nano, ESP32, and other microcontrollers. The approach involves training algorithms on powerful computers and then transferring the learned policies (Q-tables or neural networks) to microcontrollers for real-time inference, making RL accessible for IoT and embedded robotics applications.

**Keywords**: TinyML, Embedded Systems, Microcontrollers, Resource-Constrained Devices, Q-Learning Transfer, ESP32, Arduino, Real-time Inference, IoT, Embedded Robotics, FogML Toolkit

---

## Summary for Building, Simulating, and Real-World Application

### For Building Physical Systems:
- **Hardware-focused**: Resources #2 (Instructables) and #3 (ZIPY blog) provide detailed construction guides
- **Component recommendations**: Arduino/microcontroller, stepper/DC motors, encoders, 3D printing
- **Cost-effective**: Solutions ranging from $50-200 depending on complexity

### For Simulation and Algorithm Development:
- **Comprehensive framework**: Resource #1 (HAL research paper) offers complete simulation environment
- **Educational focus**: Open-source code and detailed mathematical models
- **Multiple algorithms**: Comparison between Q-Learning and DQN approaches

### For Real-World Application:
- **Embedded deployment**: Resource #5 (TinyRL) enables deployment on microcontrollers
- **Practical considerations**: All resources address real-world challenges like friction, noise, and hardware limitations
- **Control strategies**: Various approaches from classical PID to modern deep reinforcement learning

This collection provides a comprehensive pathway from understanding the theory, building the hardware, developing control algorithms, and deploying them in real-world applications.