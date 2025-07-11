# Dynamics
This section is dedicated to deriving the equation of motion of the simple system in question.
Using the Langrangian method, we derive the equations we use for creating a physics simulation for our RL agent to explore.


## System overview
The figure depicts the system. 
We have a disk which is actuated in it's center. Attached at radius $r$ is a unactuated joint with a rigid rod. All rod attributes like length, mass and inertia are subscripted with $r$, e.g. $m_r$ as the mass of the rod. For the disk we use the subscript $d$.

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
\mathcal{L} = T - U &= \frac{1}{2}I_d \dot\alpha^2 + \frac{1}{2}m_r \left(r^2 \dot\alpha^2 + \left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta)^2 + r L \dot\alpha (\dot\alpha + \dot\beta) \cos(\beta)\right) + \frac{1}{2}I_r (\dot\alpha + \dot\beta)^2 \\
&- m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)
\end{align}$$

$$\begin{align}
\frac{\partial \mathcal{L}}{\partial \mathbf{q}} &= \begin{bmatrix}
\frac{\partial \mathcal{L}}{\partial \alpha} \\[0.5em]
\frac{\partial \mathcal{L}}{\partial \beta}
\end{bmatrix} \\
&= \begin{bmatrix}
-m_r g \left(-r \sin(\alpha) - \frac{L}{2} \sin(\alpha + \beta)\right) \\[0.5em]
-\frac{1}{2} m_r r L \dot\alpha \left( \dot\alpha + \dot\beta \right)\sin(\beta) + m_r g \frac{L}{2} \sin(\alpha + \beta)
\end{bmatrix}
\end{align}$$

$$\begin{align}
\frac{\partial \mathcal{L}}{\partial \mathbf{\dot q}} &= \begin{bmatrix}
\frac{\partial \mathcal{L}}{\partial \dot\alpha} \\[0.5em]
\frac{\partial \mathcal{L}}{\partial \dot\beta}
\end{bmatrix} \\
&= \begin{bmatrix}
I_d \dot\alpha + \frac{1}{2} m_r \left(2r^2 \dot\alpha + 2\left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta) + r L \cos(\beta) \left(2 \dot\alpha + \dot\beta\right)\right) + I_r (\dot\alpha + \dot\beta)\\[0.5em]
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
I_d \ddot\alpha + \frac{1}{2} m_r \left(2r^2 \ddot\alpha + 2 (\frac{L}{2})^2 (\ddot\alpha + \ddot\beta) + rL\cos(\beta) (2\ddot\alpha + \ddot\beta) -rL\sin(\beta)\dot\beta(2\dot\alpha + \dot\beta)\right)+ I_r (\ddot\alpha + \ddot\beta) \\[0.5em]
\frac{1}{2} m_r \left(2 (\frac{L}{2})^2(\ddot\alpha + \ddot\beta) + rL \left(-\sin(\beta)\dot\beta \dot\alpha + \cos(\beta)\ddot\alpha \right) \right) + I_r (\ddot\alpha + \ddot\beta)
\end{bmatrix}
\end{align}$$
