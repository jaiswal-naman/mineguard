from __future__ import annotations

from typing import Optional

from app.core.detector import Detection
from app.core.pose import LEFT_HIP, LEFT_SHOULDER, RIGHT_HIP, RIGHT_SHOULDER, Pose

MACHINE_CLASSES = {"machinery", "vehicle"}  # the names ppe.pt uses, compared in lower case
DRIVER_INSIDE_FRACTION = 0.9  # a person this far inside a machine's box is the driver in the cab
DOWN_BOX_RATIO = 1.2  # without a pose, wider than this times the height means lying down
EDGE_MARGIN = 0.02  # a box this close to the picture edge is treated as cut off


def is_machine(det: Detection) -> bool:
    return det.class_name.lower() in MACHINE_CLASSES


def _fraction_inside(person: Detection, machine: Detection) -> float:
    ix = max(0, min(person.x2, machine.x2) - max(person.x1, machine.x1))
    iy = max(0, min(person.y2, machine.y2) - max(person.y1, machine.y1))
    area = max(1, (person.x2 - person.x1) * (person.y2 - person.y1))
    return ix * iy / area


def near_machine(person: Detection, machines: list[Detection], margin: float = 0.5) -> bool:
    """True when the person's feet are within ``margin`` machine-sizes of a machine.

    A person almost entirely inside a machine's box is its driver and is not counted.
    """
    foot_x = (person.x1 + person.x2) / 2
    foot_y = person.y2
    for machine in machines:
        if _fraction_inside(person, machine) >= DRIVER_INSIDE_FRACTION:
            continue
        w = machine.x2 - machine.x1
        h = machine.y2 - machine.y1
        if (
            machine.x1 - margin * w <= foot_x <= machine.x2 + margin * w
            and machine.y1 - margin * h <= foot_y <= machine.y2 + margin * h
        ):
            return True
    return False


def is_person_down(
    person: Detection, pose: Optional[Pose], frame_size: Optional[tuple[int, int]] = None
) -> bool:
    """True when the body lies closer to flat than upright.

    With a pose: the line from the middle of the shoulders to the middle of the hips is more
    sideways than up and down. Half a torso in view (shoulders without hips, or the other way)
    is never "down". Without a pose, or with no torso point at all: the box is wider than it is
    tall.
    """
    if pose is not None:
        shoulders = pose.visible((LEFT_SHOULDER, RIGHT_SHOULDER))
        hips = pose.visible((LEFT_HIP, RIGHT_HIP))
        if len(shoulders) and len(hips):
            dx, dy = hips.mean(axis=0) - shoulders.mean(axis=0)
            return bool(abs(dx) > abs(dy))
        if len(shoulders) or len(hips):
            # Only part of the body is in view (a person close to the camera shows head and
            # shoulders in a wide box). That is not enough to say someone is lying down.
            return False
    w = person.x2 - person.x1
    h = max(1, person.y2 - person.y1)
    if frame_size is not None:
        # A box cut off by the left, right or bottom edge of the picture shows only part of a
        # body (a person close to the camera), so its shape says nothing about lying down.
        frame_w, frame_h = frame_size
        if (
            person.x1 <= EDGE_MARGIN * frame_w
            or person.x2 >= (1 - EDGE_MARGIN) * frame_w
            or person.y2 >= (1 - EDGE_MARGIN) * frame_h
        ):
            return False
    return w / h > DOWN_BOX_RATIO
