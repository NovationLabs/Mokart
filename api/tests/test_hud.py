from types import SimpleNamespace

from sessions.routes import _build_hud_frames


def test_hud_converts_units_and_filters_position_glitches():
    points = [
        SimpleNamespace(uwb_x=0.0, uwb_y=0.0, imu_ax=None, imu_ay=None),
        SimpleNamespace(uwb_x=1.0, uwb_y=0.0, imu_ax=2.0, imu_ay=-1.0),
        SimpleNamespace(uwb_x=101.0, uwb_y=0.0, imu_ax=None, imu_ay=None),
        SimpleNamespace(uwb_x=None, uwb_y=None, imu_ax=None, imu_ay=None),
    ]

    frames, best_lap, _, track = _build_hud_frames(points, dt_s=0.1, g_scale=0.5)

    assert [frame.t for frame in frames] == [0.0, 0.1, 0.2, 0.3]
    assert [frame.speed for frame in frames] == [0.0, 12.6, 12.6, 8.2]
    assert (frames[1].gx, frames[1].gy) == (-0.5, 1.0)
    assert frames[-1].x == frames[-2].x
    assert len(track) == 180
    assert best_lap is None
