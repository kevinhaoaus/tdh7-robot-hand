"""Kit A geometry and explicitly estimated compression-spring rates.

Metric dimensions come from the user's product image. Active-coil counts are
engineering assumptions (not seller data); replace them after counting a sample.
MISUMI spring design data: https://in.misumi-ec.com/pdf/tech/mech/p2813.pdf
"""
from dataclasses import dataclass

SHEAR_MODULUS = 69000.0  # N/mm², stainless spring-wire design value


@dataclass(frozen=True)
class CompressionSpring:
    wire: float
    od: float
    free_length: float
    active_coils: float

    def __post_init__(self):
        if min(self.wire, self.free_length, self.active_coils) <= 0 or self.od <= 2 * self.wire:
            raise ValueError('Invalid spring dimensions or coil count')

    @property
    def rate(self):
        return SHEAR_MODULUS * self.wire**4 / (8 * (self.od - self.wire)**3 * self.active_coils)

    @property
    def estimated_solid_length(self):
        return (self.active_coils + 2) * self.wire  # assumes two inactive closed end coils

    def force(self, compression):
        if compression < 0 or compression >= self.free_length - self.estimated_solid_length:
            raise ValueError('Compression is negative or reaches estimated coil bind')
        return self.rate * compression


KIT_A = tuple(CompressionSpring(d, od, length, coils)
              for d, od in ((0.3, 4), (0.4, 5), (0.5, 6))
              for length, coils in ((10, 6), (15, 9), (20, 12), (25, 15), (30, 18)))
SPREAD = CompressionSpring(0.3, 4, 15, 9)
SERIES = CompressionSpring(0.5, 6, 20, 12)
