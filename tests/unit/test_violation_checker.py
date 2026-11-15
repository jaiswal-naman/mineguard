from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from app.core.detector import Detection
from app.core.ppe_assigner import PersonStatus
from app.core.violation_checker import ViolationChecker


def make_detection(class_name: str, confidence: float = 0.9) -> Detection:
    return Detection(
        class_id=0,
        class_name=class_name,
        confidence=confidence,
        x1=0, y1=0, x2=100, y2=100,
        color=(255, 0, 0),
    )


def make_status(track_id: int | None, has_hardhat: bool) -> PersonStatus:
    person = make_detection("Person")
    person.track_id = track_id
    return PersonStatus(person=person, pose=None, has_hardhat=has_hardhat, has_vest=True)


@pytest.fixture
def checker():
    return ViolationChecker(cooldown_seconds=10, persist_seconds=5)


def test_no_violation_when_hardhat_present(checker):
    detections = [make_detection("Hardhat"), make_detection("Person")]
    result = checker.check(camera_id=1, detections=detections)
    assert result is None


def test_no_violation_when_no_person(checker):
    detections = [make_detection("Hardhat")]
    result = checker.check(camera_id=1, detections=detections)
    assert result is None


def test_no_violation_before_persist_threshold(checker):
    detections = [make_detection("Person")]
    # Should not trigger immediately (persist_seconds=5)
    result = checker.check(camera_id=1, detections=detections)
    assert result is None


def test_violation_after_persist_threshold(checker):
    camera_id = 1
    detections = [make_detection("Person")]

    # Push last_hardhat_time far into the past
    with patch("time.time", return_value=1000.0):
        checker._get_state(camera_id).last_hardhat_time = 990.0  # 10s ago

    with patch("time.time", return_value=1000.0):
        result = checker.check(camera_id=camera_id, detections=detections)

    assert result is not None
    assert result.violation_type == "NO-Hardhat"
    assert result.camera_id == camera_id


def test_cooldown_prevents_duplicate_alert(checker):
    camera_id = 2
    detections = [make_detection("Person")]

    # First alert at t=1000
    with patch("time.time", return_value=1000.0):
        checker._get_state(camera_id).last_hardhat_time = 980.0
        first = checker.check(camera_id=camera_id, detections=detections)

    # Second check at t=1005 (only 5s later, cooldown=10)
    with patch("time.time", return_value=1005.0):
        second = checker.check(camera_id=camera_id, detections=detections)

    assert first is not None
    assert second is None


def test_alert_fires_again_after_cooldown(checker):
    camera_id = 3
    detections = [make_detection("Person")]

    with patch("time.time", return_value=1000.0):
        checker._get_state(camera_id).last_hardhat_time = 980.0
        first = checker.check(camera_id=camera_id, detections=detections)

    # After cooldown (10s) + a bit more
    with patch("time.time", return_value=1015.0):
        second = checker.check(camera_id=camera_id, detections=detections)

    assert first is not None
    assert second is not None


def test_per_camera_isolation(checker):
    detections_no_hardhat = [make_detection("Person")]
    detections_with_hardhat = [make_detection("Hardhat"), make_detection("Person")]

    with patch("time.time", return_value=1000.0):
        checker._get_state(1).last_hardhat_time = 980.0
        checker._get_state(2).last_hardhat_time = 980.0

    with patch("time.time", return_value=1000.0):
        result_cam1 = checker.check(1, detections_no_hardhat)
        result_cam2 = checker.check(2, detections_with_hardhat)

    assert result_cam1 is not None
    assert result_cam2 is None


def test_reset_clears_state(checker):
    camera_id = 4
    checker._get_state(camera_id)
    assert camera_id in checker._states
    checker.reset(camera_id)
    assert camera_id not in checker._states


def test_track_violation_after_persist_threshold(checker):
    with patch("time.time", return_value=1000.0):
        assert checker.check_tracks(1, [make_status(7, has_hardhat=False)]) == []

    with patch("time.time", return_value=1006.0):
        events = checker.check_tracks(1, [make_status(7, has_hardhat=False)])

    assert len(events) == 1
    assert events[0].track_id == 7
    assert events[0].violation_type == "NO-Hardhat"


def test_track_violation_only_for_offending_worker(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_status(1, True), make_status(2, False)])

    with patch("time.time", return_value=1006.0):
        events = checker.check_tracks(1, [make_status(1, True), make_status(2, False)])

    assert [e.track_id for e in events] == [2]


def test_track_cooldown_is_per_worker(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_status(1, False)])
    with patch("time.time", return_value=1006.0):
        first = checker.check_tracks(1, [make_status(1, False)])
    with patch("time.time", return_value=1007.0):
        checker.check_tracks(1, [make_status(1, False), make_status(2, False)])
    with patch("time.time", return_value=1013.0):
        second = checker.check_tracks(1, [make_status(1, False), make_status(2, False)])

    assert [e.track_id for e in first] == [1]
    # Worker 1 still in cooldown, worker 2 has now persisted long enough
    assert [e.track_id for e in second] == [2]


def test_putting_on_hardhat_resets_track_timer(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_status(1, False)])
    with patch("time.time", return_value=1004.0):
        checker.check_tracks(1, [make_status(1, True)])
    with patch("time.time", return_value=1008.0):
        events = checker.check_tracks(1, [make_status(1, False)])

    assert events == []


def test_untracked_people_ignored(checker):
    with patch("time.time", return_value=1000.0):
        assert checker.check_tracks(1, [make_status(None, False)]) == []
    assert checker._track_states == {}


def test_stale_track_state_pruned(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_status(1, False)])
    with patch("time.time", return_value=1000.0 + checker.TRACK_STATE_TTL_SECONDS + 1):
        checker.check_tracks(1, [])
    assert checker._track_states == {}


def test_reset_clears_track_state(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_status(1, False)])
        checker.check_tracks(2, [make_status(1, False)])
    checker.reset(1)
    assert list(checker._track_states) == [(2, 1)]


# ── Mine edition: jacket, machine, lying down, fire ─────────────────────────────────────────────

def make_worker(track_id: int, has_hardhat: bool = True, has_vest: bool = True) -> PersonStatus:
    person = make_detection("Person")
    person.track_id = track_id
    return PersonStatus(person=person, pose=None, has_hardhat=has_hardhat, has_vest=has_vest)


def types(events):
    return sorted(e.violation_type for e in events)


def test_vest_missing_alerts_after_persist_threshold(checker):
    with patch("time.time", return_value=1000.0):
        assert checker.check_tracks(1, [make_worker(7, has_vest=False)]) == []
    with patch("time.time", return_value=1006.0):
        events = checker.check_tracks(1, [make_worker(7, has_vest=False)])
    assert types(events) == ["NO-Safety Vest"]
    assert events[0].track_id == 7 and events[0].camera_id == 1


def test_helmet_and_vest_on_gives_no_events(checker):
    for t in (1000.0, 1010.0, 1030.0):
        with patch("time.time", return_value=t):
            assert checker.check_tracks(1, [make_worker(7)]) == []


def test_both_missing_gives_one_event_of_each_type(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_worker(7, False, False)])
    with patch("time.time", return_value=1006.0):
        events = checker.check_tracks(1, [make_worker(7, False, False)])
    assert types(events) == ["NO-Hardhat", "NO-Safety Vest"]


def test_vest_cooldown_then_alerts_again():
    checker = ViolationChecker(cooldown_seconds=60, persist_seconds=10)
    worker = [make_worker(7, has_vest=False)]
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, worker)
    with patch("time.time", return_value=1010.0):
        assert types(checker.check_tracks(1, worker)) == ["NO-Safety Vest"]
    with patch("time.time", return_value=1040.0):
        assert checker.check_tracks(1, worker) == []
    with patch("time.time", return_value=1070.0):
        assert types(checker.check_tracks(1, worker)) == ["NO-Safety Vest"]


def test_require_vest_off_ignores_the_jacket_but_still_checks_the_helmet():
    checker = ViolationChecker(cooldown_seconds=10, persist_seconds=5, require_vest=False)
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, [make_worker(7, False, False)])
    with patch("time.time", return_value=1006.0):
        events = checker.check_tracks(1, [make_worker(7, False, False)])
    assert types(events) == ["NO-Hardhat"]


def test_near_machine_alerts_after_two_seconds(checker):
    worker = [make_worker(7)]
    with patch("time.time", return_value=1000.0):
        assert checker.check_tracks(1, worker, extra={7: {"NEAR-Machine"}}) == []
    with patch("time.time", return_value=1002.0):
        events = checker.check_tracks(1, worker, extra={7: {"NEAR-Machine"}})
    assert types(events) == ["NEAR-Machine"] and events[0].track_id == 7


def test_stepping_away_from_the_machine_resets_the_timer(checker):
    worker = [make_worker(7)]
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, worker, extra={7: {"NEAR-Machine"}})
    with patch("time.time", return_value=1001.0):
        checker.check_tracks(1, worker, extra={})
    with patch("time.time", return_value=1002.5):
        assert checker.check_tracks(1, worker, extra={7: {"NEAR-Machine"}}) == []


def test_man_down_needs_ten_seconds(checker):
    worker = [make_worker(7)]
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, worker, extra={7: {"MAN-Down"}})
    with patch("time.time", return_value=1009.0):
        assert checker.check_tracks(1, worker, extra={7: {"MAN-Down"}}) == []
    with patch("time.time", return_value=1010.0):
        assert types(checker.check_tracks(1, worker, extra={7: {"MAN-Down"}})) == ["MAN-Down"]


def test_fire_alerts_after_three_seconds_then_waits_for_cooldown(checker):
    with patch("time.time", return_value=1000.0):
        assert checker.check_scene(1, {"FIRE": 0.8}) == []
    with patch("time.time", return_value=1003.0):
        events = checker.check_scene(1, {"FIRE": 0.9})
        assert types(events) == ["FIRE"] and events[0].track_id is None
    with patch("time.time", return_value=1006.0):
        assert checker.check_scene(1, {"FIRE": 0.9}) == []


def test_fire_gone_resets_the_timer_and_smoke_is_separate(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_scene(1, {"FIRE": 0.8})
    with patch("time.time", return_value=1002.0):
        checker.check_scene(1, {})
    with patch("time.time", return_value=1004.0):
        assert checker.check_scene(1, {"FIRE": 0.8, "SMOKE": 0.7}) == []
    with patch("time.time", return_value=1007.0):
        assert types(checker.check_scene(1, {"FIRE": 0.8, "SMOKE": 0.7})) == ["FIRE", "SMOKE"]


def test_reset_clears_scene_state(checker):
    with patch("time.time", return_value=1000.0):
        checker.check_scene(1, {"FIRE": 0.8})
    checker.reset(1)
    assert checker._scene_states == {}


def test_near_machine_cooldown_then_alerts_again():
    checker = ViolationChecker(cooldown_seconds=60, persist_seconds=10)
    worker, near = [make_worker(7)], {7: {"NEAR-Machine"}}
    with patch("time.time", return_value=1000.0):
        checker.check_tracks(1, worker, extra=near)
    with patch("time.time", return_value=1002.0):
        assert types(checker.check_tracks(1, worker, extra=near)) == ["NEAR-Machine"]
    with patch("time.time", return_value=1030.0):
        assert checker.check_tracks(1, worker, extra=near) == []
    with patch("time.time", return_value=1062.0):
        assert types(checker.check_tracks(1, worker, extra=near)) == ["NEAR-Machine"]


def test_a_missed_look_does_not_restart_the_fire_quiet_period():
    checker = ViolationChecker(cooldown_seconds=60, persist_seconds=10)
    with patch("time.time", return_value=1000.0):
        checker.check_scene(1, {"FIRE": 0.8})
    with patch("time.time", return_value=1003.0):
        assert types(checker.check_scene(1, {"FIRE": 0.8})) == ["FIRE"]
    with patch("time.time", return_value=1005.0):
        checker.check_scene(1, {})  # the model missed it once
    for t in (1006.0, 1009.0, 1012.0, 1030.0):
        with patch("time.time", return_value=t):
            assert checker.check_scene(1, {"FIRE": 0.8}) == []
    with patch("time.time", return_value=1064.0):
        assert types(checker.check_scene(1, {"FIRE": 0.8})) == ["FIRE"]
