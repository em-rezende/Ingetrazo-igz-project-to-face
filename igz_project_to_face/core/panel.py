# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — side panel widget with progress bar and log area."""

from __future__ import annotations

from datetime import datetime
import importlib.util
import os

from PySide6.QtCore import QSettings, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_SETTINGS_PREFIX = "plugins/igz_project_to_face/panel"

LINETYPE_CHOICES: list[tuple[str, str]] = [
    ("Continuous", "continuous"),
    ("Dashed", "dashed"),
    ("Short dashed", "dashed_short"),
    ("Long dashed", "dashed_long"),
    ("Dotted", "dotted"),
    ("Dash-dot", "dashdot"),
    ("Dash-dot-dot", "dashdotdot"),
    ("Center", "center"),
    ("Phantom", "phantom"),
    ("Border", "border"),
]

DIRECTION_CHOICES: list[tuple[str, str]] = [
    ("Target face normal", "face_normal"),
    ("Global X axis", "axis_x"),
    ("Global Y axis", "axis_y"),
    ("Global Z axis", "axis_z"),
    ("Observer point", "observer_point"),
]

DEFAULT_DIALOG_CONFIG: dict = {
    "projection_style": "hidden",
    "projection_direction": "face_normal",
    "observer_x": 0.0,
    "observer_y": 0.0,
    "observer_z": 10.0,
    "create_group": True,
    "group_name": "Projected - Views",
    "flatten_xy": False,
    "create_contour_face": True,
    "contour_layer_name": "Projected - Contour",
    "layer_name": "Projected - Views",
    "linetype": "continuous",
    "color_hex": "#1E88E5",
    "separate_back_edges": True,
    "back_layer_name": "Projected - Hidden",
    "back_linetype": "dashed",
    "create_back_group": True,
    "back_group_name": "Projected - Hidden",
    "back_color_hex": "#607D8B",
}


def _load_tr():
    init_path = os.path.join(_HERE, "__init__.py")
    try:
        spec = importlib.util.spec_from_file_location("_igz_ptf_panel_init", init_path)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if callable(getattr(mod, "tr", None)):
                return mod.tr
    except Exception:
        pass
    return lambda text, **kwargs: text.format(**kwargs) if kwargs else text


tr = _load_tr()


class _CollapsibleSection(QWidget):
    def __init__(self, title: str, parent=None, expanded: bool = True):
        super().__init__(parent)
        self._expanded = expanded
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self._toggle = QToolButton(self)
        self._toggle.setCheckable(True)
        self._toggle.setChecked(expanded)
        self._toggle.setArrowType(Qt.DownArrow if expanded else Qt.RightArrow)
        self._toggle.setAutoRaise(True)
        self._toggle.setText(title)
        self._toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._toggle.setMinimumWidth(0)
        self._toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._toggle.clicked.connect(self._on_toggle)

        self._body = QWidget(self)
        self._body.setMinimumWidth(0)
        self._body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(4, 4, 4, 4)
        self._body_layout.setSpacing(6)
        self._body.setVisible(expanded)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._toggle)
        outer.addWidget(self._body)

    def _on_toggle(self, checked: bool):
        self._expanded = checked
        self._body.setVisible(checked)
        self._toggle.setArrowType(Qt.DownArrow if checked else Qt.RightArrow)
        self._body.updateGeometry()
        self.updateGeometry()

    def set_expanded(self, expanded: bool):
        expanded = bool(expanded)
        if self._toggle.isChecked() != expanded:
            self._toggle.blockSignals(True)
            self._toggle.setChecked(expanded)
            self._toggle.blockSignals(False)
        self._on_toggle(expanded)

    def body_layout(self) -> QVBoxLayout:
        return self._body_layout

    def is_expanded(self) -> bool:
        return self._expanded


class _WrappingCheckBox(QCheckBox):
    """QCheckBox that wraps text automatically without expanding panel width."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._raw_text = text
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self._update_wrapped_text()

    def setText(self, text: str) -> None:
        self._raw_text = text
        self._update_wrapped_text()
        self.updateGeometry()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_wrapped_text()

    def _avail_text_width(self) -> int:
        w = self.width()
        if w <= 24:
            parent = self.parentWidget()
            if parent is not None and parent.width() > 24:
                w = parent.width() - 16
            else:
                w = 220
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        ind_w = self.style().pixelMetric(QStyle.PM_IndicatorWidth, opt, self)
        sp_w = self.style().pixelMetric(QStyle.PM_CheckBoxLabelSpacing, opt, self)
        return max(60, w - ind_w - sp_w - 8)

    def _update_wrapped_text(self) -> None:
        if not self._raw_text:
            super().setText("")
            return
        max_w = self._avail_text_width()
        fm = QFontMetrics(self.font())
        lines: list[str] = []
        for paragraph in self._raw_text.splitlines():
            words = paragraph.split(" ")
            cur = ""
            for word in words:
                cand = f"{cur} {word}".strip() if cur else word
                if fm.horizontalAdvance(cand) <= max_w or not cur:
                    cur = cand
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
        super().setText("\n".join(lines))

    def minimumSizeHint(self) -> QSize:
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        ind_w = self.style().pixelMetric(QStyle.PM_IndicatorWidth, opt, self)
        sp_w = self.style().pixelMetric(QStyle.PM_CheckBoxLabelSpacing, opt, self)
        fm = QFontMetrics(self.font())
        h = max(fm.lineSpacing() * max(1, self.text().count("\n") + 1) + 6, 22)
        return QSize(ind_w + sp_w + 48, h)

    def sizeHint(self) -> QSize:
        return self.minimumSizeHint()


class _FlexibleButton(QPushButton):
    """QPushButton with compact minimum width for fluid resizing."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        fm = QFontMetrics(self.font())
        min_w = min(hint.width(), fm.horizontalAdvance(self.text()) + 20)
        return QSize(max(44, min_w), hint.height())


class _CompactDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(42, hint.height())


class _CompactComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(0)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(6)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(64, hint.height())


class _CompactLineEdit(QLineEdit):
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(64, hint.height())


class _ShrinkInnerWidget(QWidget):
    """Prevents inner content from forcing a wide minimum width on QScrollArea."""

    def minimumSizeHint(self) -> QSize:
        return QSize(60, 120)


def _make_coord_spin(parent, val: float) -> QDoubleSpinBox:
    sp = _CompactDoubleSpinBox(parent)
    sp.setRange(-100_000.0, 100_000.0)
    sp.setDecimals(3)
    sp.setSingleStep(0.5)
    sp.setValue(float(val))
    return sp


def _make_wrapped_label(text: str, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    lbl.setWordWrap(True)
    lbl.setMinimumWidth(0)
    lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    return lbl


class ProjectToFacePanel(QWidget):
    """Side panel for projecting groups/components onto a target face."""

    project_requested = Signal(dict)

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._window = parent
        self._settings = QSettings()

        cfg = dict(DEFAULT_DIALOG_CONFIG)
        self._color_hex = str(cfg.get("color_hex", "#1E88E5"))
        self._back_color_hex = str(cfg.get("back_color_hex", "#607D8B"))

        self.setObjectName("ProjectToFacePanel")
        self.setWindowTitle(tr("Project to Face"))
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

        self._build_ui(cfg)
        self._wire_signals()
        self._restore_state(cfg)

    def minimumSizeHint(self) -> QSize:
        return QSize(180, 260)

    def _build_ui(self, cfg: dict) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setMinimumWidth(0)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(scroll)

        inner = _ShrinkInnerWidget(scroll)
        inner.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        scroll.setWidget(inner)

        root = QVBoxLayout(inner)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- Projection Settings ---
        sec_main = _CollapsibleSection(tr("Projection Settings"), inner, expanded=True)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.combo_style = _CompactComboBox(sec_main)
        self.combo_style.addItem(tr("Wireframe"), "wireframe")
        self.combo_style.addItem(tr("Hidden from face"), "hidden")
        form.addRow(_make_wrapped_label(tr("Projection style:"), sec_main), self.combo_style)

        self.combo_direction = _CompactComboBox(sec_main)
        for label, d_val in DIRECTION_CHOICES:
            self.combo_direction.addItem(tr(label), d_val)
        form.addRow(
            _make_wrapped_label(tr("Projection direction:"), sec_main), self.combo_direction
        )

        self.obs_widget = QWidget(sec_main)
        self.obs_widget.setMinimumWidth(0)
        self.obs_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        obs_row = QHBoxLayout(self.obs_widget)
        obs_row.setContentsMargins(0, 0, 0, 0)
        obs_row.setSpacing(4)
        self.sp_obs_x = _make_coord_spin(self.obs_widget, cfg.get("observer_x", 0.0))
        self.sp_obs_y = _make_coord_spin(self.obs_widget, cfg.get("observer_y", 0.0))
        self.sp_obs_z = _make_coord_spin(self.obs_widget, cfg.get("observer_z", 10.0))
        obs_row.addWidget(QLabel("X:", self.obs_widget))
        obs_row.addWidget(self.sp_obs_x, 1)
        obs_row.addWidget(QLabel("Y:", self.obs_widget))
        obs_row.addWidget(self.sp_obs_y, 1)
        obs_row.addWidget(QLabel("Z:", self.obs_widget))
        obs_row.addWidget(self.sp_obs_z, 1)
        form.addRow(_make_wrapped_label(tr("Observer X, Y, Z:"), sec_main), self.obs_widget)

        self.chk_group = _WrappingCheckBox(
            tr("Create a group with projected lines"), sec_main
        )
        self.txt_group_name = _CompactLineEdit(
            str(cfg.get("group_name", tr("Projected - Views"))), sec_main
        )
        form.addRow(self.chk_group)
        form.addRow(_make_wrapped_label(tr("Group name:"), sec_main), self.txt_group_name)

        self.chk_flatten_xy = _WrappingCheckBox(
            tr("Flatten projected lines onto the XY plane"), sec_main
        )
        form.addRow(self.chk_flatten_xy)

        self.chk_contour_face = _WrappingCheckBox(
            tr("Create projected contour face"), sec_main
        )
        self.txt_contour_layer = _CompactLineEdit(
            str(cfg.get("contour_layer_name", tr("Projected - Contour"))), sec_main
        )
        form.addRow(self.chk_contour_face)
        form.addRow(
            _make_wrapped_label(tr("Contour face layer:"), sec_main), self.txt_contour_layer
        )

        self.txt_layer_name = _CompactLineEdit(
            str(cfg.get("layer_name", tr("Projected - Views"))), sec_main
        )
        form.addRow(_make_wrapped_label(tr("Main layer:"), sec_main), self.txt_layer_name)

        self.combo_linetype = _CompactComboBox(sec_main)
        for label, lt_val in LINETYPE_CHOICES:
            self.combo_linetype.addItem(tr(label), lt_val)
        form.addRow(_make_wrapped_label(tr("Line style:"), sec_main), self.combo_linetype)

        color_row = QHBoxLayout()
        color_row.setSpacing(6)
        self.lbl_color_preview = QLabel(sec_main)
        self.lbl_color_preview.setFixedSize(36, 22)
        self._paint_badge(self.lbl_color_preview, self._color_hex)

        self.btn_pick_color = _FlexibleButton(tr("Choose color..."), sec_main)
        color_row.addWidget(self.lbl_color_preview)
        color_row.addWidget(self.btn_pick_color, 1)
        form.addRow(_make_wrapped_label(tr("Main color:"), sec_main), color_row)

        sec_main.body_layout().addLayout(form)
        root.addWidget(sec_main)

        # --- Back Edges ---
        back_box = _CollapsibleSection(tr("Back Edges"), inner, expanded=True)
        back_form = QFormLayout()
        back_form.setLabelAlignment(Qt.AlignLeft)
        back_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        back_form.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.chk_separate_back = _WrappingCheckBox(
            tr("Separate hidden edges from the face view into a dedicated structure"),
            back_box,
        )
        back_form.addRow(self.chk_separate_back)

        self.txt_back_layer = _CompactLineEdit(
            str(cfg.get("back_layer_name", tr("Projected - Hidden"))), back_box
        )
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges layer:"), back_box), self.txt_back_layer
        )

        self.combo_back_linetype = _CompactComboBox(back_box)
        for label, lt_val in LINETYPE_CHOICES:
            self.combo_back_linetype.addItem(tr(label), lt_val)
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges line style:"), back_box),
            self.combo_back_linetype,
        )

        self.chk_back_group = _WrappingCheckBox(
            tr("Create a separate group for hidden edges"), back_box
        )
        self.txt_back_group = _CompactLineEdit(
            str(cfg.get("back_group_name", tr("Projected - Hidden"))), back_box
        )
        back_form.addRow(self.chk_back_group)
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges group:"), back_box), self.txt_back_group
        )

        back_color_row = QHBoxLayout()
        back_color_row.setSpacing(6)
        self.lbl_back_color_preview = QLabel(back_box)
        self.lbl_back_color_preview.setFixedSize(36, 22)
        self._paint_badge(self.lbl_back_color_preview, self._back_color_hex)

        self.btn_pick_back_color = _FlexibleButton(tr("Choose color..."), back_box)
        back_color_row.addWidget(self.lbl_back_color_preview)
        back_color_row.addWidget(self.btn_pick_back_color, 1)
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges color:"), back_box), back_color_row
        )

        back_box.body_layout().addLayout(back_form)
        root.addWidget(back_box)

        # --- Action buttons ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self.btn_project = _FlexibleButton(tr("Project"), inner)
        self.btn_project.setDefault(True)
        self.btn_reset = _FlexibleButton(tr("Reset"), inner)
        btn_row.addWidget(self.btn_project, 1)
        btn_row.addWidget(self.btn_reset, 1)
        root.addLayout(btn_row)

        # --- Progress & Log ---
        sec_log = _CollapsibleSection(tr("Progress & Log"), inner, expanded=False)

        self.progress_bar = QProgressBar(sec_log)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setMinimumWidth(0)
        self.progress_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        sec_log.body_layout().addWidget(self.progress_bar)

        self.txt_log = QPlainTextEdit(sec_log)
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumBlockCount(400)
        self.txt_log.setMinimumWidth(0)
        self.txt_log.setMinimumHeight(96)
        self.txt_log.setMaximumHeight(180)
        self.txt_log.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        sec_log.body_layout().addWidget(self.txt_log)

        clear_row = QHBoxLayout()
        clear_row.addStretch(1)
        self.btn_clear_log = _FlexibleButton(tr("Clear"), sec_log)
        clear_row.addWidget(self.btn_clear_log)
        sec_log.body_layout().addLayout(clear_row)

        root.addWidget(sec_log)
        root.addStretch(1)

        self.sec_main = sec_main
        self.sec_back = back_box
        self.sec_log = sec_log
        self._sections = {
            "main": sec_main,
            "back": back_box,
            "log": sec_log,
        }

    def log_message(self, message: str) -> None:
        if not message:
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        self.txt_log.appendPlainText(f"[{stamp}] {message}")
        cursor = self.txt_log.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.txt_log.setTextCursor(cursor)
        QApplication.processEvents()

    def set_progress(self, value: int, maximum: int = 100) -> None:
        if maximum <= 0:
            self.progress_bar.setRange(0, 0)
        else:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, maximum)
            else:
                self.progress_bar.setMaximum(maximum)
            self.progress_bar.setValue(max(0, min(int(value), maximum)))
        QApplication.processEvents()

    def reset_progress(self) -> None:
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

    def clear_log(self) -> None:
        self.txt_log.clear()
        self.reset_progress()

    @staticmethod
    def _paint_badge(label: QLabel, color_hex: str) -> None:
        label.setStyleSheet(
            f"background-color: {color_hex}; border: 1px solid #555; border-radius: 3px;"
        )

    def _sync_states(self) -> None:
        self.obs_widget.setEnabled(self.combo_direction.currentData() == "observer_point")
        self.txt_group_name.setEnabled(self.chk_group.isChecked())
        self.txt_contour_layer.setEnabled(self.chk_contour_face.isChecked())

        sep = self.chk_separate_back.isChecked()
        for w in (
            self.txt_back_layer,
            self.combo_back_linetype,
            self.chk_back_group,
            self.btn_pick_back_color,
        ):
            w.setEnabled(sep)
        self.txt_back_group.setEnabled(sep and self.chk_back_group.isChecked())

    def _on_pick_main_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._color_hex), self, tr("Select main projection color")
        )
        if chosen.isValid():
            self._color_hex = chosen.name()
            self._paint_badge(self.lbl_color_preview, self._color_hex)
            self._save_state()

    def _on_pick_back_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._back_color_hex), self, tr("Select hidden edges color")
        )
        if chosen.isValid():
            self._back_color_hex = chosen.name()
            self._paint_badge(self.lbl_back_color_preview, self._back_color_hex)
            self._save_state()

    def _on_reset(self) -> None:
        self._apply_config(DEFAULT_DIALOG_CONFIG)
        self._save_state()
        self.reset_progress()
        self.txt_log.clear()

    def _on_project_clicked(self) -> None:
        if hasattr(self, "sec_log") and not self.sec_log.is_expanded():
            self.sec_log.set_expanded(True)
        self._save_state()
        self.project_requested.emit(self.values())

    def _apply_config(self, cfg: dict) -> None:
        idx_style = self.combo_style.findData(cfg.get("projection_style", "hidden"))
        if idx_style >= 0:
            self.combo_style.setCurrentIndex(idx_style)

        idx_dir = self.combo_direction.findData(
            cfg.get("projection_direction", "face_normal")
        )
        if idx_dir >= 0:
            self.combo_direction.setCurrentIndex(idx_dir)

        self.sp_obs_x.setValue(float(cfg.get("observer_x", 0.0)))
        self.sp_obs_y.setValue(float(cfg.get("observer_y", 0.0)))
        self.sp_obs_z.setValue(float(cfg.get("observer_z", 10.0)))

        self.chk_group.setChecked(bool(cfg.get("create_group", True)))
        self.txt_group_name.setText(str(cfg.get("group_name", tr("Projected - Views"))))
        self.chk_flatten_xy.setChecked(bool(cfg.get("flatten_xy", False)))
        self.chk_contour_face.setChecked(bool(cfg.get("create_contour_face", True)))
        self.txt_contour_layer.setText(
            str(cfg.get("contour_layer_name", tr("Projected - Contour")))
        )
        self.txt_layer_name.setText(str(cfg.get("layer_name", tr("Projected - Views"))))

        idx_lt = self.combo_linetype.findData(cfg.get("linetype", "continuous"))
        if idx_lt >= 0:
            self.combo_linetype.setCurrentIndex(idx_lt)

        self._color_hex = str(cfg.get("color_hex", "#1E88E5"))
        self._paint_badge(self.lbl_color_preview, self._color_hex)

        self.chk_separate_back.setChecked(bool(cfg.get("separate_back_edges", True)))
        self.txt_back_layer.setText(str(cfg.get("back_layer_name", tr("Projected - Hidden"))))

        idx_blt = self.combo_back_linetype.findData(cfg.get("back_linetype", "dashed"))
        if idx_blt >= 0:
            self.combo_back_linetype.setCurrentIndex(idx_blt)

        self.chk_back_group.setChecked(bool(cfg.get("create_back_group", True)))
        self.txt_back_group.setText(str(cfg.get("back_group_name", tr("Projected - Hidden"))))

        self._back_color_hex = str(cfg.get("back_color_hex", "#607D8B"))
        self._paint_badge(self.lbl_back_color_preview, self._back_color_hex)

        self._sync_states()

    def _restore_state(self, cfg: dict) -> None:
        s = self._settings
        restored = dict(cfg)
        restored["projection_style"] = s.value(
            f"{_SETTINGS_PREFIX}/projection_style", restored["projection_style"], type=str
        )
        restored["projection_direction"] = s.value(
            f"{_SETTINGS_PREFIX}/projection_direction",
            restored["projection_direction"],
            type=str,
        )
        restored["observer_x"] = s.value(
            f"{_SETTINGS_PREFIX}/observer_x", restored["observer_x"], type=float
        )
        restored["observer_y"] = s.value(
            f"{_SETTINGS_PREFIX}/observer_y", restored["observer_y"], type=float
        )
        restored["observer_z"] = s.value(
            f"{_SETTINGS_PREFIX}/observer_z", restored["observer_z"], type=float
        )
        restored["create_group"] = s.value(
            f"{_SETTINGS_PREFIX}/create_group", restored["create_group"], type=bool
        )
        restored["group_name"] = s.value(
            f"{_SETTINGS_PREFIX}/group_name", restored["group_name"], type=str
        )
        restored["flatten_xy"] = s.value(
            f"{_SETTINGS_PREFIX}/flatten_xy", restored["flatten_xy"], type=bool
        )
        restored["create_contour_face"] = s.value(
            f"{_SETTINGS_PREFIX}/create_contour_face",
            restored["create_contour_face"],
            type=bool,
        )
        restored["contour_layer_name"] = s.value(
            f"{_SETTINGS_PREFIX}/contour_layer_name",
            restored["contour_layer_name"],
            type=str,
        )
        restored["layer_name"] = s.value(
            f"{_SETTINGS_PREFIX}/layer_name", restored["layer_name"], type=str
        )
        restored["linetype"] = s.value(
            f"{_SETTINGS_PREFIX}/linetype", restored["linetype"], type=str
        )
        restored["color_hex"] = s.value(
            f"{_SETTINGS_PREFIX}/color_hex", restored["color_hex"], type=str
        )
        restored["separate_back_edges"] = s.value(
            f"{_SETTINGS_PREFIX}/separate_back_edges",
            restored["separate_back_edges"],
            type=bool,
        )
        restored["back_layer_name"] = s.value(
            f"{_SETTINGS_PREFIX}/back_layer_name",
            restored["back_layer_name"],
            type=str,
        )
        restored["back_linetype"] = s.value(
            f"{_SETTINGS_PREFIX}/back_linetype", restored["back_linetype"], type=str
        )
        restored["create_back_group"] = s.value(
            f"{_SETTINGS_PREFIX}/create_back_group",
            restored["create_back_group"],
            type=bool,
        )
        restored["back_group_name"] = s.value(
            f"{_SETTINGS_PREFIX}/back_group_name",
            restored["back_group_name"],
            type=str,
        )
        restored["back_color_hex"] = s.value(
            f"{_SETTINGS_PREFIX}/back_color_hex", restored["back_color_hex"], type=str
        )
        self._apply_config(restored)

        for key, sec in getattr(self, "_sections", {}).items():
            default_exp = key != "log"
            exp = s.value(f"{_SETTINGS_PREFIX}/sec_{key}_expanded", default_exp, type=bool)
            sec.set_expanded(exp)

    def _save_state(self) -> None:
        s = self._settings
        v = self.values()
        for k, val in v.items():
            s.setValue(f"{_SETTINGS_PREFIX}/{k}", val)
        for key, sec in getattr(self, "_sections", {}).items():
            s.setValue(f"{_SETTINGS_PREFIX}/sec_{key}_expanded", sec.is_expanded())

    def _wire_signals(self) -> None:
        self.btn_project.clicked.connect(self._on_project_clicked)
        self.btn_reset.clicked.connect(self._on_reset)
        self.btn_clear_log.clicked.connect(self.clear_log)
        self.btn_pick_color.clicked.connect(self._on_pick_main_color)
        self.btn_pick_back_color.clicked.connect(self._on_pick_back_color)

        self.combo_direction.currentIndexChanged.connect(lambda _i: self._sync_states())
        self.chk_group.toggled.connect(lambda _c: self._sync_states())
        self.chk_contour_face.toggled.connect(lambda _c: self._sync_states())
        self.chk_separate_back.toggled.connect(lambda _c: self._sync_states())
        self.chk_back_group.toggled.connect(lambda _c: self._sync_states())

        for _key, sec in getattr(self, "_sections", {}).items():
            sec._toggle.clicked.connect(lambda _c=False: self._save_state())

        for w in (
            self.combo_style,
            self.combo_direction,
            self.sp_obs_x,
            self.sp_obs_y,
            self.sp_obs_z,
            self.chk_group,
            self.txt_group_name,
            self.chk_flatten_xy,
            self.chk_contour_face,
            self.txt_contour_layer,
            self.txt_layer_name,
            self.combo_linetype,
            self.chk_separate_back,
            self.txt_back_layer,
            self.combo_back_linetype,
            self.chk_back_group,
            self.txt_back_group,
        ):
            if isinstance(w, QLineEdit):
                w.textChanged.connect(lambda _t: self._save_state())
            elif isinstance(w, QComboBox):
                w.currentIndexChanged.connect(lambda _i: self._save_state())
            elif isinstance(w, QDoubleSpinBox):
                w.valueChanged.connect(lambda _v: self._save_state())
            elif isinstance(w, QCheckBox):
                w.toggled.connect(lambda _c: self._save_state())

    def values(self) -> dict:
        default_group = tr("Projected - Views")
        default_hidden = tr("Projected - Hidden")
        default_contour = tr("Projected - Contour")
        return {
            "projection_style": self.combo_style.currentData(),
            "projection_direction": self.combo_direction.currentData(),
            "observer_x": float(self.sp_obs_x.value()),
            "observer_y": float(self.sp_obs_y.value()),
            "observer_z": float(self.sp_obs_z.value()),
            "create_group": self.chk_group.isChecked(),
            "group_name": self.txt_group_name.text().strip() or default_group,
            "flatten_xy": self.chk_flatten_xy.isChecked(),
            "create_contour_face": self.chk_contour_face.isChecked(),
            "contour_layer_name": self.txt_contour_layer.text().strip() or default_contour,
            "layer_name": self.txt_layer_name.text().strip() or default_group,
            "linetype": self.combo_linetype.currentData() or "continuous",
            "color_hex": self._color_hex,
            "separate_back_edges": self.chk_separate_back.isChecked(),
            "back_layer_name": self.txt_back_layer.text().strip() or default_hidden,
            "back_linetype": self.combo_back_linetype.currentData() or "dashed",
            "create_back_group": self.chk_back_group.isChecked(),
            "back_group_name": self.txt_back_group.text().strip() or default_hidden,
            "back_color_hex": self._back_color_hex,
        }


def make_panel(app, window):
    """Return the QWidget content for `app.add_panel()`."""
    return ProjectToFacePanel(app, window)