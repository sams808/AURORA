"""Small dialogs: pick reference spectra, stitch tiles."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from aurora.app.help_text import explain, explain_buttons, labelled
from aurora.app.vocab import plural
from aurora.app.widgets import default_dir, remember_dir
from aurora.core.names import split_stack_id
from aurora.core.references import list_references
from aurora.core.stitch import auto_trims, seams, stitch


class ReferencesDialog(QDialog):
    """Tick reference spectra from the reference folder (Settings), filtered by element."""

    def __init__(self, folder: str, edge: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Reference spectra")
        self.folder = folder
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        lay.addLayout(row)  # attached before it is filled (PYSIDE-3469)
        self.folder_edit = QLineEdit(folder)
        row.addWidget(labelled("folder", self.folder_edit, "refs.folder")); row.addWidget(self.folder_edit, 1)
        self.browse_btn = b = QPushButton("Browse…"); b.clicked.connect(self._choose); row.addWidget(b)
        self.edge = QLineEdit(edge); self.edge.setPlaceholderText("all"); self.edge.setMaximumWidth(70)
        row.addWidget(labelled("element", self.edge, "refs.element")); row.addWidget(self.edge)
        self.list = QListWidget(); self.list.setAccessibleName("reference spectra; tick the ones to add"); lay.addWidget(self.list, 1)
        self.info = QLabel(""); self.info.setObjectName("muted"); lay.addWidget(self.info)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        explain(b, "refs.browse")
        explain_buttons(buttons)
        lay.addWidget(buttons)
        self.folder_edit.editingFinished.connect(self.refresh); self.edge.editingFinished.connect(self.refresh)
        self.setMinimumSize(560, 420)
        self.refresh()

    def _choose(self) -> None:
        cur = Path(self.folder_edit.text()) if self.folder_edit.text().strip() else None
        start = str(cur) if cur is not None and cur.is_dir() else default_dir("references")
        d = QFileDialog.getExistingDirectory(self, "Reference spectra folder", start)
        if d:
            remember_dir("references", Path(d))
            self.folder_edit.setText(d); self.refresh()

    def refresh(self) -> None:
        self.list.clear()
        text = self.folder_edit.text().strip()
        refs = list_references(Path(text), self.edge.text().strip() or None) if text else []
        for r in refs:
            it = QListWidgetItem(f"{r.label}" + (f"   ({r.edge})" if r.edge else "") + f"   {r.path.name}")
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked); it.setData(Qt.UserRole, (str(r.path), r.label))
            self.list.addItem(it)
        self.info.setText(plural(len(refs), "file") if refs else
                          ("no spectra found (csv / txt / dat / nor / xmu, one level of subfolders)" if text else
                           "choose the reference folder (Settings > reference spectra folder sets the default)"))

    def chosen(self) -> list[tuple[Path, str]]:
        """(path, label) of the ticked references."""
        return [(Path(self.list.item(i).data(Qt.UserRole)[0]), self.list.item(i).data(Qt.UserRole)[1])
                for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked]


class StitchDialog(QDialog):
    """Pick two or more loaded stacks of the holder, halve the overlaps, see the seams, bake a stitched stack."""

    def __init__(self, stacks: dict[str, object], parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Stitch tiles")
        self.stacks = stacks
        self.result = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("tick the tiles (loaded stacks of the holder):"))
        self.list = QListWidget()
        for sid, sd in stacks.items():
            it = QListWidgetItem(f"{split_stack_id(sid)[1]}   x {sd.x.min():.2f}..{sd.x.max():.2f}  y {sd.y.min():.2f}..{sd.y.max():.2f} mm   {sd.n_pix} px")
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked); it.setData(Qt.UserRole, sid)
            self.list.addItem(it)
        lay.addWidget(self.list, 1)
        self.list.setAccessibleName("tiles; tick two or more")
        row = QHBoxLayout()
        lay.addLayout(row)  # attached before it is filled (PYSIDE-3469)
        self.mode = QComboBox(); self.mode.addItems(["halve the overlaps", "no trim"])
        row.addWidget(labelled("trim", self.mode, "stitch.mode")); row.addWidget(self.mode)
        self.check_btn = b = QPushButton("Check the seams"); b.clicked.connect(self.check); row.addWidget(b)
        explain(b, "stitch.check")
        row.addStretch(1)
        self.info = QLabel(""); self.info.setObjectName("muted"); self.info.setWordWrap(True); lay.addWidget(self.info)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Bake")
        buttons.accepted.connect(self.bake); buttons.rejected.connect(self.reject)
        explain_buttons(buttons)
        lay.addWidget(buttons)
        self.setMinimumSize(600, 380)

    def chosen(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked]

    def _trims(self, tiles):
        return auto_trims(tiles) if self.mode.currentIndex() == 0 else None

    def check(self) -> None:
        tiles = [self.stacks[s] for s in self.chosen()]
        if len(tiles) < 2:
            self.info.setText("tick at least two tiles"); return
        trims = self._trims(tiles)
        from aurora.core.stitch import Trim
        s = seams(tiles, trims or [Trim() for _ in tiles])
        self.info.setText("; ".join(f"tiles {a + 1}-{b + 1} ({ax}): {v} {g:+.3f} mm" for (a, b), ax, g, v in [(x.tiles, x.axis, x.gap_mm, x.verdict) for x in s])
                          or "no adjacent tiles found")

    def bake(self) -> None:
        tiles = [self.stacks[s] for s in self.chosen()]
        if len(tiles) < 2:
            self.info.setText("tick at least two tiles"); return
        try:
            self.result = stitch(tiles, self._trims(tiles))
        except ValueError as err:
            self.info.setText(str(err)); return
        self.accept()
