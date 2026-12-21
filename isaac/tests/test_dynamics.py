"""Test that the Isaac Lab model moves like the equations of motion.

The home-made simulation in ``../src`` is the independent reference: it solves
the equations derived in ``documentation/dynamics.md``. Both simulate the same
passive swing; the angles must agree.
"""

import numpy as np

from sbal_isaac.compare import START_STATES, simulate_isaac, simulate_reference

DURATION = 2.0  # [s]
DT = 0.001  # [s]
# Friction large enough to shape the motion, so the test also checks the friction model.
FRICTION_ALPHA = 0.002  # [Nms/rad]
FRICTION_BETA = 0.0005  # [Nms/rad]
TOLERANCE = 0.005  # [rad]


def test_passive_swing_matches_equations_of_motion() -> None:
    """Newton and the equations of motion must give the same angles over the whole swing."""
    # The regular swing, not the fall: a chaotic motion would hide real errors.
    args = (START_STATES["swing"], DURATION, DT, FRICTION_ALPHA, FRICTION_BETA)
    reference = simulate_reference(*args)
    isaac = simulate_isaac(*args)

    # the swing must be a real motion, not a system at rest
    assert np.ptp(reference[:, 1]) > 0.5
    max_error = np.abs(isaac - reference).max(axis=0)
    assert max_error.max() < TOLERANCE, f"max error [alpha, beta] = {max_error} rad"
