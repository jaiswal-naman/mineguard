from __future__ import annotations

import numpy as np

from app.core.detector import Detection
from app.core.hazard_rules import is_machine, is_person_down, near_machine
from app.core.pose import Pose


def box(name, x1, y1, x2, y2) -> Detection:
    return Detection(class_id=0, class_name=name, confidence=0.9, x1=x1, y1=y1, x2=x2, y2=y2, color=(0, 0, 0))


def pose(points: dict[int, tuple[float, float]]) -> Pose:
    kpts = np.zeros((17, 3))
    for index, (x, y) in points.items():
        kpts[index] = (x, y, 0.9)
    return Pose(x1=0, y1=0, x2=100, y2=100, confidence=0.9, keypoints=kpts)


DUMPER = box("machinery", 400, 200, 600, 400)  # 200 x 200


def test_machine_names_are_matched_in_lower_case():
    assert is_machine(box("machinery", 0, 0, 1, 1)) and is_machine(box("Vehicle", 0, 0, 1, 1))
    assert not is_machine(box("Person", 0, 0, 1, 1))


def test_feet_inside_the_widened_machine_box_are_too_close():
    worker = box("Person", 620, 300, 660, 430)  # feet at (640, 430): 40 px right of the dumper
    assert near_machine(worker, [DUMPER], margin=0.5)


def test_a_person_three_machine_widths_away_is_fine():
    worker = box("Person", 1180, 300, 1220, 430)
    assert not near_machine(worker, [DUMPER], margin=0.5)


def test_the_driver_inside_the_cab_is_ignored():
    driver = box("Person", 450, 220, 500, 320)
    assert not near_machine(driver, [DUMPER], margin=0.5)


def test_no_machine_means_not_near():
    assert not near_machine(box("Person", 0, 0, 50, 100), [], margin=0.5)


def test_standing_pose_is_not_down():
    upright = pose({5: (40, 20), 6: (60, 20), 11: (42, 70), 12: (58, 70)})
    assert not is_person_down(box("Person", 30, 0, 70, 100), upright)


def test_horizontal_torso_is_down():
    flat = pose({5: (20, 80), 6: (20, 90), 11: (70, 82), 12: (70, 92)})
    assert is_person_down(box("Person", 0, 70, 100, 100), flat)


def test_without_a_pose_a_wide_box_is_down_and_a_tall_box_is_not():
    assert is_person_down(box("Person", 0, 0, 200, 80), None)
    assert not is_person_down(box("Person", 0, 0, 80, 200), None)


def test_a_pose_with_a_hidden_torso_falls_back_to_the_box():
    no_torso = pose({0: (50, 10)})
    assert is_person_down(box("Person", 0, 0, 200, 80), no_torso)


def test_head_and_shoulders_close_to_the_camera_is_not_down():
    # A person sitting at a laptop: shoulders in view, hips below the frame, a wide box
    close_up = pose({0: (200, 80), 5: (120, 260), 6: (280, 260)})
    assert not is_person_down(box("Person", 40, 20, 440, 300), close_up)


def test_a_wide_box_cut_by_the_picture_edge_is_not_down_without_a_pose():
    # seated close to a 1920x1080 camera: the box runs out of the bottom of the picture
    assert not is_person_down(box("Person", 401, 281, 1688, 1080), None, (1920, 1080))
    # the same shape fully inside the picture (a person lying on the floor) is down
    assert is_person_down(box("Person", 400, 600, 1300, 900), None, (1920, 1080))
