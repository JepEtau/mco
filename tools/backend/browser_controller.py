from __future__ import annotations

from datetime import datetime
from fractions import Fraction
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QObject,
    QProcess,
    QThread,
    Signal,
    Slot,
)

from logger import log
from parsers import (
    TASK_NAMES,
    directories,
    ep_key,
    get_frame_rate,
)
from utils.media import extract_media_info_mco
from utils.mco_types import Scene
from denc import (
    frame_to_s,
    ffmpeg_exe,
    VideoStream,
)

from ._types import Selection
from .common_controller import CommonController
from .user_preferences import UserPreferences

if TYPE_CHECKING:
    from ui.window_browser import BrowserWindow


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
THUMBNAILS_DIR_NAME = "thumbnails"
THUMBNAILS_SUBDIR = "4x3"
THUMBNAIL_W = 144
THUMBNAIL_H = 108
VIDEO_EXTENSIONS = {".mkv", ".mxf", ".mp4", ".mov", ".avi"}

ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

ACTION_SCRIPTS: dict[str, str] = {
    "extract": "extract.py",
    "upscale": "upscale.py",
    "hr": "hr.py",
    "stabilize": "st.py",
    "dust_cleaner": "dsr.py",
}


class ThumbnailWorker(QThread):
    """Background worker that extracts mid-scene thumbnail images into the cache directory."""

    signal_thumbnail_ready = Signal(int, str)
    signal_thumbnail_error = Signal(int, str)

    def __init__(
        self,
        k_ep: str,
        k_ch: str,
        scenes: list[Scene],
        cache_root: Path,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.k_ep = k_ep
        self.k_ch = k_ch
        self.scenes = scenes
        self.cache_root = cache_root
        self._stop_event = threading.Event()
        self._frame_rates: dict[str, Fraction] = {}

    def stop(self) -> None:
        self._stop_event.set()

    def _get_frame_rate(self, video_path: str) -> Fraction:
        if video_path in self._frame_rates:
            return self._frame_rates[video_path]
        fps: Fraction | None = None
        try:
            media_info = extract_media_info_mco(Path(video_path))
            if media_info is not None and media_info.video is not None:
                raw_fps = media_info.video.frame_rate_r
                if isinstance(raw_fps, Fraction):
                    fps = raw_fps
                else:
                    fps = Fraction(str(raw_fps)).limit_denominator(10000)
        except Exception:
            fps = None
        if fps is None:
            fps = Fraction(get_frame_rate()).limit_denominator(10000)
        self._frame_rates[video_path] = fps
        return fps

    def run(self) -> None:
        out_dir = (
            self.cache_root
            / THUMBNAILS_DIR_NAME
            / THUMBNAILS_SUBDIR
            / self.k_ep
            / self.k_ch
        )
        out_dir.mkdir(parents=True, exist_ok=True)
        ffmpeg = ffmpeg_exe

        for scene_no, scene in enumerate(self.scenes):
            if self._stop_event.is_set():
                return

            thumb_path = out_dir / f"scene_{scene_no:03d}.png"
            if thumb_path.is_file() and thumb_path.stat().st_size > 0:
                self.signal_thumbnail_ready.emit(scene_no, str(thumb_path))
                continue

            try:
                src_scene = scene["src"].primary_scene()
                src_input = src_scene.in_scene["inputs"].progressive()
                video_path = str(src_input.filepath)
                if not Path(video_path).is_file():
                    self.signal_thumbnail_error.emit(
                        scene_no, f"Missing source video: {video_path}"
                    )
                    continue

                mid_frame = max(
                    0,
                    src_scene.start + (src_scene.count // 2) - src_input.start,
                )
                fps = self._get_frame_rate(video_path)
                timestamp = frame_to_s(mid_frame, fps)

                cmd = [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{timestamp:.3f}",
                    "-i",
                    video_path,
                    "-frames:v",
                    "1",
                    "-vf",
                    (
                        f"scale={THUMBNAIL_W}:{THUMBNAIL_H}:"
                        f"force_original_aspect_ratio=decrease,"
                        f"pad={THUMBNAIL_W}:{THUMBNAIL_H}:(ow-iw)/2:(oh-ih)/2:black"
                    ),
                    "-y",
                    str(thumb_path),
                ]
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=creationflags,
                )
                if self._stop_event.is_set():
                    return

                if result.returncode == 0 and thumb_path.is_file():
                    self.signal_thumbnail_ready.emit(scene_no, str(thumb_path))
                else:
                    err = result.stderr.decode(errors="replace").strip()
                    self.signal_thumbnail_error.emit(
                        scene_no, err or f"ffmpeg exited with code {result.returncode}"
                    )
            except Exception as exc:
                self.signal_thumbnail_error.emit(scene_no, str(exc))


class BrowserController(CommonController):
    signal_thumbnail_ready = Signal(int, str)
    signal_terminal_output = Signal(str)
    signal_process_state_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.user_preferences = UserPreferences(tool="browser")
        self.task_name = "lr"
        self.view: BrowserWindow | None = None
        self.selected_scene_nos: list[int] = []

        self._thumb_worker: ThumbnailWorker | None = None
        self._process: QProcess | None = None
        self._current_action: str = ""

    def set_view(self, view: BrowserWindow) -> None:
        log.info("BrowserController: set view, connect signals")
        self.view = view

        self.view.widget_selection.signal_ep_p_changed[Selection].connect(
            self.k_ep_p_changed
        )
        self.view.widget_selection.signal_selected_scene_changed[dict].connect(
            self.event_selected_scene_changed
        )

        p = self.user_preferences.settings
        view.apply_user_preferences(p)

        self.view.refresh_available_selection(
            self.get_available_episode_and_parts()
        )

        self.current_selection = Selection(k_ep="", k_ch="")
        saved_ep = p["selection"].get("episode", "")
        k_ep = ep_key(saved_ep) if saved_ep not in ("", None) else "ep01"
        k_ch: str = p["selection"].get("k_ch", "")
        new_selection = Selection(
            k_ep=k_ep if k_ep not in ("", "ep") else "ep01",
            k_ch=k_ch if k_ch != "" else "g_debut",
        )
        self.k_ep_p_changed(new_selection)

    def k_ep_p_changed(self, selection: Selection) -> None:
        self._stop_thumbnail_worker()
        super().k_ep_p_changed(selection)

        if self.current_selection is None or not self.current_selection.k_ch:
            return

        ep_no = int(self.current_selection.k_ep[2:]) if self.current_selection.k_ep.startswith("ep") else ""
        self.user_preferences.save_selection_ep_ch(ep_no, self.current_selection.k_ch)

        self.selected_scene_nos = []
        self.signal_selection_modified.emit()
        self._start_thumbnail_worker()

    def _stop_thumbnail_worker(self) -> None:
        if self._thumb_worker is not None:
            self._thumb_worker.stop()
            self._thumb_worker.wait(2000)
            self._thumb_worker = None

    def _start_thumbnail_worker(self) -> None:
        if not self.current_selection or not self.current_selection.scenes:
            return

        worker = ThumbnailWorker(
            k_ep=self.current_selection.k_ep,
            k_ch=self.current_selection.k_ch,
            scenes=list(self.current_selection.scenes),
            cache_root=directories.cache.root,
            parent=self,
        )
        worker.signal_thumbnail_ready.connect(self._on_thumbnail_ready)
        worker.signal_thumbnail_error.connect(self._on_thumbnail_error)
        self._thumb_worker = worker
        worker.start()

    @Slot(int, str)
    def _on_thumbnail_ready(self, scene_no: int, path: str) -> None:
        if self.sender() is self._thumb_worker:
            self.signal_thumbnail_ready.emit(scene_no, path)

    @Slot(int, str)
    def _on_thumbnail_error(self, scene_no: int, message: str) -> None:
        if self.sender() is self._thumb_worker:
            log.warning(f"Thumbnail error for scene {scene_no:03d}: {message}")
            self.signal_terminal_output.emit(
                f"[thumbnail] Scene {scene_no:03d}: {message}\n"
            )

    def event_selected_scene_changed(self, selected: dict) -> None:
        self.selected_scene_nos = list(selected.get("scenes", []))
        if self.selected_scene_nos:
            self.current_scene_no = self.selected_scene_nos[0]

    def get_scene_video_files(
        self, k_ep: str, k_ch: str, scene_no: int
    ) -> list[tuple[str, list[tuple[str, str, str]]]]:
        """List video files matching {k_ep}_{k_ch}_{scene_no} grouped by TASK_NAMES.

        Returns a list of (task_name, [(filename, last_modified_str, full_path), ...]).
        """
        grouped: list[tuple[str, list[tuple[str, str, str]]]] = []
        if not k_ep or not k_ch or scene_no < 0:
            return grouped

        base_dirs: list[Path] = []
        ep_dir = directories.cache.root / k_ep
        if ep_dir.is_dir():
            base_dirs.append(ep_dir)
        if k_ch in ("g_debut", "g_fin"):
            ch_dir = directories.cache.root / k_ch
            if ch_dir.is_dir() and ch_dir not in base_dirs:
                base_dirs.append(ch_dir)

        pattern = re.compile(
            rf"^{re.escape(k_ep)}_{re.escape(k_ch)}_0*{scene_no}(?:_|\.|$)"
        )
        prefix_strip_re = re.compile(
            rf"^{re.escape(k_ep)}_{re.escape(k_ch)}_0*{scene_no}_+(?:[a-z][0-9]?_+)?"
        )

        for task_name in TASK_NAMES:
            task_files: list[tuple[str, str, str]] = []
            seen_paths: set[Path] = set()

            search_dirs: list[Path] = []
            for base_dir in base_dirs:
                d_task = base_dir / task_name
                if d_task.is_dir():
                    search_dirs.append(d_task)
                    d_ch = d_task / k_ch
                    if d_ch.is_dir():
                        search_dirs.append(d_ch)

            for sdir in search_dirs:
                try:
                    entries = sorted(sdir.iterdir(), key=lambda p: p.name.lower())
                except OSError:
                    continue
                for entry in entries:
                    if not entry.is_file():
                        continue
                    if entry.suffix.lower() not in VIDEO_EXTENSIONS:
                        continue
                    if entry in seen_paths:
                        continue
                    if not pattern.search(entry.name):
                        continue
                    seen_paths.add(entry)
                    try:
                        mtime = datetime.fromtimestamp(entry.stat().st_mtime)
                        mtime_str = mtime.strftime("%Y-%m-%d %H:%M:%S")
                    except OSError:
                        mtime_str = ""
                    display_name = prefix_strip_re.sub("", entry.name)
                    if not display_name or display_name.startswith("."):
                        display_name = entry.name
                    task_files.append((display_name, mtime_str, str(entry)))

            if task_files:
                grouped.append((task_name, task_files))

        return grouped

    def get_video_metadata(self, video_path: str) -> dict[str, str]:
        """Return VideoStream.metadata (dict[str, str]) for the given video file."""
        if not video_path or not Path(video_path).is_file():
            return {}
        try:
            media_info = extract_media_info_mco(Path(video_path))
            if (
                media_info is not None
                and media_info.video is not None
                and media_info.video.metadata
            ):
                return dict(media_info.video.metadata)
        except Exception as exc:
            log.warning(f"Failed to read metadata for {video_path}: {exc}")
        return {}

    def preview_modified(self, options: dict) -> None:
        pass

    def build_command(
        self, action: str, scene_nos: list[int], watermark: bool = False
    ) -> list[str]:
        script_name = ACTION_SCRIPTS.get(action)
        if not script_name:
            raise ValueError(f"Unknown action: {action}")
        if self.current_selection is None:
            raise RuntimeError("No episode/chapter selected")

        script_path = REPO_ROOT / script_name
        ep_no = int(self.current_selection.k_ep[2:])
        k_ch = self.current_selection.k_ch

        cmd = [
            sys.executable,
            "-u",
            str(script_path),
            "-ep",
            str(ep_no),
            "-ch",
            k_ch,
        ]
        if len(scene_nos) == 1:
            cmd.extend(["-s", str(scene_nos[0])])
        elif len(scene_nos) > 1:
            cmd.extend(["-smin", str(min(scene_nos)), "-smax", str(max(scene_nos))])
        if watermark:
            cmd.append("-w")
        return cmd

    def is_running(self) -> bool:
        return (
            self._process is not None
            and self._process.state() != QProcess.ProcessState.NotRunning
        )

    def run_action(
        self,
        action: str,
        scene_nos: list[int] | None = None,
        watermark: bool = False,
    ) -> None:
        if self.is_running():
            self.signal_terminal_output.emit(
                f"[browser] A task ({self._current_action}) is already running.\n"
            )
            return

        targets = list(scene_nos) if scene_nos is not None else list(self.selected_scene_nos)
        try:
            cmd = self.build_command(action, targets, watermark=watermark)
        except Exception as exc:
            self.signal_terminal_output.emit(f"[browser] Error: {exc}\n")
            return

        self._current_action = action
        self.signal_terminal_output.emit(f"\n$ {' '.join(cmd)}\n")

        process = QProcess(self)
        process.setWorkingDirectory(str(REPO_ROOT))
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(self._on_process_output)
        process.finished.connect(self._on_process_finished)
        process.errorOccurred.connect(self._on_process_error)
        self._process = process

        self.signal_process_state_changed.emit(True)
        process.start(cmd[0], cmd[1:])

    def cancel_action(self) -> None:
        if not self.is_running() or self._process is None:
            return

        self.signal_terminal_output.emit(
            f"\n[browser] Cancelling '{self._current_action}'...\n"
        )
        pid = int(self._process.processId())
        if os.name == "nt" and pid > 0:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            self._process.terminate()
            if not self._process.waitForFinished(1500):
                self._process.kill()

    @Slot()
    def _on_process_output(self) -> None:
        if self._process is None:
            return
        data = bytes(self._process.readAllStandardOutput()).decode(
            "utf-8", errors="replace"
        )
        cleaned = ANSI_ESCAPE_RE.sub("", data)
        if cleaned:
            self.signal_terminal_output.emit(cleaned)

    @Slot(int, QProcess.ExitStatus)
    def _on_process_finished(
        self, exit_code: int, exit_status: QProcess.ExitStatus
    ) -> None:
        status_label = (
            "finished"
            if exit_status == QProcess.ExitStatus.NormalExit
            else "terminated"
        )
        self.signal_terminal_output.emit(
            f"[browser] '{self._current_action}' {status_label} (exit code {exit_code}).\n"
        )
        self._current_action = ""
        self._process = None
        self.signal_process_state_changed.emit(False)

    @Slot(QProcess.ProcessError)
    def _on_process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.signal_terminal_output.emit(
                f"[browser] Failed to start '{self._current_action}'.\n"
            )
            self._current_action = ""
            self._process = None
            self.signal_process_state_changed.emit(False)

    def exit(self) -> None:
        self._stop_thumbnail_worker()
        self.cancel_action()
        super().exit()
