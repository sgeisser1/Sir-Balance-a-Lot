# Dynamics
This section is dedicated to deriving the equation of motion of the simple system in question.
Using the Langrangian method, we derive the equations we use for creating a physics simulation for our RL agent to explore.


## System overview
The figure depicts the system. 
We have a disk which is actuated in its center. Attached at radius $r$ is a unactuated joint with a rigid rod. All rod attributes like length, mass and inertia are subscripted with $r$, e.g. $m_r$ as the mass of the rod. For the disk we use the subscript $d$.

The generalized coordinates are given by $\mathbf{q}=(\alpha, \beta)$, where $\alpha$ is the angle of the disk and $\beta$ is the angle of the rod relative to the disk.
## Derivation of EoM
Using lagrangian formalism, we derive kinetic $T$ and potential $U$ energy of all bodies in the system and plug them into the following formula:

$$\begin{equation}\mathcal{L} = T - U\end{equation}$$

### Disk
Kinetic and potential energy of the disk:

$$\begin{align}
T_d &= \frac{1}{2}I_d \dot\alpha^2 \\
U_d &= 0
\end{align}$$

### Rod
**Kinetic energy of the rod:**
Rod's center of mass is at $\frac{L}{2}$ and it's position is given by:
$$\begin{align}
x_r &= -r \sin(\alpha) - \frac{L}{2} \sin(\alpha + \beta) \\
y_r &= r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)
\end{align}$$
Rod's velocity is given by the **time derivative** of the position:
$$\begin{align}
\dot x_r &= -r \cos(\alpha) \dot\alpha - \frac{L}{2} \cos(\alpha + \beta) (\dot\alpha + \dot\beta) \\
\dot y_r &= -r \sin(\alpha) \dot\alpha - \frac{L}{2} \sin(\alpha + \beta) (\dot\alpha + \dot\beta) \\
\end{align}$$

$$\begin{align}
v_r^2 &= \dot x_r^2 + \dot y_r^2 \\
&= \left(-r \cos(\alpha) \dot\alpha - \frac{L}{2} \cos(\alpha + \beta) (\dot\alpha + \dot\beta)\right)^2 + \left(-r \sin(\alpha) \dot\alpha - \frac{L}{2} \sin(\alpha + \beta) (\dot\alpha + \dot\beta)\right)^2 \\
&= ... \\
v_r^2 &= r^2 \dot\alpha^2 + \left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta)^2 + r L \dot\alpha (\dot\alpha + \dot\beta) \cos(\beta)
\end{align}$$

The rod does not only have translational kinetic energy, but also rotational kinetic energy. The general formula of rotational kinetic energy is $T = \frac{1}{2}I \omega^2$, with $I$ being the rotational moment of inertia and $\omega$ the angular velocity.
From this, we can conclude:
$$T_{rotational} = \frac{1}{2}I_r \left(\frac{d}{dt}(\alpha + \beta) \right)^2 = \frac{1}{2}I_r (\dot\alpha + \dot\beta)^2$$

The kinetic and potential energy of the rod is given by: $$T = \frac{1}{2}m_r v_r^2 + \frac{1}{2}I_r(\dot\alpha + \dot\beta)$$

**Potential energy of the rod:**
The potential energy $U_r$ is the height of the rod's center of mass - relative to any arbitrarily chosen reference point.
Here I choose the upright position of the rod as a reference point of highest potential energy (= position of CoM along y-axis).
$$U_r = m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)$$


> **Total Kinetic Energy:**
> $$T_{total} = T_d + T_r = \frac{1}{2}I_d \dot\alpha^2 + \frac{1}{2}m_r \left(r^2 \dot\alpha^2 + \left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta)^2 + r L \dot\alpha (\dot\alpha + \dot\beta) \cos(\beta)\right) + \frac{1}{2}I_r (\dot\alpha + \dot\beta)^2$$
> 
> **Total Potential Energy:**
> $$U_{total} = U_d + U_r = m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)$$

### Lagrangian
The Lagrangian $\mathcal{L}$ is given by the difference of kinetic and potential energy $\mathcal{L} = T - U$.
To get the equations of motion, we solve for, where $Q$ are the generalized forces acting on the system (externally applied torque, friction):
$$\begin{equation}
\frac{d}{dt} \left( \frac{\partial \mathcal{L}}{\partial \mathbf{\dot q}} \right) - \frac{\partial \mathcal{L}}{\partial \mathbf{q}} = Q
\end{equation}$$

Step-by-step we solve:

$$\begin{align}
\mathcal{L} = T - U = &\frac{1}{2}I_d \dot\alpha^2 + \frac{1}{2}m_r \left(r^2 \dot\alpha^2 + \left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta)^2 + r L \dot\alpha (\dot\alpha + \dot\beta) \cos(\beta)\right) + \frac{1}{2}I_r (\dot\alpha + \dot\beta)^2 \\
&- m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)
\end{align}$$

$$\begin{align}
\frac{\partial \mathcal{L}}{\partial \mathbf{q}} &= \begin{bmatrix}
\frac{\partial \mathcal{L}}{\partial \alpha} \\
\frac{\partial \mathcal{L}}{\partial \beta}
\end{bmatrix} \\
&= \begin{bmatrix}
-m_r g \left(-r \sin(\alpha) - \frac{L}{2} \sin(\alpha + \beta)\right) \\
-\frac{1}{2} m_r r L \dot\alpha \left( \dot\alpha + \dot\beta \right)\sin(\beta) + m_r g \frac{L}{2} \sin(\alpha + \beta)
\end{bmatrix}
\end{align}$$

$$\begin{align}
\frac{\partial \mathcal{L}}{\partial \mathbf{\dot q}} &= \begin{bmatrix}
\frac{\partial \mathcal{L}}{\partial \dot\alpha} \\
\frac{\partial \mathcal{L}}{\partial \dot\beta}
\end{bmatrix} \\
&= \begin{bmatrix}
I_d \dot\alpha + \frac{1}{2} m_r \left(2r^2 \dot\alpha + 2\left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta) + r L \cos(\beta) \left(2 \dot\alpha + \dot\beta\right)\right) + I_r (\dot\alpha + \dot\beta)\\
\frac{1}{2} m_r \left( 2(\frac{L}{2})^2 (\dot\alpha + \dot\beta) + r L \cos(\beta) \dot\alpha \right) + I_r (\dot\alpha + \dot\beta)
\end{bmatrix}
\end{align}$$

<br>

> [ATTENTION!] Attention to chain rule: 
> $$\frac{d}{dt} \left(rL \cos(\beta) (2\dot\alpha + \beta) \right) = -rL\sin(\beta)\dot\beta(2\dot\alpha+\dot\beta) + rL\cos(\beta)(2\ddot\alpha + \ddot\beta)$$

<br>


$$\begin{align}
\frac{d}{dt} \left( \frac{\partial \mathcal{L}}{\partial \mathbf{\dot q}} \right)
&= \begin{bmatrix}
I_d \ddot\alpha + \frac{1}{2} m_r \left(2r^2 \ddot\alpha + 2 (\frac{L}{2})^2 (\ddot\alpha + \ddot\beta) + rL\cos(\beta) (2\ddot\alpha + \ddot\beta) -rL\sin(\beta)\dot\beta(2\dot\alpha + \dot\beta)\right)+ I_r (\ddot\alpha + \ddot\beta) \\
\frac{1}{2} m_r \left(2 (\frac{L}{2})^2(\ddot\alpha + \ddot\beta) + rL \left(-\dot\alpha \dot\beta \sin(\beta) + \ddot\alpha \cos(\beta) \right) \right) + I_r (\ddot\alpha + \ddot\beta)
\end{bmatrix}
\end{align}$$

<br>

Let's make sure we keep an overview, so let's simplify one equation at a time:
$$\begin{align}
\frac{d}{dt} \left( \frac{\partial \mathcal{L}}{\partial \dot \alpha} \right) - \left( \frac{\partial \mathcal{L}}{\partial \alpha} \right) &= I_d \ddot\alpha + \frac{1}{2} m_r \left(2r^2 \ddot\alpha + 2 (\frac{L}{2})^2 (\ddot\alpha + \ddot\beta) + rL\cos(\beta) (2\ddot\alpha + \ddot\beta) -rL\sin(\beta)\dot\beta(2\dot\alpha + \dot\beta)\right)+ I_r (\ddot\alpha + \ddot\beta) \\
&+ m_r g \left(-r \sin(\alpha) - \frac{L}{2} \sin(\alpha + \beta)\right) \\
&= \underbrace{\left\{ I_d + I_r + m_r \left( r^2 + \left(\frac{L}{2}\right)^2 + rL\cos(\beta) \right) \right\}}_{M_{11}} \ddot\alpha + \underbrace{\left\{ I_r + m_r \left( \left(\frac{L}{2}\right)^2 + \frac{1}{2}rL\cos(\beta) \right) \right\}}_{M_{12}} \ddot\beta \\
&\underbrace{- \frac{1}{2}m_r rL\sin(\beta) \dot\beta (2\dot\alpha + \dot\beta)}_{C_{1}} + \underbrace{m_r g \left(-r \sin(\alpha) - \frac{L}{2} \sin(\alpha + \beta)\right)}_{G_1} = Q_\alpha
\end{align}$$

<br>

Let's solve the second equation:
$$\begin{align}
\frac{d}{dt} \left( \frac{\partial \mathcal{L}}{\partial \dot \beta} \right) - \left( \frac{\partial \mathcal{L}}{\partial \beta} \right) &= \frac{1}{2} m_r \left(2 (\frac{L}{2})^2(\ddot\alpha + \ddot\beta) + rL \left(-\dot\alpha \dot\beta \sin(\beta) + \ddot\alpha \cos(\beta) \right) \right) + I_r (\ddot\alpha + \ddot\beta) \\
&+\frac{1}{2} m_r r L \dot\alpha \left( \dot\alpha + \dot\beta \right)\sin(\beta) - m_r g \frac{L}{2} \sin(\alpha + \beta) \\
&= \underbrace{\left\{I_r + m_r \left( \left(\frac{L}{2}\right)^2 + \frac{1}{2} rL\cos(\beta)\right) \right\}}_{M_{21}}\ddot\alpha + \underbrace{\left\{ I_r + m_r \left(\frac{L}{2}\right)^2 \right\}}_{M_{22}} \ddot\beta \\
&+ \underbrace{\frac{1}{2}m_r rL \dot\alpha \left( -\dot\beta\sin(\beta) + (\dot\alpha + \dot\beta)\sin(\beta)\right)}_{C_2} \underbrace{- m_r g \frac{L}{2} \sin(\alpha+\beta) }_{G_2} = Q_\beta
\end{align}$$

<br>

### Final equations of motion
Using our generalized coordinates $\mathbf{q}=\begin{bmatrix}\alpha \\ \beta\end{bmatrix}$, we can write the equations of motion in matrix form.
We have $\mathbf{M}$ being the mass matrix, $\mathbf{C}$ being the Coriolis forces and $\mathbf{G}$ being the gravitational forces. The generalized forces are given by $\mathbf{Q}$. Here we would add a torque at $Q_\alpha$ to rotate the disk, or a torque at $Q_\beta$ to rotate the rod. Similarly, we can add friction forces here.

$$\begin{bmatrix}
M_{11} & M_{12} \\
M_{21} & M_{22}
\end{bmatrix}
\underbrace{\begin{bmatrix}
\ddot\alpha \\
\ddot\beta
\end{bmatrix}}_{\mathbf{\ddot q}}
+\begin{bmatrix}
C_1 \\
C_2
\end{bmatrix}
+\begin{bmatrix}
G_1 \\
G_2
\end{bmatrix}
=\begin{bmatrix}
Q_\alpha \\
Q_\beta
\end{bmatrix}$$

## Simulation
We isolate accelerations $\mathbf{\ddot q}$ from the equations of motion:
$$\begin{align}
\begin{bmatrix}M_{11} & M_{12} \\
M_{21} & M_{22}\end{bmatrix}
\begin{bmatrix}
\ddot\alpha \\
\ddot\beta
\end{bmatrix}
&= \mathbf{Q} - \mathbf{C}(\mathbf{q}, \mathbf{\dot q}) - \mathbf{G}(\mathbf{q}) \\
\mathbf{M}(\mathbf{q}) \mathbf{\ddot q} &= \mathbf{f}(\mathbf{q}, \mathbf{\dot q}, \mathbf{Q})
\end{align}$$ 

<br>

Through inversion of the mass matrix, the accelerations can be calculated.
Pseudocode for the simulation would be:
1. Set initial conditions of $\mathbf{q}$ and $\mathbf{\dot q}$.
2. Start loop:
   1. Get current $\mathbf{q}$ and $\mathbf{\dot q}$.
   2. Apply forces/torques $\mathbf{Q}$. _(RL agent would set this)_
   3. Use current $\mathbf{q}$ and $\mathbf{\dot q}$ to calculate $\mathbf{M}(\mathbf{q})$, $\mathbf{C}(\mathbf{q}, \mathbf{\dot q})$ and $\mathbf{G}(\mathbf{q})$.
   4. Solve for $\mathbf{\ddot q}$:
   $$\mathbf{\ddot q} = \mathbf{M}^{-1}(\mathbf{q}) \mathbf{f}(\mathbf{q}, \mathbf{\dot q}, \mathbf{Q})$$
   5. Use integration method to update new states (use Euler, RK4, etc.) to get $\mathbf{q}$ and $\mathbf{\dot q}$ for the next iteration.


### Friction
We simplify friction to a linear model, where the friction torque is proportional to the angular velocity.

$$\begin{equation}
\tau_f = -b \cdot \omega
\end{equation}$$

Above we have the general formula, with $b$ the viscous damping coefficient $[\text{Nms/rad}]$ and $\omega$ the angular velocity $[\text{rad/s}]$, resulting in a torque $\tau_f$ in $[\text{Nm}]$.

