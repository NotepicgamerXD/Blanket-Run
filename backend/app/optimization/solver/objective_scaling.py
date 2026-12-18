"""Integer scaling utilities for CP-SAT objective function.

CP-SAT requires integer coefficients. This module provides safe scaling
from floating-point policy weights to integer coefficients with
overflow protection and documented precision guarantees.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.optimization.solver.types import ObjectiveWeights

# Scaling factor for converting float weights to integer coefficients.
# 1000 provides 3 decimal places of precision while keeping coefficients
# well within CP-SAT's 64-bit integer range (9e18).
# Max coefficient = max_weight * max_quantity * SCALE_FACTOR
# With max_weight=10, max_quantity=1e6, scale=1000 -> 1e10 << 9e18
OBJECTIVE_SCALE_FACTOR = 1000

# Maximum safe integer for CP-SAT (2^63 - 1)
MAX_SAFE_INTEGER = 9_223_372_036_854_775_807


@dataclass(frozen=True, slots=True)
class ScaledWeights:
    """Integer-scaled objective weights for CP-SAT.

    All weights are multiplied by OBJECTIVE_SCALE_FACTOR and rounded.
    Zero weights remain zero.
    """

    priority_weight: int
    urgency_weight: int
    fairness_weight: int
    expiry_weight: int
    proximity_weight: int
    fill_rate_weight: int

    @classmethod
    def from_objective_weights(cls, weights: ObjectiveWeights) -> ScaledWeights:
        """Convert float weights to scaled integers with overflow checking."""

        def scale(w: float) -> int:
            if w == 0.0:
                return 0
            scaled = round(w * OBJECTIVE_SCALE_FACTOR)
            if scaled > MAX_SAFE_INTEGER:
                raise ValueError(
                    f"Scaled weight {scaled} exceeds MAX_SAFE_INTEGER. "
                    f"Reduce weight or scale factor."
                )
            return scaled

        return cls(
            priority_weight=scale(weights.priority_weight),
            urgency_weight=scale(weights.urgency_weight),
            fairness_weight=scale(weights.fairness_weight),
            expiry_weight=scale(weights.expiry_weight),
            proximity_weight=scale(weights.proximity_weight),
            fill_rate_weight=scale(weights.fill_rate_weight),
        )

    def to_dict(self) -> dict[str, int]:
        """Return weights as dictionary for debugging/logging."""
        return {
            "priority_weight": self.priority_weight,
            "urgency_weight": self.urgency_weight,
            "fairness_weight": self.fairness_weight,
            "expiry_weight": self.expiry_weight,
            "proximity_weight": self.proximity_weight,
            "fill_rate_weight": self.fill_rate_weight,
        }


def scale_objective_coefficient(base_coeff: int, weight: int) -> int:
    """Safely multiply base coefficient by scaled weight.

    Returns scaled coefficient with overflow protection.
    """
    if weight == 0:
        return 0
    if base_coeff == 0:
        return 0

    result = base_coeff * weight
    if result > MAX_SAFE_INTEGER:
        raise ValueError(
            f"Objective coefficient overflow: {base_coeff} * {weight} = {result} > {MAX_SAFE_INTEGER}"
        )
    return result


def scale_objective_coefficient_div(base_coeff: int, divisor: int) -> int:
    """Safely divide base coefficient by divisor for fill_rate/fairness terms.

    Since CP-SAT doesn't support division, we approximate division by multiplying
    by a scaled reciprocal. This function computes:
        floor(base_coeff * SCALE_FACTOR / divisor) / SCALE_FACTOR

    But since we work with integer coefficients, we return:
        floor(base_coeff * OBJECTIVE_SCALE_FACTOR / divisor)

    This gives us the coefficient to multiply with the decision variable to
    approximate (base_coeff / divisor) * var.

    Args:
        base_coeff: Base coefficient (e.g., FILL_RATE_SCALE * weight)
        divisor: Divisor (e.g., outstanding quantity)

    Returns:
        Integer coefficient to multiply with decision variable.
    """
    if divisor == 0:
        return 0
    if base_coeff == 0:
        return 0

    # Compute base_coeff * SCALE_FACTOR / divisor using integer arithmetic
    # We use a larger intermediate scale to preserve precision
    SCALE_FACTOR = OBJECTIVE_SCALE_FACTOR  # 1000
    result = (base_coeff * SCALE_FACTOR) // divisor

    if result > MAX_SAFE_INTEGER:
        raise ValueError(
            f"Objective coefficient overflow in division: {base_coeff} * {SCALE_FACTOR} / {divisor} = {result} > {MAX_SAFE_INTEGER}"
        )
    return result


def validate_objective_bounds(
    variables: dict[tuple[UUID, UUID], Any],
    scaled_weights: ScaledWeights,
    max_quantity_per_var: int = 1_000_000,
) -> None:
    """Validate that objective coefficients won't overflow.

    Args:
        variables: Allocation variables
        scaled_weights: Integer-scaled weights
        max_quantity_per_var: Maximum possible value per variable

    Raises:
        ValueError: If any objective term could exceed MAX_SAFE_INTEGER
    """
    num_vars = len(variables)
    if num_vars == 0:
        return

    max_weight = max(
        scaled_weights.priority_weight,
        scaled_weights.urgency_weight,
        scaled_weights.fairness_weight,
        scaled_weights.expiry_weight,
        scaled_weights.proximity_weight,
        scaled_weights.fill_rate_weight,
    )

    if max_weight == 0:
        return

    # Max possible objective value = max_weight * max_quantity_per_var * num_vars
    max_possible = max_weight * max_quantity_per_var * num_vars
    if max_possible > MAX_SAFE_INTEGER:
        raise ValueError(
            f"Objective may overflow: max_possible={max_possible} > MAX_SAFE_INTEGER={MAX_SAFE_INTEGER}. "
            f"Reduce weights, variable count, or max quantity."
        )
