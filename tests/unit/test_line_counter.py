from __future__ import annotations

import json

from app.core.line_counter import LineCounter, LineSpec, load_count_lines

SPEC = LineSpec(start=(0.0, 0.5), end=(1.0, 0.5), in_side="below")


def walk(counter: LineCounter, track_id: int, ys: list[float]):
    events = []
    for y in ys:
        events += counter.update({track_id: (0.5, y)})
    return events


def test_walking_from_above_to_below_counts_one_in():
    counter = LineCounter(SPEC)
    assert walk(counter, 1, [0.3] * 3 + [0.7] * 3) == [(1, "in")]


def test_walking_back_counts_one_out():
    counter = LineCounter(SPEC)
    walk(counter, 1, [0.3] * 3 + [0.7] * 3)
    assert walk(counter, 1, [0.3] * 3) == [(1, "out")]


def test_jitter_across_the_line_for_fewer_than_three_frames_does_not_count():
    counter = LineCounter(SPEC)
    assert walk(counter, 1, [0.3] * 3 + [0.6, 0.6, 0.3, 0.3, 0.6, 0.3]) == []


def test_a_person_who_starts_below_does_not_count_as_entering():
    counter = LineCounter(SPEC)
    assert walk(counter, 1, [0.8] * 10) == []


def test_two_people_are_counted_separately():
    counter = LineCounter(SPEC)
    events = []
    for _ in range(3):
        events += counter.update({1: (0.2, 0.3), 2: (0.8, 0.7)})
    for _ in range(3):
        events += counter.update({1: (0.2, 0.7), 2: (0.8, 0.3)})
    assert sorted(events) == [(1, "in"), (2, "out")]


def test_in_side_above_flips_the_directions():
    counter = LineCounter(LineSpec(start=(0.0, 0.5), end=(1.0, 0.5), in_side="above"))
    assert walk(counter, 1, [0.3] * 3 + [0.7] * 3) == [(1, "out")]


def test_vertical_line_with_in_side_right():
    counter = LineCounter(LineSpec(start=(0.5, 0.0), end=(0.5, 1.0), in_side="right"))
    events = []
    for x in [0.2] * 3 + [0.8] * 3:
        events += counter.update({1: (x, 0.5)})
    assert events == [(1, "in")]


def test_the_config_file_is_read_and_a_missing_file_gives_no_lines(tmp_path):
    file = tmp_path / "count_lines.json"
    file.write_text(json.dumps({"1": {"start": [0.05, 0.6], "end": [0.95, 0.6], "in_side": "below"}}))
    lines = load_count_lines(str(file))
    assert lines[1].start == (0.05, 0.6) and lines[1].in_side == "below"
    assert load_count_lines(str(tmp_path / "nope.json")) == {}


def test_a_bad_count_file_gives_no_lines_and_does_not_crash(tmp_path):
    wrong_word = tmp_path / "wrong_word.json"
    wrong_word.write_text(json.dumps({"1": {"start": [0, 0.5], "end": [1, 0.5], "in_side": "inwards"}}))
    not_json = tmp_path / "not_json.json"
    not_json.write_text("{ this is not json")
    assert load_count_lines(str(wrong_word)) == {}
    assert load_count_lines(str(not_json)) == {}


def test_an_inside_side_along_the_line_is_refused(tmp_path):
    import pytest

    with pytest.raises(ValueError):
        LineSpec(start=(0.5, 0.0), end=(0.5, 1.0), in_side="below")  # upright line, "below" is along it
    file = tmp_path / "count_lines.json"
    file.write_text(json.dumps({"1": {"start": [0.5, 0.0], "end": [0.5, 1.0], "in_side": "below"}}))
    assert load_count_lines(str(file)) == {}
