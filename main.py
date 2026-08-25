import sys
import os
import re
import shutil
import difflib
from pathlib import Path
from typing import List, Tuple, Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QFileDialog, QMenuBar, QMenu,
    QMessageBox, QSplitter, QLabel, QStatusBar, QToolBar,
    QButtonGroup, QDialog, QListWidget, QListWidgetItem,
    QProgressDialog, QInputDialog, QComboBox, QCheckBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QToolButton, QGroupBox,
    QRubberBand
)
from PyQt6.QtCore import Qt, QMimeData, QUrl, QSize, pyqtSignal, QRect, QPoint
from PyQt6.QtGui import (
    QAction, QIcon, QFont, QTextCursor, QTextCharFormat,
    QColor, QSyntaxHighlighter, QDragEnterEvent, QDropEvent,
    QDragLeaveEvent,     QKeySequence
)

# Supported plain-text formats for import / drag-drop / compare
TEXT_EXTS = ('.md', '.markdown', '.txt', '.text', '.mdown', '.mkd')
TEXT_FILTER = "文本文件 (*.md *.markdown *.txt *.text *.mdown *.mkd);;所有文件 (*.*)"


class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules = []
        
        header_format = QTextCharFormat()
        header_format.setForeground(QColor("#2E7D32"))
        header_format.setFontWeight(QFont.Weight.Bold)
        for i in range(1, 7):
            self.rules.append((re.compile(rf'^(#{i})\s+.*$', re.MULTILINE), header_format))
        
        bold_format = QTextCharFormat()
        bold_format.setFontWeight(QFont.Weight.Bold)
        self.rules.append((re.compile(r'\*\*(.+?)\*\*'), bold_format))
        
        italic_format = QTextCharFormat()
        italic_format.setFontItalic(True)
        self.rules.append((re.compile(r'\*(.+?)\*'), italic_format))
        
        code_format = QTextCharFormat()
        code_format.setForeground(QColor("#D81B60"))
        code_format.setFontFamily("Consolas")
        self.rules.append((re.compile(r'`(.+?)`'), code_format))
        
        link_format = QTextCharFormat()
        link_format.setForeground(QColor("#1565C0"))
        link_format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
        self.rules.append((re.compile(r'\[(.+?)\]\((.+?)\)'), link_format))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class ChapterInfo:
    def __init__(self, text: str, line_num: int):
        self.text = text
        self.line_num = line_num
        self.checked = False
        self.level = 2  # default level
        self.category = ""


class RubberTableWidget(QTableWidget):
    """QTableWidget where dragging draws a rubber-band; on release it emits the
    viewport rectangle so callers can select rows it swept over.
    Left or right drag = box-select rows; plain right-click = context menu."""
    rectSelected = pyqtSignal(QRect)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._rubber = QRubberBand(QRubberBand.Shape.Rectangle, self.viewport())
        self._selecting = False
        self._start = QPoint()
        self._button = None

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._selecting = True
            self._button = event.button()
            self._start = event.pos()
            if event.button() == Qt.MouseButton.RightButton:
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._selecting:
            if not self._rubber.isVisible():
                if (event.pos() - self._start).manhattanLength() > 4:
                    self._rubber.setGeometry(QRect(self._start, QSize()))
                    self._rubber.show()
            if self._rubber.isVisible():
                self._rubber.setGeometry(QRect(self._start, event.pos()).normalized())
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._selecting:
            self._selecting = False
            if self._rubber.isVisible():
                self._rubber.hide()
                rect = QRect(self._start, event.pos()).normalized()
                if rect.width() > 3 or rect.height() > 3:
                    self.rectSelected.emit(rect)
                return
            # No drag: left click keeps normal behavior, right click shows menu
            if self._button == Qt.MouseButton.RightButton:
                self.customContextMenuRequested.emit(event.pos())
                return
        super().mouseReleaseEvent(event)


class ChapterDialog(QDialog):
    CATEGORIES = ['全部', '篇/卷/部', '章', '节/课', '序号']

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("识别章节")
        self.resize(760, 620)
        self.chapter_infos: List[ChapterInfo] = []
        self.current_filter = '全部'
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        info_label = QLabel("点击下方某一行即可选中/取消（无需勾选框）；也可用鼠标左键或右键拖拽框选多行；可按分类筛选；每行可单独设级别。")
        info_label.setStyleSheet("font-weight: bold; padding: 4px;")
        layout.addWidget(info_label)

        # Category filter buttons
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("筛选:"))
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        for cat in self.CATEGORIES:
            btn = QPushButton(cat)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, c=cat: self.apply_filter(c))
            self.filter_group.addButton(btn)
            filter_layout.addWidget(btn)
        self.filter_group.buttons()[0].setChecked(True)  # 全部
        layout.addLayout(filter_layout)

        # Table: [选择] [类别] [标题文本] [级别]
        self.table = RubberTableWidget(0, 4)
        self.table.rectSelected.connect(self.on_rubber_select)
        self.table.setHorizontalHeaderLabels(["选择", "类别", "标题文本", "级别"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellClicked.connect(self.on_row_clicked)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.on_context_menu)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        select_all_btn.clicked.connect(lambda: self.set_all_checked(True))
        deselect_all_btn = QPushButton("全不选")
        deselect_all_btn.clicked.connect(lambda: self.set_all_checked(False))
        btn_layout.addWidget(select_all_btn)
        btn_layout.addWidget(deselect_all_btn)
        layout.addLayout(btn_layout)

        level_layout = QHBoxLayout()
        level_layout.addWidget(QLabel("选中项统一设为:"))
        self.level_combo = QComboBox()
        for i in range(1, 7):
            self.level_combo.addItem(f"H{i}", i)
        self.level_combo.setCurrentIndex(1)  # default H2
        level_layout.addWidget(self.level_combo)
        apply_level_btn = QPushButton("应用级别到选中项")
        apply_level_btn.clicked.connect(self.apply_level_to_checked)
        level_layout.addWidget(apply_level_btn)
        layout.addLayout(level_layout)

        button_box = QHBoxLayout()
        ok_btn = QPushButton("应用修改")
        ok_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 6px 12px;")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        button_box.addWidget(ok_btn)
        button_box.addWidget(cancel_btn)
        layout.addLayout(button_box)

    def apply_filter(self, cat: str):
        self.current_filter = cat
        for r in range(self.table.rowCount()):
            show = (cat == '全部') or (self.chapter_infos[r].category == cat)
            self.table.setRowHidden(r, not show)

    def on_row_clicked(self, row: int, column: int):
        # Ignore clicks on the level combo column (column 3)
        if column == 3:
            return
        info = self.chapter_infos[row]
        info.checked = not info.checked
        self.refresh_row(row)

    def on_context_menu(self, pos):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        row = index.row()
        menu = QMenu(self)
        locate_action = menu.addAction("在主页定位原文")
        menu.addSeparator()
        sel_action = menu.addAction("选中此行")
        clear_action = menu.addAction("取消选中此行")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == locate_action:
            self.locate_in_editor(row)
        elif chosen == sel_action:
            self.chapter_infos[row].checked = True
            self.refresh_row(row)
        elif chosen == clear_action:
            self.chapter_infos[row].checked = False
            self.refresh_row(row)

    def on_rubber_select(self, rect: QRect):
        for r in range(self.table.rowCount()):
            if self.table.isRowHidden(r):
                continue
            top = self.table.rowViewportPosition(r)
            row_rect = QRect(0, top, self.table.viewport().width(), self.table.rowHeight(r))
            if rect.intersects(row_rect):
                self.chapter_infos[r].checked = True
                self.refresh_row(r)

    def locate_in_editor(self, row: int):
        info = self.chapter_infos[row]
        mw = self.parent()
        if not isinstance(mw, MainWindow):
            return
        doc = mw.editor.document()
        block = doc.findBlockByLineNumber(info.line_num - 1)
        if not block.isValid():
            return
        cursor = mw.editor.textCursor()
        cursor.setPosition(block.position())
        cursor.select(QTextCursor.SelectionType.LineUnderCursor)
        mw.editor.setTextCursor(cursor)
        mw.editor.setFocus()
        mw.raise_()
        mw.activateWindow()
        mw.status.showMessage(f"已定位到第 {info.line_num} 行：{info.text}")

    def refresh_row(self, row: int):
        info = self.chapter_infos[row]
        sel_item = self.table.item(row, 0)
        if sel_item is None:
            sel_item = QTableWidgetItem()
            self.table.setItem(row, 0, sel_item)
        sel_item.setText('✓' if info.checked else '')
        sel_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        bg = QColor('#C8E6C9') if info.checked else QColor('#FFFFFF')
        for c in (0, 1, 2):
            it = self.table.item(row, c)
            if it:
                it.setBackground(bg)

    def set_all_checked(self, state: bool):
        for r in range(self.table.rowCount()):
            if self.table.isRowHidden(r):
                continue
            self.chapter_infos[r].checked = state
            self.refresh_row(r)

    def apply_level_to_checked(self):
        lvl = self.level_combo.currentData()
        for r in range(self.table.rowCount()):
            combo = self.table.cellWidget(r, 3)
            if isinstance(combo, QComboBox) and self.chapter_infos[r].checked:
                combo.setCurrentIndex(lvl - 1)

    @staticmethod
    def analyze_line(s: str):
        """Return (category, level) for a heading-like line, else None."""
        m = re.match(r'^第\s*[0-9零一二三四五六七八九十百]+\s*[篇卷部集回]', s)
        if m:
            return ('篇/卷/部', 1)
        m = re.match(r'^第\s*[0-9零一二三四五六七八九十百]+\s*章', s)
        if m:
            return ('章', 2)
        m = re.match(r'^第\s*[0-9零一二三四五六七八九十百]+\s*[节课文]', s)
        if m:
            return ('节/课', 3)
        m = re.match(r'^[（(]\s*[0-9零一二三四五六七八九十百]+\s*[)）]', s)
        if m:
            return ('序号', 3)
        m = re.match(r'^[0-9零一二三四五六七八九十百]+\s*[、．.](?!\d)', s)
        if m:
            return ('序号', 2)
        m = re.match(r'^[0-9]+\s*[.、]\s*(?!\d)', s)  # 1. / 2、 but not decimals like 3.14
        if m:
            return ('序号', 2)
        return None

    def load_chapters(self, text: str):
        self.chapter_infos = []
        lines = text.splitlines()

        for line_num, line in enumerate(lines, 1):
            stripped = line.lstrip()
            if stripped.startswith('#'):
                continue
            res = self.analyze_line(stripped)
            if not res:
                continue
            cat, lvl = res
            # Accuracy filters: headings are short and not full sentences
            if len(stripped) > 50:
                continue
            if any(p in stripped for p in '。！？；：'):
                continue
            if re.search(r'\d+年|\d+月|\d+日|\d+倍|%', stripped):
                continue
            info = ChapterInfo(stripped, line_num)
            info.category = cat
            info.level = lvl
            self.chapter_infos.append(info)

        # Group by category, then by line number
        order = {'篇/卷/部': 0, '章': 1, '节/课': 2, '序号': 3}
        self.chapter_infos.sort(key=lambda c: (order.get(c.category, 9), c.line_num))

        self.table.setRowCount(len(self.chapter_infos))
        for r, info in enumerate(self.chapter_infos):
            self._add_row(r, info)

    def _add_row(self, row: int, info: ChapterInfo):
        sel_item = QTableWidgetItem('')
        sel_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setItem(row, 0, sel_item)

        cat_item = QTableWidgetItem(info.category)
        cat_item.setForeground(QColor("#2E7D32"))
        self.table.setItem(row, 1, cat_item)

        text_item = QTableWidgetItem(info.text)
        text_item.setForeground(QColor("#2E7D32"))
        self.table.setItem(row, 2, text_item)

        combo = QComboBox()
        for i in range(1, 7):
            combo.addItem(f"H{i}", i)
        combo.setCurrentIndex(info.level - 1)
        self.table.setCellWidget(row, 3, combo)

        self.refresh_row(row)

    def get_selected_chapters(self) -> List[Tuple[int, int]]:
        """Return list of (line_number, heading_level) for selected rows."""
        result = []
        for r in range(self.table.rowCount()):
            info = self.chapter_infos[r]
            if info.checked:
                combo = self.table.cellWidget(r, 3)
                lvl = combo.currentData() if isinstance(combo, QComboBox) else info.level
                result.append((info.line_num, lvl))
        return result


class DropBox(QWidget):
    """A dashed drop zone that accepts text files via drag & drop."""
    fileDropped = pyqtSignal(str)

    def __init__(self, parent=None, accept_exts=TEXT_EXTS):
        super().__init__(parent)
        self.accept_exts = accept_exts
        self.setAcceptDrops(True)
        self.setObjectName("dropBox")
        self.setMinimumHeight(70)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label = QLabel("将文件拖拽至此\n或点击下方按钮")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #2E7D32; font-size: 12px;")
        layout.addWidget(self.label)
        self.setStyleSheet("""
            QWidget#dropBox {
                border: 2px dashed #A5D6A7; border-radius: 8px;
                background-color: #F1F8E9;
            }
            QWidget#dropBox:hover {
                border-color: #81C784; background-color: #C8E6C9;
            }
        """)

    def set_text(self, text: str):
        self.label.setText(text)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.toLocalFile().lower().endswith(self.accept_exts):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        event.accept()

    def dropEvent(self, event: QDropEvent):
        for u in event.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith(self.accept_exts):
                self.fileDropped.emit(p)
                event.acceptProposedAction()
                return
        event.ignore()


class DuplicateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("查找重复内容")
        self.resize(1000, 640)
        self.file1: Optional[str] = None
        self.file2: Optional[str] = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        hint = QLabel("分别拖入或选择两个文本文件（支持 .md / .txt 等格式），"
                      "两个文件中都出现的行会高亮显示。对比后可直接在框内编辑："
                      "双击可整段选中；左键拖拽逐字框选；右键拖拽整段框选；"
                      "按 Delete 删除，用下方按钮保存或另存为。")
        hint.setStyleSheet("color: #2E7D32;")
        layout.addWidget(hint)

        sel_layout = QHBoxLayout()

        p1 = QGroupBox("文件一")
        p1_layout = QVBoxLayout(p1)
        self.drop1 = DropBox()
        self.drop1.fileDropped.connect(lambda p: self.set_file(1, p))
        p1_layout.addWidget(self.drop1)
        btn1 = QPushButton("选择文件一")
        btn1.clicked.connect(lambda: self.choose_file(1))
        p1_layout.addWidget(btn1)

        p2 = QGroupBox("文件二")
        p2_layout = QVBoxLayout(p2)
        self.drop2 = DropBox()
        self.drop2.fileDropped.connect(lambda p: self.set_file(2, p))
        p2_layout.addWidget(self.drop2)
        btn2 = QPushButton("选择文件二")
        btn2.clicked.connect(lambda: self.choose_file(2))
        p2_layout.addWidget(btn2)

        sel_layout.addWidget(p1)
        sel_layout.addWidget(p2)
        layout.addLayout(sel_layout)

        compare_btn = QPushButton("开始对比")
        compare_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;")
        compare_btn.clicked.connect(self.compare)
        layout.addWidget(compare_btn)

        self.result = QSplitter(Qt.Orientation.Horizontal)
        self.text1 = CompareTextEdit()
        self.text2 = CompareTextEdit()
        self.result.addWidget(self.text1)
        self.result.addWidget(self.text2)
        layout.addWidget(self.result, 1)

        save_layout = QHBoxLayout()
        save1 = QPushButton("保存文件一")
        save1.clicked.connect(lambda: self._save_panel(1))
        save_as1 = QPushButton("另存为文件一")
        save_as1.clicked.connect(lambda: self._save_as_panel(1))
        save2 = QPushButton("保存文件二")
        save2.clicked.connect(lambda: self._save_panel(2))
        save_as2 = QPushButton("另存为文件二")
        save_as2.clicked.connect(lambda: self._save_as_panel(2))
        save_layout.addWidget(save1)
        save_layout.addWidget(save_as1)
        save_layout.addStretch(1)
        save_layout.addWidget(save2)
        save_layout.addWidget(save_as2)
        layout.addLayout(save_layout)

    def choose_file(self, which: int):
        path, _ = QFileDialog.getOpenFileName(self, f"选择文件 {which}", "", TEXT_FILTER)
        if path:
            self.set_file(which, path)

    def set_file(self, which: int, path: str):
        if which == 1:
            self.file1 = path
            self.drop1.set_text(f"已选择:\n{os.path.basename(path)}")
        else:
            self.file2 = path
            self.drop2.set_text(f"已选择:\n{os.path.basename(path)}")

    def compare(self):
        if not self.file1 or not self.file2:
            QMessageBox.information(self, "提示", "请先选择两个文件。")
            return
        if self.file1 == self.file2:
            QMessageBox.information(self, "提示", "两个文件相同，无法对比。")
            return
        try:
            with open(self.file1, 'r', encoding='utf-8') as f:
                t1 = f.read()
            with open(self.file2, 'r', encoding='utf-8') as f:
                t2 = f.read()
        except Exception as e:
            QMessageBox.critical(self, "错误", f"读取失败:\n{e}")
            return
        self.show_diff(t1, t2)

    @staticmethod
    def _to_html(lines: List[str], other_set) -> str:
        parts = []
        for line in lines:
            esc = line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            inner = esc if esc else '<br>'
            if line.strip() and line.strip() in other_set:
                parts.append(f'<div style="background-color:#C8E6C9;">{inner}</div>')
            else:
                parts.append(f'<div>{inner}</div>')
        return ('<body style="font-family:Consolas,monospace; font-size:12px; '
                'white-space:pre;">' + ''.join(parts) + '</body>')

    def show_diff(self, t1: str, t2: str):
        lines1 = t1.splitlines()
        lines2 = t2.splitlines()
        set2 = {l.strip() for l in lines2 if l.strip()}
        set1 = {l.strip() for l in lines1 if l.strip()}
        self.text1.setHtml(self._to_html(lines1, set2))
        self.text2.setHtml(self._to_html(lines2, set1))

    def _save_panel(self, which: int):
        text_edit = self.text1 if which == 1 else self.text2
        path = self.file1 if which == 1 else self.file2
        if not path:
            QMessageBox.information(
                self, "提示",
                f"尚未选择文件 {which}，无法覆盖保存。请使用「另存为」。")
            return
        if QMessageBox.question(
                self, "确认覆盖", f"确定覆盖保存到:\n{path} ?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self._write(path, text_edit.toPlainText())

    def _save_as_panel(self, which: int):
        text_edit = self.text1 if which == 1 else self.text2
        path, _ = QFileDialog.getSaveFileName(self, f"另存为 文件 {which}", "", TEXT_FILTER)
        if path:
            self._write(path, text_edit.toPlainText())
            self.set_file(which, path)

    def _write(self, path: str, content: str):
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            QMessageBox.information(self, "完成", f"已保存:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败:\n{e}")


class CompareTextEdit(QTextEdit):
    """Text edit where double-click selects the whole paragraph, left-drag draws a
    character-level rubber-band, and right-drag draws a rubber-band that snaps to
    whole paragraphs it sweeps over."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rubber = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self._selecting = False
        self._start = QPoint()
        self._button = None
        self._suppress_menu = False

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._selecting = True
            self._button = event.button()
            self._start = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._selecting:
            if not self._rubber.isVisible():
                if (event.pos() - self._start).manhattanLength() > 4:
                    self._rubber.setGeometry(QRect(self._start, QSize()))
                    self._rubber.show()
            if self._rubber.isVisible():
                self._rubber.setGeometry(QRect(self._start, event.pos()).normalized())
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._selecting:
            self._selecting = False
            if self._rubber.isVisible():
                self._rubber.hide()
                rect = QRect(self._start, event.pos()).normalized()
                if self._button == Qt.MouseButton.RightButton:
                    self._suppress_menu = True
                    self._select_whole_blocks_under_rect(rect)
                else:
                    self._select_under_rect(rect)
                return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        if self._suppress_menu:
            self._suppress_menu = False
            event.ignore()
            return
        super().contextMenuEvent(event)

    def mouseDoubleClickEvent(self, event):
        cursor = self.cursorForPosition(event.pos())
        cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
        self.setTextCursor(cursor)
        event.accept()

    def _select_under_rect(self, rect: QRect):
        doc = self.document()
        rect_vp = rect.translated(self.viewport().pos())
        first = last = None
        block = doc.firstBlock()
        while block.isValid():
            br = self.cursorRect(QTextCursor(block))
            if first is None and br.top() > rect_vp.bottom():
                break
            if rect_vp.bottom() >= br.top() and rect_vp.top() <= br.bottom():
                start = block.position()
                end = block.position() + block.length()
                for i in range(start, end):
                    ccur = QTextCursor(doc)
                    ccur.setPosition(i)
                    if rect_vp.intersects(self.cursorRect(ccur)):
                        if first is None:
                            first = i
                        last = i
            block = block.next()
        if first is not None and last is not None:
            cur = self.textCursor()
            cur.setPosition(first)
            cur.setPosition(last + 1, QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cur)

    def _select_whole_blocks_under_rect(self, rect: QRect):
        doc = self.document()
        rect_vp = rect.translated(self.viewport().pos())
        first = last = None
        block = doc.firstBlock()
        while block.isValid():
            br = self.cursorRect(QTextCursor(block))
            if first is None and br.top() > rect_vp.bottom():
                break
            if rect_vp.bottom() >= br.top() and rect_vp.top() <= br.bottom():
                bstart = block.position()
                bend = block.position() + block.length()
                if first is None:
                    first = bstart
                last = bend
            block = block.next()
        if first is not None and last is not None:
            cur = self.textCursor()
            cur.setPosition(first)
            cur.setPosition(last, QTextCursor.MoveMode.KeepAnchor)
            self.setTextCursor(cur)


class MergeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("合并 Markdown 文档")
        self.resize(600, 400)
        self.files = []
        self.setAcceptDrops(True)  # Enable drag drop
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Drop hint area for merge dialog
        self.drop_area = QWidget()
        self.drop_area.setStyleSheet("""
            QWidget#dropArea {
                border: 2px dashed #A5D6A7;
                border-radius: 8px;
                background-color: #F1F8E9;
                min-height: 80px;
            }
            QWidget#dropArea:hover {
                border-color: #81C784;
                background-color: #C8E6C9;
            }
        """)
        self.drop_area.setObjectName("dropArea")
        drop_layout = QVBoxLayout(self.drop_area)
        drop_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_label = QLabel("将文件拖拽至此\n或点击「添加文件」")
        self.drop_label.setStyleSheet("color: #2E7D32; font-size: 12px;")
        self.drop_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(self.drop_label)
        layout.addWidget(self.drop_area)
        
        # Main content
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.list_widget)
        
        btn_layout = QHBoxLayout()
        add_btn = QPushButton("添加文件")
        add_btn.clicked.connect(self.add_files)
        remove_btn = QPushButton("移除选中")
        remove_btn.clicked.connect(self.remove_selected)
        clear_btn = QPushButton("清空列表")
        clear_btn.clicked.connect(self.clear_list)
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(remove_btn)
        btn_layout.addWidget(clear_btn)
        layout.addLayout(btn_layout)
        
        merge_btn = QPushButton("开始合并")
        merge_btn.clicked.connect(self.accept)
        merge_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;")
        layout.addWidget(merge_btn)
        
        # Initially hide drop area, show when dragging
        self.drop_area.hide()
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            valid_files = [u for u in urls if u.toLocalFile().lower().endswith(TEXT_EXTS)]
            if valid_files:
                self.drop_area.show()
                self.drop_label.setText(f"松开以导入 {len(valid_files)} 个文件")
                event.acceptProposedAction()
     
    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.drop_area.hide()
        self.drop_label.setText("将文件拖拽至此\n或点击「添加文件」")
     
    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            file_paths = [u.toLocalFile() for u in urls if u.toLocalFile().lower().endswith(TEXT_EXTS)]
            if file_paths:
                for f in file_paths:
                    if f not in self.files:
                        self.files.append(f)
                        self.list_widget.addItem(f)
        self.drop_area.hide()
        self.drop_label.setText("将文件拖拽至此\n或点击「添加文件」")
     
    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "选择文本文件", "", TEXT_FILTER)
        for f in files:
            if f not in self.files:
                self.files.append(f)
                self.list_widget.addItem(f)
    
    def remove_selected(self):
        for item in self.list_widget.selectedItems():
            row = self.list_widget.row(item)
            self.files.pop(row)
            self.list_widget.takeItem(row)
    
    def clear_list(self):
        self.files.clear()
        self.list_widget.clear()
    
    def get_files(self) -> List[str]:
        return self.files


class MarkdownTextEdit(QTextEdit):
    """QTextEdit that imports .md files on drop instead of inserting the filename."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent  # type: Optional[MainWindow]

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.toLocalFile().lower().endswith(TEXT_EXTS):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.toLocalFile().lower().endswith(TEXT_EXTS):
                    event.acceptProposedAction()
                    return
        super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                path = u.toLocalFile()
                if path.lower().endswith(TEXT_EXTS):
                    if self.main_window is not None:
                        self.main_window.load_file(path)
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_file: Optional[str] = None
        self.setup_ui()
        self.apply_theme()
    
    def setup_ui(self):
        self.setWindowTitle("Markdown 编辑器")
        self.resize(1000, 700)
        self.setAcceptDrops(True)
        
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        
        self.create_toolbar(layout)
        
        self.editor = MarkdownTextEdit(self)
        self.editor.setFont(QFont("Consolas", 11))
        self.editor.setPlaceholderText("拖拽 .md / .txt 等文本文件到这里，或使用工具栏按钮操作...")
        self.highlighter = MarkdownHighlighter(self.editor.document())
        layout.addWidget(self.editor)
        
        self.create_menu()
        self.create_statusbar()
    
    def create_toolbar(self, parent_layout):
        toolbar = QToolBar()
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setMovable(False)
        parent_layout.addWidget(toolbar)
        
        actions = [
            ("新建文档", "清空当前内容，开始新文档", self.new_document),
            ("清除标题", "移除所有 # 标题标记", self.clear_headings),
            ("识别章节", "自动查找「第x章/第x节」并标记", self.detect_chapters),
        ]
        
        for text, tip, slot in actions:
            btn = QPushButton(text)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            toolbar.addWidget(btn)
        
        toolbar.addSeparator()
        
        # "添加标题" dropdown menu (H0 clears, H1-H6 set level)
        heading_btn = QToolButton()
        heading_btn.setText("添加标题 ▾")
        heading_btn.setToolTip("为选中行/当前行添加或清除 # 标题")
        heading_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        heading_menu = QMenu(heading_btn)
        for level in [0, 1, 2, 3, 4, 5, 6]:
            label = "H0（清除本行标题）" if level == 0 else f"H{level}（{'#' * level}）"
            action = QAction(label, heading_menu)
            action.triggered.connect(lambda _=False, l=level: self.add_heading(l))
            heading_menu.addAction(action)
        heading_btn.setMenu(heading_menu)
        toolbar.addWidget(heading_btn)
        
        toolbar.addSeparator()
        
        for text, tip, slot in [
            ("合并文档", "合并多个 MD 文件，图片统一到 assets", self.merge_documents),
            ("查找重复", "两个文件左右对比高亮重复内容", self.find_duplicates),
        ]:
            btn = QPushButton(text)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            toolbar.addWidget(btn)
    
    def create_menu(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("文件(&F)")
        
        new_action = QAction("新建(&N)", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self.new_document)
        file_menu.addAction(new_action)
        
        import_action = QAction("导入(&I)", self)
        import_action.setShortcut(QKeySequence.StandardKey.Open)
        import_action.triggered.connect(self.import_file)
        file_menu.addAction(import_action)
        
        export_action = QAction("导出(&E)", self)
        export_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        export_action.triggered.connect(self.export_file)
        file_menu.addAction(export_action)
        
        save_action = QAction("保存(&S)", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self.save_file)
        file_menu.addAction(save_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("退出(&Q)", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
    
    def create_statusbar(self):
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("就绪")
    
    def apply_theme(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #E8F5E9; }
            QToolBar { background-color: #F1F8E9; border: none; spacing: 4px; padding: 4px; }
            QPushButton {
                background-color: #FFFFFF; border: 1px solid #A5D6A7;
                border-radius: 4px; padding: 6px 12px; color: #2E7D32;
            }
            QPushButton:hover { background-color: #C8E6C9; }
            QPushButton:pressed { background-color: #81C784; }
            QPushButton:checked { background-color: #4CAF50; color: white; }
            QTextEdit { background-color: #FFFFFF; border: 1px solid #A5D6A7; border-radius: 4px; }
            QMenuBar { background-color: #F1F8E9; color: #2E7D32; }
            QMenuBar::item:selected { background-color: #C8E6C9; }
            QMenu { background-color: #FFFFFF; border: 1px solid #A5D6A7; }
            QMenu::item:selected { background-color: #C8E6C9; }
            QStatusBar { background-color: #F1F8E9; color: #2E7D32; }
            QListWidget { background-color: #FFFFFF; border: 1px solid #A5D6A7; }
            QDialog { background-color: #E8F5E9; }
        """)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            for u in urls:
                if u.toLocalFile().lower().endswith(TEXT_EXTS):
                    event.acceptProposedAction()
                    return

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        pass

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            for u in urls:
                path = u.toLocalFile()
                if path.lower().endswith(TEXT_EXTS):
                    self.load_file(path)
                    break
            event.acceptProposedAction()
    
    def load_file(self, path: str):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            # Clear and load the file
            self.editor.setPlainText(content)
            self.editor.document().setModified(False)
            self.current_file = path
            self.status.showMessage(f"已导入: {path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法读取文件:\n{e}")
    
    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入文件", "", TEXT_FILTER)
        if path:
            self.load_file(path)
    
    def save_file(self):
        if self.current_file:
            self.write_file(self.current_file)
        else:
            self.export_file()
    
    def export_file(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出文件", "",
            "Markdown 文件 (*.md);;文本文件 (*.txt);;所有文件 (*.*)")
        if path:
            self.write_file(path)

    def new_document(self):
        if self.editor.document().isModified() and self.editor.toPlainText().strip():
            ans = QMessageBox.question(
                self, "新建文档",
                "当前内容尚未保存，确定清空并开始新文档吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                return
        self.editor.clear()
        self.editor.document().setModified(False)
        self.current_file = None
        self.status.showMessage("已新建空白文档")
    
    def write_file(self, path: str):
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.editor.toPlainText())
            self.current_file = path
            self.editor.document().setModified(False)
            self.status.showMessage(f"已保存: {path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法保存文件:\n{e}")
    
    def clear_headings(self):
        text = self.editor.toPlainText()
        lines = text.splitlines()
        new_lines = []
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith('#'):
                leading_spaces = len(line) - len(stripped)
                first_space = stripped.find(' ')
                if first_space > 0:
                    new_lines.append(' ' * leading_spaces + stripped[first_space:].lstrip())
                else:
                    new_lines.append(' ' * leading_spaces + stripped.lstrip('#').lstrip())
            else:
                new_lines.append(line)
        self.editor.setPlainText('\n'.join(new_lines))
        self.status.showMessage("已清除所有标题标记")
    
    def detect_chapters(self):
        text = self.editor.toPlainText()
        dialog = ChapterDialog(self)
        dialog.load_chapters(text)
        # Non-modal: keep main window usable so "定位原文" can show it
        dialog.accepted.connect(
            lambda: self._apply_chapter_dialog(dialog, text)
        )
        dialog.show()

    def _apply_chapter_dialog(self, dialog: "ChapterDialog", text: str):
        selected = dialog.get_selected_chapters()
        self.apply_chapter_markings(text, selected)
        self.status.showMessage(f"已应用 {len(selected)} 个章节标记")
    
    def apply_chapter_markings(self, original_text: str, selected: List[Tuple[int, int]]):
        """Apply heading markings: prepend '#'*level to each selected line."""
        lines = original_text.splitlines()
        mods = {}  # idx -> new_line
        for line_num, level in selected:
            idx = line_num - 1
            if 0 <= idx < len(lines):
                line = lines[idx]
                stripped = line.lstrip()
                leading = ' ' * (len(line) - len(stripped))
                content = stripped
                if content.startswith('#'):
                    content = re.sub(r'^#+\s*', '', content)  # strip existing #
                mods[idx] = f"{leading}{'#' * level} {content}"

        new_lines = list(lines)
        for idx, new_line in mods.items():
            new_lines[idx] = new_line

        self.editor.setPlainText('\n'.join(new_lines))
    
    def add_heading(self, level: int):
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            selected = cursor.selectedText()
            lines = selected.splitlines()
            new_lines = []
            for line in lines:
                stripped = line.lstrip()
                leading_spaces = len(line) - len(stripped)
                content = stripped
                if content.startswith('#'):
                    content = re.sub(r'^#+\s*', '', content)  # strip existing #
                if level >= 1:
                    content = '#' * level + ' ' + content
                new_lines.append(' ' * leading_spaces + content)
            cursor.insertText('\n'.join(new_lines))
        else:
            cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
            cursor.movePosition(QTextCursor.MoveOperation.EndOfLine, QTextCursor.MoveMode.KeepAnchor)
            line = cursor.selectedText()
            stripped = line.lstrip()
            leading_spaces = len(line) - len(stripped)
            content = stripped
            if content.startswith('#'):
                content = re.sub(r'^#+\s*', '', content)  # strip existing #
            if level >= 1:
                content = '#' * level + ' ' + content
            cursor.insertText(' ' * leading_spaces + content)
        if level == 0:
            self.status.showMessage("已清除本行标题")
        else:
            self.status.showMessage(f"已设为 H{level} 标题")
    
    def merge_documents(self):
        dialog = MergeDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            files = dialog.get_files()
            if not files:
                return
            output_path, _ = QFileDialog.getSaveFileName(self, "保存合并后的文档", "", TEXT_FILTER)
            if not output_path:
                return
            
            progress = QProgressDialog("正在合并文档...", "取消", 0, len(files), self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            progress.show()
            
            try:
                self.perform_merge(files, output_path, progress)
                QMessageBox.information(self, "完成", f"合并完成！\n输出文件: {output_path}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"合并失败:\n{e}")
            finally:
                progress.close()
    
    def perform_merge(self, files: List[str], output_path: str, progress: QProgressDialog):
        output_dir = Path(output_path).parent
        assets_dir = output_dir / "assets"
        assets_dir.mkdir(exist_ok=True)
        
        merged_content = []
        img_counter = 0
        
        for idx, file_path in enumerate(files):
            progress.setValue(idx)
            QApplication.processEvents()
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            file_dir = Path(file_path).parent
            
            def replace_img(match):
                nonlocal img_counter
                alt_text = match.group(1)
                img_path = match.group(2)
                
                if img_path.startswith(('http://', 'https://', 'data:')):
                    return match.group(0)
                
                src_path = (file_dir / img_path).resolve()
                if not src_path.exists():
                    return match.group(0)
                
                ext = src_path.suffix.lower()
                new_name = f"img_{img_counter:04d}{ext}"
                img_counter += 1
                dst_path = assets_dir / new_name
                
                shutil.copy2(src_path, dst_path)
                
                rel_path = os.path.relpath(dst_path, output_dir)
                return f'![{alt_text}]({rel_path})'
            
            content = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', replace_img, content)
            
            if merged_content:
                merged_content.append('\n---\n')
            merged_content.append(content)
        
        progress.setValue(len(files))
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(merged_content))
    
    def find_duplicates(self):
        dialog = DuplicateDialog(self)
        dialog.exec()


def resource_path(relative: str) -> str:
    """Locate a bundled resource, works both in source and in PyInstaller exe."""
    import sys
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei", 9))

    # Window icon (also covers the running window title bar / taskbar)
    icon_path = resource_path("app_icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()