# Dynamics
This section is dedicated to deriving the equation of motion of the simple system in question.
Using the Langrangian method, we derive the equations we use for creating a physics simulation for our RL agent to explore.


## System overview
The figure depicts the system. 
We have a disk which is actuated in it's center. Attached at radius $r$ is a unactuated joint with a rigid rod. All rod attributes like length, mass and inertia are subscripted with $r$, e.g. $m_r$ as the mass of the rod. For the disk we use the subscript $d$.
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
Rod's velocity is given by the time derivative of the position:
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

The kinetic and potential energy of the rod is given by: $$T = \frac{1}{2}m_r v_r^2$$

**Potential energy of the rod:**
The potential energy $U_r$ is the height of the rod's center of mass - relative to any arbitrarily chosen reference point.
Here I choose the upright position of the rod as a reference point of highest potential energy (= position of CoM along y-axis).
$$U_r = m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)$$


> [!NOTE] **Total System Energy**
> 
> **Total Kinetic Energy:**
> $$T_{total} = T_d + T_r = \frac{1}{2}I_d \dot\alpha^2 + \frac{1}{2}m_r \left[r^2 \dot\alpha^2 + \left(\frac{L}{2}\right)^2 (\dot\alpha + \dot\beta)^2 + r L \dot\alpha (\dot\alpha + \dot\beta) \cos(\beta)\right]$$
> 
> **Total Potential Energy:**
> $$U_{total} = U_d + U_r = m_r g \left(r \cos(\alpha) + \frac{L}{2} \cos(\alpha + \beta)\right)$$




