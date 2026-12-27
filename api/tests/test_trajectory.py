from types import SimpleNamespace

import pytest

from circuits.trajectory_algorithm import TrajectoryOptimizer


@pytest.mark.parametrize("method", ["calculate_optimal_trajectory", "calculate_racing_line"])
def test_parallel_boundaries(method):
    optimizer = TrajectoryOptimizer()
    optimize = getattr(optimizer, method)
    left = [SimpleNamespace(point_order=i, x=i, y=0) for i in reversed(range(10))]
    right = [SimpleNamespace(point_order=i, x=i, y=10) for i in range(10)]
    with pytest.raises(ValueError):
        optimize(left, [])
    points = optimize(left, right)
    assert [x for x, _ in points] == pytest.approx(range(10))
    assert all(0.5 <= y <= 9.5 for _, y in points)
