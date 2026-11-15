from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from app.camera.source import CameraSource
from app.core.config import settings
from app.core.detector import Detection, PPEDetector
from app.core.fire_detector import FireDetector
from app.core.frame_annotator import annotate_frame
from app.core.hazard_rules import is_machine, is_person_down, near_machine
from app.core.line_counter import LineCounter, load_count_lines
from app.core.logging import get_logger
from app.core.pose import Pose, PoseEstimator
from app.core.ppe_assigner import PersonStatus, PPEStatusSmoother, analyze_persons
from app.core.tracker import IoUTracker
from app.core.violation_checker import ViolationChecker

logger = get_logger(__name__)


def build_counts(
    detections: list[Detection],
    persons: list[PersonStatus] | None,
    extra: dict[int, set[str]],
    total_tracks: int,
    fire_seen: dict[str, float] | None,
) -> dict:
    """The numbers the dashboard shows for one frame."""
    counts = {
        "hardhat_count": sum(1 for d in detections if d.class_name == "Hardhat"),
        "vest_count": sum(1 for d in detections if d.class_name == "Safety Vest"),
        "person_count": sum(1 for d in detections if d.class_name == "Person"),
        "total_detections": len(detections),
        "fire_seen": sorted(fire_seen) if fire_seen else [],
    }
    if persons is not None:
        counts.update({
            "unique_person_count": total_tracks,
            "non_compliant_count": sum(1 for p in persons if not p.has_hardhat),
            "no_vest_count": sum(1 for p in persons if not p.has_vest),
            "near_machine_count": sum(1 for kinds in extra.values() if "NEAR-Machine" in kinds),
            "man_down_count": sum(1 for kinds in extra.values() if "MAN-Down" in kinds),
            "persons": [
                {
                    "track_id": p.track_id,
                    "has_hardhat": p.has_hardhat,
                    "has_vest": p.has_vest,
                    "has_pose": p.pose is not None,
                }
                for p in persons
            ],
        })
    return counts


@dataclass
class _CameraEntry:
    camera_id: int
    source: CameraSource
    task: asyncio.Task | None = None
    latest_frame: bytes | None = None  # JPEG bytes for MJPEG stream
    latest_raw: np.ndarray | None = None  # newest full-size camera picture
    latest_full: np.ndarray | None = None  # the same picture with boxes and labels
    latest_counts: dict = field(default_factory=dict)
    alert_sent_until: float = 0.0  # show overlay until this timestamp
    tracker: IoUTracker | None = None
    smoother: PPEStatusSmoother | None = None
    counter: LineCounter | None = None
    frame_no: int = 0


class CameraManager:
    def __init__(
        self,
        detector: PPEDetector,
        pose_estimator: PoseEstimator | None = None,
        fire_detector: FireDetector | None = None,
    ) -> None:
        from app.alerts.dispatcher import AlertDispatcher, build_handlers

        self.detector = detector
        self.pose_estimator = pose_estimator
        self.fire_detector = fire_detector
        self._entries: dict[int, _CameraEntry] = {}
        self._checker = ViolationChecker(
            cooldown_seconds=settings.ALERT_COOLDOWN_SECONDS,
            persist_seconds=settings.VIOLATION_PERSIST_SECONDS,
            require_vest=settings.REQUIRE_VEST,
            persist_by_type={
                "NEAR-Machine": settings.NEAR_MACHINE_PERSIST_SECONDS,
                "MAN-Down": settings.MAN_DOWN_PERSIST_SECONDS,
                "FIRE": settings.FIRE_PERSIST_SECONDS,
                "SMOKE": settings.FIRE_PERSIST_SECONDS,
            },
        )
        self._ws_subscribers: dict[int, list[asyncio.Queue]] = {}
        # One dispatcher for all cameras, so two cameras never play two sirens over each other
        self._dispatcher = AlertDispatcher(build_handlers(settings))
        self._background: set[asyncio.Task] = set()
        self._count_lines = load_count_lines(settings.COUNT_LINES_FILE)

    async def start(self) -> None:
        # Restore active cameras from DB on startup
        try:
            from app.db.session import AsyncSessionLocal
            from app.db.models import Camera
            from sqlalchemy import select

            async with AsyncSessionLocal() as session:
                result = await session.execute(select(Camera).where(Camera.is_active == True))  # noqa: E712
                cameras = result.scalars().all()
                for cam in cameras:
                    await self._launch_camera(cam.id, cam.source_type, cam.source_uri)
        except Exception as exc:
            logger.warning("Could not restore active cameras from DB: %s", exc)

    async def stop(self) -> None:
        for entry in list(self._entries.values()):
            if entry.task:
                entry.task.cancel()
                try:
                    await entry.task
                except asyncio.CancelledError:
                    pass
            await entry.source.release()
        self._entries.clear()

    def _build_source(self, source_type: str, source_uri: str) -> CameraSource:
        if source_type == "webcam":
            from app.camera.webcam_source import WebcamSource
            return WebcamSource(int(source_uri))
        elif source_type == "rtsp":
            from app.camera.rtsp_source import RTSPSource
            return RTSPSource(source_uri)
        elif source_type == "file":
            from app.camera.file_source import FileSource
            return FileSource(source_uri)
        else:
            raise ValueError(f"Unknown source_type: {source_type!r}")

    async def _launch_camera(
        self, camera_id: int, source_type: str, source_uri: str
    ) -> bool:
        if camera_id in self._entries and self._entries[camera_id].task and not self._entries[camera_id].task.done():
            logger.warning("Camera %d already running", camera_id)
            return False

        source = self._build_source(source_type, source_uri)
        connected = await source.connect()
        if not connected:
            return False

        entry = _CameraEntry(camera_id=camera_id, source=source)
        if settings.ENABLE_TRACKING:
            entry.tracker = IoUTracker(
                iou_threshold=settings.TRACK_IOU_THRESHOLD,
                max_age=settings.TRACK_MAX_AGE,
                min_hits=settings.TRACK_MIN_HITS,
            )
            entry.smoother = PPEStatusSmoother(window=settings.PPE_SMOOTHING_WINDOW)
            line = self._count_lines.get(camera_id)
            if line is not None:
                entry.counter = LineCounter(line, confirm_frames=settings.COUNT_CONFIRM_FRAMES)
        self._entries[camera_id] = entry
        entry.task = asyncio.create_task(
            self._process_loop(entry), name=f"camera-{camera_id}"
        )
        logger.info("Camera %d processing started", camera_id)
        return True

    async def start_camera(self, camera_id: int, source_type: str, source_uri: str) -> bool:
        return await self._launch_camera(camera_id, source_type, source_uri)

    async def stop_camera(self, camera_id: int) -> bool:
        entry = self._entries.get(camera_id)
        if entry is None:
            return False
        if entry.task:
            entry.task.cancel()
            try:
                await entry.task
            except asyncio.CancelledError:
                pass
        await entry.source.release()
        self._entries.pop(camera_id, None)
        self._checker.reset(camera_id)
        logger.info("Camera %d stopped", camera_id)
        return True

    def _infer(
        self, frame: np.ndarray, look_for_fire: bool = False
    ) -> tuple[list[Detection], list[Pose], dict[str, float] | None]:
        detections = self.detector.detect(frame)
        poses = self.pose_estimator.estimate(frame) if self.pose_estimator else []
        fire = self.fire_detector.detect(frame) if look_for_fire and self.fire_detector else None
        return detections, poses, fire

    def apply_settings(self) -> None:
        """Use settings changed on the Settings page at once, without a restart."""
        from app.alerts.dispatcher import AlertDispatcher, build_handlers

        self._checker.require_vest = settings.REQUIRE_VEST
        self._checker.cooldown_seconds = settings.ALERT_COOLDOWN_SECONDS
        self._checker.persist_seconds = settings.VIOLATION_PERSIST_SECONDS
        self._dispatcher = AlertDispatcher(build_handlers(settings))

    def _spawn(self, coro) -> None:
        """Run ``coro`` in the background so the video never waits for a siren or a Telegram call."""
        task = asyncio.create_task(coro)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _process_loop(self, entry: _CameraEntry) -> None:
        camera_id = entry.camera_id
        loop = asyncio.get_event_loop()

        try:
            while True:
                frame = await entry.source.read_frame()
                if frame is None:
                    await asyncio.sleep(0.05)
                    continue

                entry.frame_no += 1
                look_for_fire = (
                    settings.FIRE_ENABLED
                    and self.fire_detector is not None
                    and entry.frame_no % max(1, settings.FIRE_EVERY_N_FRAMES) == 0
                )
                # Run YOLO in thread pool so we don't block the event loop
                detections, poses, fire_seen = await loop.run_in_executor(
                    None, self._infer, frame, look_for_fire
                )

                persons: list[PersonStatus] | None = None
                extra: dict[int, set[str]] = {}
                flags: dict[int, list[str]] = {}
                if entry.tracker is not None:
                    tracked = entry.tracker.update(
                        [d for d in detections if d.class_name == "Person"]
                    )
                    persons = entry.smoother.update(analyze_persons(tracked, detections, poses))

                    machines = [d for d in detections if is_machine(d)]
                    for status in persons:
                        if status.track_id is None:
                            continue
                        active: set[str] = set()
                        if settings.NEAR_MACHINE_ENABLED and near_machine(
                            status.person, machines, settings.NEAR_MACHINE_MARGIN
                        ):
                            active.add("NEAR-Machine")
                        if settings.MAN_DOWN_ENABLED and is_person_down(
                            status.person, status.pose, (frame.shape[1], frame.shape[0])
                        ):
                            active.add("MAN-Down")
                        if active:
                            extra[status.track_id] = active
                            flags[status.track_id] = sorted(active)

                    if entry.counter is not None:
                        height, width = frame.shape[:2]
                        feet = {
                            s.track_id: ((s.person.x1 + s.person.x2) / 2 / width, s.person.y2 / height)
                            for s in persons
                            if s.track_id is not None
                        }
                        from app.db.crossings import record_crossing

                        for track_id, direction in entry.counter.update(feet):
                            self._spawn(record_crossing(camera_id, track_id, direction))

                hardhat_count = sum(1 for d in detections if d.class_name == "Hardhat")
                vest_count = sum(1 for d in detections if d.class_name == "Safety Vest")
                person_count = sum(1 for d in detections if d.class_name == "Person")

                hardhat_count = sum(1 for d in detections if d.class_name == "Hardhat")
                vest_count = sum(1 for d in detections if d.class_name == "Safety Vest")
                person_count = sum(1 for d in detections if d.class_name == "Person")

                entry.latest_counts = build_counts(
                    detections,
                    persons,
                    extra,
                    entry.tracker.total_tracks if entry.tracker else 0,
                    fire_seen,
                )

                # Check for violations (quick pre-check before saving frame)
                if persons is not None:
                    violations = self._checker.check_tracks(camera_id, persons, extra=extra)
                else:
                    violation = self._checker.check(camera_id, detections)
                    violations = [violation] if violation is not None else []
                if fire_seen is not None:
                    violations += self._checker.check_scene(camera_id, fire_seen)

                if violations:
                    frame_dir = os.path.join(settings.FRAMES_DIR, f"camera_{camera_id}")
                    os.makedirs(frame_dir, exist_ok=True)
                    fname = f"violation_{int(time.time() * 1000)}.jpg"
                    frame_path = os.path.join(frame_dir, fname)
                    await loop.run_in_executor(None, cv2.imwrite, frame_path, frame)
                    entry.alert_sent_until = time.time() + 3.0
                    for violation in violations:
                        violation.frame_path = frame_path
                        self._spawn(self._dispatcher.dispatch(violation))

                # Annotate frame for MJPEG stream
                show_alert = time.time() < entry.alert_sent_until
                annotated = annotate_frame(
                    frame, detections, hardhat_count, vest_count, person_count, show_alert,
                    persons=persons,
                    count_line=(
                        (entry.counter.spec.start, entry.counter.spec.end) if entry.counter else None
                    ),
                    flags=flags,
                    fire_seen=sorted(fire_seen) if fire_seen else None,
                )
                entry.latest_raw, entry.latest_full = frame, annotated
                resized = cv2.resize(annotated, (640, 480))
                _, jpeg = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, 70])
                entry.latest_frame = jpeg.tobytes()

                # Push detection event to WebSocket subscribers
                await self._broadcast(camera_id, entry.latest_counts)

                await asyncio.sleep(0)  # yield to event loop

        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.exception("Error in camera %d processing loop: %s", camera_id, exc)

    async def _broadcast(self, camera_id: int, data: dict) -> None:
        queues = self._ws_subscribers.get(camera_id, [])
        for q in list(queues):
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                pass

    def subscribe(self, camera_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=10)
        self._ws_subscribers.setdefault(camera_id, []).append(q)
        return q

    def unsubscribe(self, camera_id: int, q: asyncio.Queue) -> None:
        subs = self._ws_subscribers.get(camera_id, [])
        if q in subs:
            subs.remove(q)

    def snapshot(self, camera_id: int) -> dict | None:
        """Save the newest full-size picture of a camera, plain and with boxes. None if no picture yet."""
        entry = self._entries.get(camera_id)
        if entry is None or entry.latest_raw is None or entry.latest_full is None:
            return None
        folder = os.path.join(settings.FRAMES_DIR, "snapshots")
        os.makedirs(folder, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        raw_path = os.path.join(folder, f"cam{camera_id}_{stamp}_raw.jpg")
        detected_path = os.path.join(folder, f"cam{camera_id}_{stamp}_detected.jpg")
        cv2.imwrite(raw_path, entry.latest_raw, [cv2.IMWRITE_JPEG_QUALITY, 96])
        cv2.imwrite(detected_path, entry.latest_full, [cv2.IMWRITE_JPEG_QUALITY, 96])
        return {"raw_path": raw_path, "detected_path": detected_path}

    def get_latest_frame(self, camera_id: int) -> bytes | None:
        entry = self._entries.get(camera_id)
        return entry.latest_frame if entry else None

    def is_running(self, camera_id: int) -> bool:
        entry = self._entries.get(camera_id)
        return entry is not None and entry.task is not None and not entry.task.done()
