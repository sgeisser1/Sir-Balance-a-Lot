"""Sir-Balance-A-Lot: RL and sim-to-real transfer for a disk-and-rod balancing system.

Subpackages are imported explicitly by the user, e.g.
``from sir_balance_a_lot.sim import DiskRod``. Nothing is imported here on purpose,
so that importing the package does not pull in heavy optional dependencies (torch, matplotlib).
"""

from importlib.metadata import version

__version__ = version("sir-balance-a-lot")
