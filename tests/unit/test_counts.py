from __future__ import annotations

from app.camera.manager import build_counts
from app.core.detector import Detection
from app.core.ppe_assigner import PersonStatus


def det(name: str, track_id: int | None = None) -> Detection:
    return Detection(class_id=0, class_name=name, confidence=0.9, x1=0, y1=0, x2=10, y2=10,
                     color=(0, 0, 0), track_id=track_id)


def worker(track_id: int, hardhat: bool, vest: bool) -> PersonStatus:
    return PersonStatus(person=det("Person", track_id), pose=None, has_hardhat=hardhat, has_vest=vest)


def test_a_worker_without_a_jacket_is_counted():
    persons = [worker(1, True, True), worker(7, True, False)]
    counts = build_counts([det("Person"), det("Person")], persons, {}, 2, None)
    assert counts["no_vest_count"] == 1
    assert counts["non_compliant_count"] == 0
    assert counts["person_count"] == 2 and counts["unique_person_count"] == 2


def test_machine_and_down_counts_come_from_the_extra_problems():
    persons = [worker(1, True, True), worker(2, True, True)]
    counts = build_counts([], persons, {1: {"NEAR-Machine"}, 2: {"MAN-Down"}}, 2, None)
    assert counts["near_machine_count"] == 1 and counts["man_down_count"] == 1


def test_fire_seen_is_listed_and_untracked_frames_have_no_person_counts():
    counts = build_counts([det("Hardhat")], None, {}, 0, {"FIRE": 0.8})
    assert counts["fire_seen"] == ["FIRE"] and counts["hardhat_count"] == 1
    assert "no_vest_count" not in counts
