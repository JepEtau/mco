from __future__ import annotations

import ctypes
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QUrl, Slot
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from logger import log

from .stylesheet import set_stylesheet
from .widget_selection import SelectionWidget

if TYPE_CHECKING:
    from tools.backend.browser_controller import BrowserController


THUMB_ICON_W = 144
THUMB_ICON_H = 108

HICAT_PYTHON = Path(r"A:\miniconda3\envs\m\python.exe")
HICAT_SCRIPT = Path(r"a:\VidVersus\vidversus.py")

TRACEBACK_FILE_RE = re.compile(r'(File ")([^"]+)("(?:\s*,\s*line\s+)(\d+))')


def _format_terminal_html(text: str) -> str:
    """Escape text for HTML and turn Python traceback File/line references into clickable links."""
    def _replace_match(match: re.Match[str]) -> str:
        prefix, file_path, middle, line_no = match.groups()
        normalized = file_path.replace("\\", "/")
        url = QUrl.fromLocalFile(normalized).toString()
        href = html.escape(f"{url}#L{line_no}", quote=True)
        display = html.escape(f'{prefix}{file_path}{middle}')
        return f'<a href="{href}" style="color: #6cb6ff; text-decoration: underline;">{display}</a>'

    result_parts: list[str] = []
    last_end = 0
    for m in TRACEBACK_FILE_RE.finditer(text):
        result_parts.append(html.escape(text[last_end:m.start()]))
        result_parts.append(_replace_match(m))
        last_end = m.end()
    result_parts.append(html.escape(text[last_end:]))

    joined = "".join(result_parts)
    joined = joined.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
    return joined


def _open_explorer_select_files(paths: list[Path]) -> None:
    """Open Windows Explorer and select one or more files located in the same folder."""
    if not paths:
        return
    if os.name != "nt":
        subprocess.Popen(["xdg-open", str(paths[0].parent)])
        return

    norm_paths = [Path(os.path.normpath(str(p))) for p in paths]
    if len(norm_paths) == 1:
        subprocess.Popen(["explorer", "/select,", str(norm_paths[0])])
        return

    # Use SHOpenFolderAndSelectItems to select multiple files in one Explorer window
    try:
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32

        shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
        shell32.ILCreateFromPathW.restype = ctypes.c_void_p
        shell32.ILFree.argtypes = [ctypes.c_void_p]
        shell32.SHOpenFolderAndSelectItems.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_ulong,
        ]
        shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long

        ole32.CoInitialize(None)
        folder_pidl = shell32.ILCreateFromPathW(str(norm_paths[0].parent))
        if not folder_pidl:
            subprocess.Popen(["explorer", str(norm_paths[0].parent)])
            return

        item_pidls: list[int] = []
        try:
            for p in norm_paths:
                pidl = shell32.ILCreateFromPathW(str(p))
                if pidl:
                    item_pidls.append(pidl)
            if item_pidls:
                arr = (ctypes.c_void_p * len(item_pidls))(*item_pidls)
                shell32.SHOpenFolderAndSelectItems(folder_pidl, len(item_pidls), arr, 0)
            else:
                subprocess.Popen(["explorer", str(norm_paths[0].parent)])
        finally:
            for pidl in item_pidls:
                shell32.ILFree(pidl)
            shell32.ILFree(folder_pidl)
    except Exception:
        subprocess.Popen(["explorer", str(norm_paths[0].parent)])


class BrowserWindow(QMainWindow):
    def __init__(self, controller: BrowserController) -> None:
        super().__init__()
        self.controller: BrowserController = controller
        self.widgets: dict[str, QWidget] = {}
        self.is_closing: bool = False
        self._syncing_selection: bool = False

        self.setWindowTitle("MCO Browser")
        set_stylesheet(self)

        # Placeholder icon while thumbnails are generated
        placeholder = QPixmap(THUMB_ICON_W, THUMB_ICON_H)
        placeholder.fill(QColor(45, 45, 48))
        self._placeholder_icon = QIcon(placeholder)

        # Central layout
        self.centralwidget = QWidget(self)
        root_layout = QHBoxLayout(self.centralwidget)
        root_layout.setContentsMargins(6, 6, 6, 6)

        self.main_splitter = QSplitter(Qt.Orientation.Horizontal, self.centralwidget)
        root_layout.addWidget(self.main_splitter)

        self._files_sort_col: int = 0
        self._files_sort_order: Qt.SortOrder = Qt.SortOrder.AscendingOrder

        # Leftmost panel (full height): vertical split between scene videos tree (top) and metadata table (bottom)
        self.files_panel = QSplitter(Qt.Orientation.Vertical, self.main_splitter)

        files_top = QWidget(self.files_panel)
        files_layout = QVBoxLayout(files_top)
        files_layout.setContentsMargins(0, 0, 0, 0)
        files_layout.setSpacing(2)

        files_header = QHBoxLayout()
        files_label = QLabel("Scene videos", files_top)
        files_label.setStyleSheet("QLabel { color: rgb(220, 220, 220); }")
        self.btn_compare_videos = QPushButton("Compare", files_top)
        self.btn_compare_videos.setFixedHeight(22)
        self.btn_compare_videos.setToolTip("Compare selected videos with hicat")
        self.btn_compare_videos.setStyleSheet("""
            QPushButton {
                color: rgb(220, 220, 220);
                border: 1px solid rgb(120, 120, 120);
                border-radius: 3px;
                padding: 1px 8px;
            }
            QPushButton:hover {
                border-color: rgb(200, 200, 200);
                background-color: rgb(55, 55, 58);
            }
        """)
        self.btn_compare_videos.clicked.connect(self._on_compare_videos_clicked)
        self.btn_refresh_scene_files = QPushButton(files_top)
        self.btn_refresh_scene_files.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
        )
        self.btn_refresh_scene_files.setIconSize(QSize(14, 14))
        self.btn_refresh_scene_files.setFixedSize(22, 22)
        self.btn_refresh_scene_files.setToolTip("Refresh video list")
        self.btn_refresh_scene_files.setStyleSheet("""
            QPushButton {
                color: rgb(220, 220, 220);
                border: 1px solid rgb(120, 120, 120);
                border-radius: 3px;
                padding: 1px;
            }
            QPushButton:hover {
                border-color: rgb(200, 200, 200);
                background-color: rgb(55, 55, 58);
            }
        """)
        self.btn_refresh_scene_files.clicked.connect(self._on_refresh_scene_files_clicked)
        files_header.addWidget(files_label)
        files_header.addStretch()
        files_header.addWidget(self.btn_compare_videos)
        files_header.addWidget(self.btn_refresh_scene_files)
        files_layout.addLayout(files_header)

        self.tree_scene_files = QTreeWidget(files_top)
        self.tree_scene_files.setColumnCount(2)
        self.tree_scene_files.setHeaderLabels(["Filename", "Last modified"])
        self.tree_scene_files.setRootIsDecorated(True)
        self.tree_scene_files.setIndentation(10)
        self.tree_scene_files.setUniformRowHeights(True)
        self.tree_scene_files.setAlternatingRowColors(False)
        self.tree_scene_files.setSortingEnabled(False)
        self.tree_scene_files.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree_scene_files.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        header = self.tree_scene_files.header()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setSortIndicator(self._files_sort_col, self._files_sort_order)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tree_scene_files.setColumnWidth(0, 240)
        self.tree_scene_files.setColumnWidth(1, 125)
        header.sectionClicked.connect(self._on_files_header_clicked)
        self.tree_scene_files.setStyleSheet("""
            QTreeWidget {
                background-color: rgb(30, 30, 30);
                color: rgb(220, 220, 220);
                border: 1px solid rgb(55, 55, 55);
            }
            QTreeWidget::item {
                padding-left: 0px;
                padding-right: 4px;
            }
            QTreeWidget::item:selected {
                background-color: rgb(51, 102, 204);
                color: white;
            }
            QHeaderView::section {
                background-color: rgb(42, 42, 44);
                color: rgb(210, 210, 210);
                border: 0px;
                border-bottom: 1px solid rgb(60, 60, 60);
                padding: 4px 4px;
            }
        """)
        self.tree_scene_files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_scene_files.customContextMenuRequested.connect(self._on_files_context_menu)
        self.tree_scene_files.itemDoubleClicked.connect(self._on_scene_file_double_clicked)
        self.tree_scene_files.currentItemChanged.connect(self._on_scene_file_selected)
        self.tree_scene_files.viewport().installEventFilter(self)
        files_layout.addWidget(self.tree_scene_files)

        # Bottom-left: video metadata table (Key / Value from denc VideoStream.metadata)
        metadata_container = QWidget(self.files_panel)
        metadata_layout = QVBoxLayout(metadata_container)
        metadata_layout.setContentsMargins(0, 0, 0, 0)
        metadata_layout.setSpacing(2)

        metadata_label = QLabel("Metadata", metadata_container)
        metadata_label.setStyleSheet("QLabel { color: rgb(220, 220, 220); }")
        metadata_layout.addWidget(metadata_label)

        self.table_metadata = QTableWidget(metadata_container)
        self.table_metadata.setColumnCount(2)
        self.table_metadata.setHorizontalHeaderLabels(["Key", "Value"])
        self.table_metadata.verticalHeader().setVisible(False)
        self.table_metadata.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_metadata.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_metadata.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_metadata.setShowGrid(False)
        meta_header = self.table_metadata.horizontalHeader()
        meta_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        meta_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        meta_header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.table_metadata.setStyleSheet("""
            QTableWidget {
                background-color: rgb(30, 30, 30);
                color: rgb(220, 220, 220);
                border: 1px solid rgb(55, 55, 55);
            }
            QTableWidget::item:selected {
                background-color: rgb(51, 102, 204);
                color: white;
            }
            QHeaderView::section {
                background-color: rgb(42, 42, 44);
                color: rgb(210, 210, 210);
                border: 0px;
                border-bottom: 1px solid rgb(60, 60, 60);
                padding: 4px 4px;
            }
        """)
        metadata_layout.addWidget(self.table_metadata)

        self.files_panel.addWidget(files_top)
        self.files_panel.addWidget(metadata_container)
        self.files_panel.setStretchFactor(0, 2)
        self.files_panel.setStretchFactor(1, 1)

        # Center side: vertical split between icon grid (top) and terminal (bottom)
        self.left_splitter = QSplitter(Qt.Orientation.Vertical, self.main_splitter)

        self.list_widget_scenes = QListWidget(self.left_splitter)
        self.list_widget_scenes.setViewMode(QListWidget.ViewMode.IconMode)
        self.list_widget_scenes.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list_widget_scenes.setMovement(QListWidget.Movement.Static)
        self.list_widget_scenes.setWrapping(True)
        self.list_widget_scenes.setUniformItemSizes(True)
        self.list_widget_scenes.setWordWrap(True)
        self.list_widget_scenes.setIconSize(QSize(THUMB_ICON_W, THUMB_ICON_H))
        self.list_widget_scenes.setGridSize(QSize(THUMB_ICON_W + 20, THUMB_ICON_H + 38))
        self.list_widget_scenes.setSpacing(6)
        self.list_widget_scenes.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.list_widget_scenes.setStyleSheet("""
            QListWidget {
                background-color: rgb(30, 30, 30);
                color: rgb(220, 220, 220);
                border: 1px solid rgb(55, 55, 55);
            }
            QListWidget::item {
                padding: 4px;
                border-radius: 4px;
            }
            QListWidget::item:selected {
                background-color: rgb(51, 102, 204);
                color: white;
            }
            QListWidget::item:hover:!selected {
                background-color: rgb(50, 50, 54);
            }
        """)
        self.left_splitter.addWidget(self.list_widget_scenes)

        # Terminal panel
        terminal_container = QWidget(self.left_splitter)
        terminal_layout = QVBoxLayout(terminal_container)
        terminal_layout.setContentsMargins(0, 0, 0, 0)
        terminal_layout.setSpacing(2)

        terminal_header = QHBoxLayout()
        terminal_label = QLabel("Terminal", terminal_container)
        self.btn_clear_terminal = QPushButton("Clear", terminal_container)
        self.btn_clear_terminal.setFixedWidth(64)
        terminal_header.addWidget(terminal_label)
        terminal_header.addStretch()
        terminal_header.addWidget(self.btn_clear_terminal)
        terminal_layout.addLayout(terminal_header)

        self.terminal = QTextBrowser(terminal_container)
        self.terminal.setReadOnly(True)
        self.terminal.setOpenLinks(False)
        self.terminal.setOpenExternalLinks(False)
        self.terminal.setFont(QFont("Consolas", 9))
        self.terminal.setStyleSheet("""
            QTextBrowser {
                background-color: rgb(20, 20, 20);
                color: rgb(212, 212, 212);
                border: 1px solid rgb(55, 55, 55);
            }
        """)
        self.terminal.anchorClicked.connect(self._on_terminal_link_clicked)
        terminal_layout.addWidget(self.terminal)
        self.left_splitter.addWidget(terminal_container)
        self.left_splitter.setStretchFactor(0, 3)
        self.left_splitter.setStretchFactor(1, 1)

        # Right side: Action buttons (top) + SelectionWidget (bottom)
        self.right_panel = QWidget(self.main_splitter)
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        # Action buttons panel (top)
        self.group_actions = QGroupBox("Actions", self.right_panel)
        self.group_actions.setStyleSheet("""
            QGroupBox {
                color: rgb(220, 220, 220);
            }
            QGroupBox::title {
                color: rgb(220, 220, 220);
            }
        """)
        actions_layout = QVBoxLayout(self.group_actions)
        actions_layout.setSpacing(6)

        self.btn_extract = QPushButton("Extract", self.group_actions)
        self.btn_upscale = QPushButton("Upscale", self.group_actions)
        self.btn_hr = QPushButton("HR", self.group_actions)
        self.btn_stabilize = QPushButton("Stabilize", self.group_actions)
        self.btn_dust_cleaner = QPushButton("Dust Cleaner", self.group_actions)
        self.btn_cancel = QPushButton("Cancel", self.group_actions)
        self.btn_cancel.setEnabled(False)

        self._action_buttons: list[QPushButton] = [
            self.btn_extract,
            self.btn_upscale,
            self.btn_hr,
            self.btn_stabilize,
            self.btn_dust_cleaner,
        ]

        action_btn_style = """
            QPushButton {
                color: rgb(210, 210, 210);
                border: 1px solid rgb(150, 150, 150);
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:hover {
                border-color: rgb(200, 200, 200);
                background-color: rgb(55, 55, 58);
            }
            QPushButton:disabled {
                color: rgb(120, 120, 120);
                border: 1px solid rgb(80, 80, 80);
            }
        """
        for btn in self._action_buttons:
            btn.setStyleSheet(action_btn_style)
            actions_layout.addWidget(btn)

        self.checkbox_watermark = QCheckBox("Watermark", self.group_actions)
        self.checkbox_watermark.setStyleSheet("QCheckBox { color: rgb(210, 210, 210); }")
        actions_layout.addWidget(self.checkbox_watermark)

        self.btn_cancel.setStyleSheet("""
            QPushButton {
                color: rgb(210, 210, 210);
                border: 1px solid rgb(150, 150, 150);
                border-radius: 3px;
                padding: 5px 10px;
            }
            QPushButton:enabled {
                background-color: rgb(160, 50, 50);
                color: rgb(235, 235, 235);
                border: 1px solid rgb(210, 130, 130);
            }
            QPushButton:enabled:hover {
                background-color: rgb(180, 60, 60);
                border-color: rgb(235, 160, 160);
            }
            QPushButton:disabled {
                color: rgb(120, 120, 120);
                border: 1px solid rgb(80, 80, 80);
            }
        """)
        actions_layout.addWidget(self.btn_cancel)
        right_layout.addWidget(self.group_actions)

        self.widget_selection = SelectionWidget(
            self, controller, app_type="browser"
        )
        self.widgets["selection"] = self.widget_selection
        right_layout.addWidget(self.widget_selection, stretch=1)

        self.main_splitter.addWidget(self.files_panel)
        self.main_splitter.addWidget(self.left_splitter)
        self.main_splitter.addWidget(self.right_panel)
        self.main_splitter.setStretchFactor(0, 2)
        self.main_splitter.setStretchFactor(1, 4)
        self.main_splitter.setStretchFactor(2, 0)

        self.setCentralWidget(self.centralwidget)

        # Wire signals
        self.btn_clear_terminal.clicked.connect(self.terminal.clear)
        self.btn_extract.clicked.connect(lambda: self._run_action("extract"))
        self.btn_upscale.clicked.connect(lambda: self._run_action("upscale"))
        self.btn_hr.clicked.connect(lambda: self._run_action("hr"))
        self.btn_stabilize.clicked.connect(lambda: self._run_action("stabilize"))
        self.btn_dust_cleaner.clicked.connect(lambda: self._run_action("dust_cleaner"))
        self.btn_cancel.clicked.connect(self.controller.cancel_action)

        self.controller.signal_selection_modified.connect(self._populate_icons)
        self.controller.signal_thumbnail_ready.connect(self._on_thumbnail_ready)
        self.controller.signal_terminal_output.connect(self._append_terminal)
        self.controller.signal_process_state_changed.connect(
            self._on_process_state_changed
        )

        self.widget_selection.signal_selected_scene_changed.connect(
            self._on_table_selection_changed
        )
        self.list_widget_scenes.itemSelectionChanged.connect(
            self._on_icon_selection_changed
        )

    def _run_action(self, action: str) -> None:
        selected_scenes = self._selected_scene_nos_from_icons()
        self.controller.run_action(
            action,
            selected_scenes,
            watermark=self.checkbox_watermark.isChecked(),
        )

    def _selected_scene_nos_from_icons(self) -> list[int]:
        return sorted(
            int(item.data(Qt.ItemDataRole.UserRole))
            for item in self.list_widget_scenes.selectedItems()
        )

    @Slot()
    def _populate_icons(self) -> None:
        selection = self.controller.selection()
        scenes = selection.scenes if selection else []

        self._syncing_selection = True
        self.list_widget_scenes.clear()
        for scene_no, scene in enumerate(scenes):
            src_scene = scene["src"].primary_scene()
            k_ed, k_ep, _, _ = src_scene["k_ed_ep_ch_no"]
            frame_count = scene["src"].frame_count()
            label = f"{scene_no:03d}  ({k_ed}:{k_ep} | {frame_count}f)"
            item = QListWidgetItem(self._placeholder_icon, label)
            item.setData(Qt.ItemDataRole.UserRole, scene_no)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_widget_scenes.addItem(item)
        self._syncing_selection = False

        # Sync thumbnail selection and scene video files from SelectionWidget
        # (SelectionWidget populates and selects the initial row before _populate_icons runs)
        table = self.widget_selection.tableWidget_scenes
        selected_rows = sorted({idx.row() for idx in table.selectedIndexes()})
        if selected_rows:
            self._syncing_selection = True
            self.list_widget_scenes.clearSelection()
            for row in selected_rows:
                item = self.list_widget_scenes.item(row)
                if item is not None:
                    item.setSelected(True)
            first_item = self.list_widget_scenes.item(selected_rows[0])
            if first_item is not None:
                self.list_widget_scenes.setCurrentItem(first_item)
                self.list_widget_scenes.scrollToItem(first_item)
            self._syncing_selection = False
            self._refresh_scene_files(selected_rows[0])
        else:
            self._refresh_scene_files(-1)

    @Slot(int, str)
    def _on_thumbnail_ready(self, scene_no: int, path: str) -> None:
        if 0 <= scene_no < self.list_widget_scenes.count():
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    THUMB_ICON_W,
                    THUMB_ICON_H,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                item = self.list_widget_scenes.item(scene_no)
                if item is not None:
                    item.setIcon(QIcon(scaled))

    @Slot(dict)
    def _on_table_selection_changed(self, selected: dict) -> None:
        if self._syncing_selection:
            return
        scene_nos = set(selected.get("scenes", []))
        self._syncing_selection = True
        self.list_widget_scenes.clearSelection()
        for scene_no in scene_nos:
            item = self.list_widget_scenes.item(scene_no)
            if item is not None:
                item.setSelected(True)
        if scene_nos:
            first_item = self.list_widget_scenes.item(min(scene_nos))
            if first_item is not None:
                self.list_widget_scenes.setCurrentItem(first_item)
                self.list_widget_scenes.scrollToItem(first_item)
        self._syncing_selection = False
        self._refresh_scene_files(min(scene_nos) if scene_nos else -1)

    @Slot()
    def _on_icon_selection_changed(self) -> None:
        if self._syncing_selection:
            return
        scene_nos = self._selected_scene_nos_from_icons()
        if not scene_nos:
            return

        self._syncing_selection = True
        table = self.widget_selection.tableWidget_scenes
        table.clearSelection()
        for scene_no in scene_nos:
            table.selectRow(scene_no)
        self._syncing_selection = False

        selection = self.controller.selection()
        if selection is not None:
            self.controller.event_selected_scene_changed(
                {
                    "k_ep": selection.k_ep,
                    "k_ch": selection.k_ch,
                    "scenes": scene_nos,
                }
            )
        self._refresh_scene_files(min(scene_nos))

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if (
            obj is self.tree_scene_files.viewport()
            and event.type() == QEvent.Type.Resize
        ):
            self._fit_filename_column()
        return super().eventFilter(obj, event)

    def _fit_filename_column(self) -> None:
        vp_w = self.tree_scene_files.viewport().width()
        col1_w = self.tree_scene_files.columnWidth(1)
        new_col0_w = max(60, vp_w - col1_w)
        if new_col0_w != self.tree_scene_files.columnWidth(0):
            self.tree_scene_files.setColumnWidth(0, new_col0_w)

    @Slot()
    def _on_compare_videos_clicked(self) -> None:
        selected_paths = [
            it.data(0, Qt.ItemDataRole.UserRole)
            for it in self.tree_scene_files.selectedItems()
            if it.parent() is not None and it.data(0, Qt.ItemDataRole.UserRole)
        ]
        if not selected_paths:
            self._append_terminal("[browser] Select one or more video files to compare.\n")
            return
        if not HICAT_PYTHON.is_file():
            self._append_terminal(f"[browser] Python interpreter not found: {HICAT_PYTHON}\n")
            return
        if not HICAT_SCRIPT.is_file():
            self._append_terminal(f"[browser] Script not found: {HICAT_SCRIPT}\n")
            return

        cmd = [str(HICAT_PYTHON), str(HICAT_SCRIPT), *selected_paths]
        self._append_terminal(f"\n$ {' '.join(cmd)}\n")
        try:
            subprocess.Popen(cmd, cwd=str(HICAT_SCRIPT.parent))
        except OSError as exc:
            self._append_terminal(f"[browser] Failed to launch hicat: {exc}\n")

    @Slot()
    def _on_refresh_scene_files_clicked(self) -> None:
        scene_nos = self._selected_scene_nos_from_icons()
        if scene_nos:
            self._refresh_scene_files(min(scene_nos))
            return
        table = self.widget_selection.tableWidget_scenes
        rows = sorted({idx.row() for idx in table.selectedIndexes()})
        self._refresh_scene_files(rows[0] if rows else -1)

    def _refresh_scene_files(self, scene_no: int) -> None:
        self.tree_scene_files.clear()
        self.table_metadata.setRowCount(0)

        selection = self.controller.selection()
        if selection is None or scene_no < 0:
            return

        grouped = self.controller.get_scene_video_files(
            selection.k_ep, selection.k_ch, scene_no
        )
        task_font = QFont()
        task_font.setBold(True)

        for task_name, files in grouped:
            task_item = QTreeWidgetItem(self.tree_scene_files, [f"{task_name} ({len(files)})", ""])
            task_item.setFont(0, task_font)
            task_item.setForeground(0, QColor(200, 200, 200))

            for filename, mtime_str, full_path in files:
                child = QTreeWidgetItem(task_item, [filename, mtime_str])
                child.setData(0, Qt.ItemDataRole.UserRole, full_path)
                child.setToolTip(0, full_path)
                child.setToolTip(1, full_path)

            task_item.setExpanded(True)

        self._apply_files_sort()

    def _apply_files_sort(self) -> None:
        """Sort children inside each top-level task item independently."""
        col = self._files_sort_col
        order = self._files_sort_order
        for i in range(self.tree_scene_files.topLevelItemCount()):
            task_item = self.tree_scene_files.topLevelItem(i)
            if task_item is not None:
                task_item.sortChildren(col, order)

    @Slot(int)
    def _on_files_header_clicked(self, col: int) -> None:
        if col == self._files_sort_col:
            self._files_sort_order = (
                Qt.SortOrder.DescendingOrder
                if self._files_sort_order == Qt.SortOrder.AscendingOrder
                else Qt.SortOrder.AscendingOrder
            )
        else:
            self._files_sort_col = col
            self._files_sort_order = (
                Qt.SortOrder.DescendingOrder
                if col == 1
                else Qt.SortOrder.AscendingOrder
            )
        self.tree_scene_files.header().setSortIndicator(
            self._files_sort_col, self._files_sort_order
        )
        self._apply_files_sort()

    @Slot(QTreeWidgetItem, QTreeWidgetItem)
    def _on_scene_file_selected(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        self.table_metadata.setRowCount(0)
        if current is None or current.parent() is None:
            return
        full_path = current.data(0, Qt.ItemDataRole.UserRole)
        if not full_path:
            return
        metadata = self.controller.get_video_metadata(full_path)
        if not metadata:
            return
        self.table_metadata.setRowCount(len(metadata))
        for row, (key, value) in enumerate(sorted(metadata.items())):
            key_item = QTableWidgetItem(str(key))
            val_item = QTableWidgetItem(str(value))
            val_item.setToolTip(str(value))
            self.table_metadata.setItem(row, 0, key_item)
            self.table_metadata.setItem(row, 1, val_item)

    @Slot(object)
    def _on_files_context_menu(self, pos) -> None:
        clicked_item = self.tree_scene_files.itemAt(pos)
        if clicked_item is None:
            return

        # If right-clicking a file, consider all selected files (or just the clicked one)
        if clicked_item.parent() is not None:
            selected_file_items = [
                it for it in self.tree_scene_files.selectedItems()
                if it.parent() is not None
            ]
            if clicked_item not in selected_file_items:
                selected_file_items = [clicked_item]

            paths = [
                Path(it.data(0, Qt.ItemDataRole.UserRole))
                for it in selected_file_items
                if it.data(0, Qt.ItemDataRole.UserRole)
            ]
            if not paths:
                return

            # Group selected files by parent folder and open one Explorer window per folder
            groups_by_folder: dict[Path, list[Path]] = {}
            for p in paths:
                key = p.parent.resolve()
                groups_by_folder.setdefault(key, []).append(p)

            menu = QMenu(self)
            if len(paths) == 1:
                open_label = "Open in Explorer"
                delete_label = "Delete"
            elif len(groups_by_folder) == 1:
                open_label = f"Open in Explorer ({len(paths)} files)"
                delete_label = f"Delete ({len(paths)} files)"
            else:
                open_label = (
                    f"Open in Explorer "
                    f"({len(paths)} files, {len(groups_by_folder)} folders)"
                )
                delete_label = f"Delete ({len(paths)} files)"

            action_open = menu.addAction(open_label)
            menu.addSeparator()
            action_delete = menu.addAction(delete_label)

            chosen = menu.exec(self.tree_scene_files.viewport().mapToGlobal(pos))
            if chosen is action_open:
                for folder_paths in groups_by_folder.values():
                    _open_explorer_select_files(folder_paths)
            elif chosen is action_delete:
                self._delete_scene_files(paths)
            return

        # Right-clicking a task node opens its folder
        if clicked_item.childCount() > 0:
            first_child_path = clicked_item.child(0).data(0, Qt.ItemDataRole.UserRole)
            if not first_child_path:
                return
            folder = str(Path(first_child_path).parent)
            menu = QMenu(self)
            action_open = menu.addAction("Open in Explorer")
            chosen = menu.exec(self.tree_scene_files.viewport().mapToGlobal(pos))
            if chosen is action_open:
                if os.name == "nt":
                    subprocess.Popen(["explorer", os.path.normpath(folder)])
                else:
                    subprocess.Popen(["xdg-open", folder])

    def _delete_scene_files(self, paths: list[Path]) -> None:
        if len(paths) == 1:
            message = f"Delete this file?\n\n{paths[0].name}"
        else:
            preview = "\n".join(p.name for p in paths[:10])
            if len(paths) > 10:
                preview += f"\n... ({len(paths) - 10} more)"
            message = f"Delete these {len(paths)} files?\n\n{preview}"

        reply = QMessageBox.question(
            self,
            "Delete files",
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        deleted = 0
        for p in paths:
            try:
                p.unlink()
                deleted += 1
            except OSError as exc:
                self._append_terminal(f"[browser] Failed to delete '{p}': {exc}\n")

        if deleted > 0:
            self._append_terminal(
                f"[browser] Deleted {deleted} file{'s' if deleted > 1 else ''}.\n"
            )
            self._on_refresh_scene_files_clicked()

    @Slot(QTreeWidgetItem, int)
    def _on_scene_file_double_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        if item is None or item.parent() is None:
            return
        full_path = item.data(0, Qt.ItemDataRole.UserRole)
        if not full_path:
            return
        if os.name == "nt":
            os.startfile(full_path)
        else:
            subprocess.Popen(["xdg-open", full_path])

    @Slot(str)
    def _append_terminal(self, text: str) -> None:
        cursor = self.terminal.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertHtml(_format_terminal_html(text))
        self.terminal.setTextCursor(cursor)
        self.terminal.ensureCursorVisible()

    @Slot(QUrl)
    def _on_terminal_link_clicked(self, url: QUrl) -> None:
        file_path = url.toLocalFile()
        fragment = url.fragment()
        line_no = ""
        if fragment.startswith("L") and fragment[1:].isdigit():
            line_no = fragment[1:]
        if not file_path:
            return

        code_exe = shutil.which("code")
        if code_exe:
            target = f"{file_path}:{line_no}" if line_no else file_path
            subprocess.Popen(
                [code_exe, "-g", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif os.name == "nt":
            os.startfile(file_path)
        else:
            subprocess.Popen(["xdg-open", file_path])

    @Slot(bool)
    def _on_process_state_changed(self, running: bool) -> None:
        for btn in self._action_buttons:
            btn.setEnabled(not running)
        self.btn_cancel.setEnabled(running)

    def refresh_available_selection(self, selection: dict) -> None:
        self.widget_selection.refresh_available_selection(selection)

    def apply_user_preferences(self, user_preferences: dict) -> None:
        w = user_preferences.get("window", {})
        maximized = w.get("maximized", not w.get("has_saved_geometry", False))
        if maximized:
            self.showMaximized()
        else:
            avail = QApplication.primaryScreen().availableGeometry()
            try:
                x, y, width, height = w["geometry"]
                width = min(width, avail.width())
                height = min(height, avail.height())
                x = max(avail.x(), min(x, avail.x() + avail.width() - width))
                y = max(avail.y(), min(y, avail.y() + avail.height() - height))
                self.setGeometry(x, y, width, height)
            except Exception:
                self.showMaximized()
        self.widget_selection.apply_user_preferences(user_preferences)

        fp = user_preferences.get("files_panel", {})
        if "col0_width" in fp:
            self.tree_scene_files.setColumnWidth(0, max(60, int(fp["col0_width"])))
        if "col1_width" in fp:
            self.tree_scene_files.setColumnWidth(1, max(60, int(fp["col1_width"])))
        if "sort_col" in fp:
            self._files_sort_col = int(fp["sort_col"])
        if "sort_order" in fp:
            self._files_sort_order = (
                Qt.SortOrder.DescendingOrder
                if int(fp["sort_order"]) == 1
                else Qt.SortOrder.AscendingOrder
            )
        self.tree_scene_files.header().setSortIndicator(
            self._files_sort_col, self._files_sort_order
        )
        if "splitter_sizes" in fp and len(fp["splitter_sizes"]) == self.main_splitter.count():
            self.main_splitter.setSizes([int(x) for x in fp["splitter_sizes"]])

    def get_user_preferences(self) -> dict:
        geom = self.normalGeometry() if self.isMaximized() else self.geometry()
        preferences = {
            "window": {
                "screen": 0,
                "geometry": geom.getRect(),
                "maximized": self.isMaximized(),
            },
            "files_panel": {
                "col0_width": self.tree_scene_files.columnWidth(0),
                "col1_width": self.tree_scene_files.columnWidth(1),
                "sort_col": self._files_sort_col,
                "sort_order": (
                    1 if self._files_sort_order == Qt.SortOrder.DescendingOrder else 0
                ),
                "splitter_sizes": self.main_splitter.sizes(),
            },
        }
        for name, widget in self.widgets.items():
            preferences.update({name: widget.get_user_preferences()})
        return preferences

    def set_focus(self) -> None:
        self.setFocus()

    def closeEvent(self, event) -> None:
        if not self.is_closing:
            self.is_closing = True
            log.info("BrowserWindow: closing")
            self.controller.exit()
        event.accept()
