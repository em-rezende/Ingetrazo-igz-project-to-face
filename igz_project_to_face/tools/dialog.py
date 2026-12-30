# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — configuration dialog."""

import importlib.util
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
    QWidget,
)

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_DIR = os.path.dirname(_TOOLS_DIR)
_CORE_INIT = os.path.join(_PLUGIN_DIR, "core", "__init__.py")


def _load_tr():
    try:
        spec = importlib.util.spec_from_file_location("_igz_ptf_dialog_core_init", _CORE_INIT)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if callable(getattr(mod, "tr", None)):
                return mod.tr
    except Exception:
        pass
    return lambda text, **kwargs: text.format(**kwargs) if kwargs else text


tr = _load_tr()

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


class _WrappingCheckBox(QCheckBox):
    """QCheckBox with automatic line wrapping for dialogs."""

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
                w = parent.width() - 24
            else:
                w = 340
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        ind_w = self.style().pixelMetric(QStyle.PM_IndicatorWidth, opt, self)
        sp_w = self.style().pixelMetric(QStyle.PM_CheckBoxLabelSpacing, opt, self)
        return max(80, w - ind_w - sp_w - 8)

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
        return QSize(ind_w + sp_w + 60, h)

    def sizeHint(self) -> QSize:
        return self.minimumSizeHint()


def _make_wrapped_label(text: str, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    lbl.setWordWrap(True)
    lbl.setMinimumWidth(0)
    lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    return lbl


def _make_coord_spin(parent, val: float) -> QDoubleSpinBox:
    sp = QDoubleSpinBox(parent)
    sp.setRange(-100_000.0, 100_000.0)
    sp.setDecimals(3)
    sp.setSingleStep(0.5)
    sp.setValue(float(val))
    sp.setMinimumWidth(0)
    return sp


class ProjectToFaceDialog(QDialog):
    """Settings for projection style, direction, contour face, back edges, grouping, and XY flatten."""

    def __init__(self, parent=None, defaults: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle(tr("Project to Face"))
        self.setMinimumWidth(420)
        self.setMaximumWidth(640)

        cfg = dict(DEFAULT_DIALOG_CONFIG)
        if isinstance(defaults, dict):
            cfg.update(defaults)

        self._color_hex = cfg.get("color_hex", DEFAULT_DIALOG_CONFIG["color_hex"])
        self._back_color_hex = cfg.get(
            "back_color_hex", DEFAULT_DIALOG_CONFIG["back_color_hex"]
        )

        root_layout = QVBoxLayout(self)

        # --- Main settings ---
        main_form = QFormLayout()
        main_form.setLabelAlignment(Qt.AlignLeft)
        main_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        main_form.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.combo_style = QComboBox(self)
        self.combo_style.addItem(tr("Wireframe"), "wireframe")
        self.combo_style.addItem(tr("Hidden from face"), "hidden")
        idx_style = self.combo_style.findData(cfg.get("projection_style", "hidden"))
        if idx_style >= 0:
            self.combo_style.setCurrentIndex(idx_style)
        main_form.addRow(_make_wrapped_label(tr("Projection style:"), self), self.combo_style)

        self.combo_direction = QComboBox(self)
        for label, d_val in DIRECTION_CHOICES:
            self.combo_direction.addItem(tr(label), d_val)
        idx_dir = self.combo_direction.findData(
            cfg.get("projection_direction", "face_normal")
        )
        if idx_dir >= 0:
            self.combo_direction.setCurrentIndex(idx_dir)
        main_form.addRow(
            _make_wrapped_label(tr("Projection direction:"), self), self.combo_direction
        )

        obs_widget = QWidget(self)
        obs_row = QHBoxLayout(obs_widget)
        obs_row.setContentsMargins(0, 0, 0, 0)
        obs_row.setSpacing(4)
        self.sp_obs_x = _make_coord_spin(obs_widget, cfg.get("observer_x", 0.0))
        self.sp_obs_y = _make_coord_spin(obs_widget, cfg.get("observer_y", 0.0))
        self.sp_obs_z = _make_coord_spin(obs_widget, cfg.get("observer_z", 10.0))
        obs_row.addWidget(QLabel("X:", obs_widget))
        obs_row.addWidget(self.sp_obs_x, 1)
        obs_row.addWidget(QLabel("Y:", obs_widget))
        obs_row.addWidget(self.sp_obs_y, 1)
        obs_row.addWidget(QLabel("Z:", obs_widget))
        obs_row.addWidget(self.sp_obs_z, 1)
        main_form.addRow(_make_wrapped_label(tr("Observer X, Y, Z:"), self), obs_widget)

        def _sync_observer_enabled() -> None:
            obs_widget.setEnabled(self.combo_direction.currentData() == "observer_point")

        _sync_observer_enabled()
        self.combo_direction.currentIndexChanged.connect(lambda _i: _sync_observer_enabled())

        self.chk_group = _WrappingCheckBox(
            tr("Create a group with projected lines"), self
        )
        self.chk_group.setChecked(bool(cfg.get("create_group", True)))
        self.txt_group_name = QLineEdit(self)
        self.txt_group_name.setText(str(cfg.get("group_name", tr("Projected - Views"))))
        self.txt_group_name.setEnabled(self.chk_group.isChecked())
        self.chk_group.toggled.connect(self.txt_group_name.setEnabled)
        main_form.addRow(self.chk_group)
        main_form.addRow(_make_wrapped_label(tr("Group name:"), self), self.txt_group_name)

        self.chk_flatten_xy = _WrappingCheckBox(
            tr("Flatten projected lines onto the XY plane"), self
        )
        self.chk_flatten_xy.setChecked(bool(cfg.get("flatten_xy", False)))
        main_form.addRow(self.chk_flatten_xy)

        self.chk_contour_face = _WrappingCheckBox(
            tr("Create projected contour face"), self
        )
        self.chk_contour_face.setChecked(bool(cfg.get("create_contour_face", True)))
        self.txt_contour_layer = QLineEdit(self)
        self.txt_contour_layer.setText(
            str(cfg.get("contour_layer_name", tr("Projected - Contour")))
        )
        self.txt_contour_layer.setEnabled(self.chk_contour_face.isChecked())
        self.chk_contour_face.toggled.connect(self.txt_contour_layer.setEnabled)
        main_form.addRow(self.chk_contour_face)
        main_form.addRow(
            _make_wrapped_label(tr("Contour face layer:"), self), self.txt_contour_layer
        )

        self.txt_layer_name = QLineEdit(self)
        self.txt_layer_name.setText(str(cfg.get("layer_name", tr("Projected - Views"))))
        main_form.addRow(_make_wrapped_label(tr("Main layer:"), self), self.txt_layer_name)

        self.combo_linetype = QComboBox(self)
        for label, lt_val in LINETYPE_CHOICES:
            self.combo_linetype.addItem(tr(label), lt_val)
        idx_lt = self.combo_linetype.findData(cfg.get("linetype", "continuous"))
        if idx_lt >= 0:
            self.combo_linetype.setCurrentIndex(idx_lt)
        main_form.addRow(_make_wrapped_label(tr("Line style:"), self), self.combo_linetype)

        color_row = QHBoxLayout()
        self.lbl_color_preview = QLabel(self)
        self.lbl_color_preview.setFixedSize(48, 22)
        self._paint_badge(self.lbl_color_preview, self._color_hex)

        self.btn_pick_color = QPushButton(tr("Choose color..."), self)
        self.btn_pick_color.clicked.connect(self._on_pick_main_color)

        color_row.addWidget(self.lbl_color_preview)
        color_row.addWidget(self.btn_pick_color)
        color_row.addStretch()
        main_form.addRow(_make_wrapped_label(tr("Main color:"), self), color_row)

        root_layout.addLayout(main_form)

        # --- Back Edges structure ---
        back_box = QGroupBox(tr("Back Edges"), self)
        back_form = QFormLayout(back_box)
        back_form.setLabelAlignment(Qt.AlignLeft)
        back_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        back_form.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.chk_separate_back = _WrappingCheckBox(
            tr("Separate hidden edges from the face view into a dedicated structure"), self
        )
        self.chk_separate_back.setChecked(bool(cfg.get("separate_back_edges", True)))
        back_form.addRow(self.chk_separate_back)

        self.txt_back_layer = QLineEdit(self)
        self.txt_back_layer.setText(str(cfg.get("back_layer_name", tr("Projected - Hidden"))))
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges layer:"), self), self.txt_back_layer
        )

        self.combo_back_linetype = QComboBox(self)
        for label, lt_val in LINETYPE_CHOICES:
            self.combo_back_linetype.addItem(tr(label), lt_val)
        idx_blt = self.combo_back_linetype.findData(cfg.get("back_linetype", "dashed"))
        if idx_blt >= 0:
            self.combo_back_linetype.setCurrentIndex(idx_blt)
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges line style:"), self),
            self.combo_back_linetype,
        )

        self.chk_back_group = _WrappingCheckBox(
            tr("Create a separate group for hidden edges"), self
        )
        self.chk_back_group.setChecked(bool(cfg.get("create_back_group", True)))
        self.txt_back_group = QLineEdit(self)
        self.txt_back_group.setText(str(cfg.get("back_group_name", tr("Projected - Hidden"))))
        self.txt_back_group.setEnabled(self.chk_back_group.isChecked())
        self.chk_back_group.toggled.connect(self.txt_back_group.setEnabled)
        back_form.addRow(self.chk_back_group)
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges group:"), self), self.txt_back_group
        )

        back_color_row = QHBoxLayout()
        self.lbl_back_color_preview = QLabel(self)
        self.lbl_back_color_preview.setFixedSize(48, 22)
        self._paint_badge(self.lbl_back_color_preview, self._back_color_hex)

        self.btn_pick_back_color = QPushButton(tr("Choose color..."), self)
        self.btn_pick_back_color.clicked.connect(self._on_pick_back_color)

        back_color_row.addWidget(self.lbl_back_color_preview)
        back_color_row.addWidget(self.btn_pick_back_color)
        back_color_row.addStretch()
        back_form.addRow(
            _make_wrapped_label(tr("Hidden edges color:"), self), back_color_row
        )

        def _sync_back_controls(enabled: bool) -> None:
            for w in (
                self.txt_back_layer,
                self.combo_back_linetype,
                self.chk_back_group,
                self.btn_pick_back_color,
            ):
                w.setEnabled(enabled)
            self.txt_back_group.setEnabled(enabled and self.chk_back_group.isChecked())

        _sync_back_controls(self.chk_separate_back.isChecked())
        self.chk_separate_back.toggled.connect(_sync_back_controls)

        root_layout.addWidget(back_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root_layout.addWidget(buttons)

    @staticmethod
    def _paint_badge(label: QLabel, color_hex: str) -> None:
        label.setStyleSheet(
            f"background-color: {color_hex}; border: 1px solid #555; border-radius: 3px;"
        )

    def _on_pick_main_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._color_hex), self, tr("Select main projection color")
        )
        if chosen.isValid():
            self._color_hex = chosen.name()
            self._paint_badge(self.lbl_color_preview, self._color_hex)

    def _on_pick_back_color(self) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._back_color_hex), self, tr("Select hidden edges color")
        )
        if chosen.isValid():
            self._back_color_hex = chosen.name()
            self._paint_badge(self.lbl_back_color_preview, self._back_color_hex)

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