import sys
import os
import re
import math
import json
import shutil
import difflib
from pathlib import Path
from typing import List, Tuple, Optional

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QFileDialog, QMenuBar, QMenu,
    QMessageBox, QSplitter, QLabel, QStatusBar, QToolBar, QLineEdit,
    QButtonGroup, QDialog, QListWidget, QListWidgetItem,
    QProgressDialog, QInputDialog, QComboBox, QCheckBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QToolButton, QGroupBox,
    QRubberBand, QStyledItemDelegate
)
from PyQt6.QtCore import (
    Qt, QMimeData, QUrl, QSize, pyqtSignal, QRect, QPoint, QEvent,
    QByteArray, QRegularExpression, QTimer,
)
from PyQt6.QtGui import (
    QAction, QIcon, QFont, QFontDatabase, QTextCursor, QTextCharFormat,
    QColor, QSyntaxHighlighter, QDragEnterEvent, QDropEvent,
    QDragLeaveEvent, QKeySequence, QTextDocument, QCursor, QPainter,
    QBrush, QRadialGradient
)

APP_VERSION = "2.0.1"

# Supported plain-text formats for import / drag-drop / compare
TEXT_EXTS = ('.md', '.markdown', '.txt', '.text', '.mdown', '.mkd')
TEXT_FILTER = "文本文件 (*.md *.markdown *.txt *.text *.mdown *.mkd);;所有文件 (*.*)"

# Shared green theme used by the main window and all popup dialogs
GREEN_THEME = """
    QMainWindow, QDialog { background-color: #eef9f7; }
    QToolBar {
        background-color: transparent; border: none; border-bottom: 1px solid #d4ebe6;
        spacing: 6px; padding: 8px 10px;
    }
    QPushButton, QToolButton {
        background-color: #ffffff; border: 1px solid #b9e3dd;
        border-bottom: 2px solid #b9e3dd; border-radius: 4px;
        padding: 5px 12px 4px 12px; color: #0d3b38; min-height: 20px;
    }
    QPushButton:hover, QToolButton:hover { background-color: #e6f7f4; border-color: #8fd5cc; }
    QPushButton:pressed, QToolButton:pressed {
        background-color: #cdeee9; border-bottom-width: 1px; padding-top: 6px;
    }
    QPushButton[variant="primary"] {
        background-color: #81D8D0; border-color: #6cc9c0; border-bottom-color: #56b8af;
    }
    QPushButton[variant="primary"]:hover { background-color: #6fcfc6; }
    QPushButton[variant="primary"]:pressed {
        background-color: #5fc4bb; border-bottom-width: 1px; padding-top: 6px;
    }
    QPushButton:checked, QToolButton:checked { background-color: #cdeee9; }
    QToolButton::menu-indicator { image: none; width: 0px; }
    QTextEdit, QPlainTextEdit {
        background-color: #ffffff; border: 1px solid #d4ebe6; border-radius: 4px;
        padding: 8px; selection-background-color: #c8f0ea;
    }
    QLineEdit, QComboBox {
        background-color: #ffffff; border: 1px solid #b9e3dd; border-radius: 4px;
        padding: 5px 8px; min-height: 20px;
    }
    QLineEdit:focus, QComboBox:focus { border-color: #81D8D0; }
    QListWidget, QTableWidget {
        background-color: #ffffff; border: 1px solid #d4ebe6; border-radius: 4px;
        gridline-color: #eaf7f4;
        font-family: "Microsoft YaHei"; font-size: 10pt;
    }
    QTableWidget::item { padding: 4px 6px; }
    QTableWidget::item:selected { background-color: #e3f7f3; color: #0d3b38; }
    QHeaderView::section {
        background-color: #e9f9f7; color: #0d3b38; border: none;
        border-right: 1px solid #e0f1ed; border-bottom: 1px solid #cfe9e4;
        padding: 6px; font-family: "Microsoft YaHei"; font-size: 10pt;
    }
    QGroupBox {
        border: 1px solid #d4ebe6; border-radius: 4px; margin-top: 12px;
        padding-top: 10px; color: #0d3b38; background-color: #ffffff;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
    QCheckBox { color: #0d3b38; spacing: 6px; }
    QMenuBar { background-color: transparent; color: #0d3b38; border-bottom: 1px solid #d4ebe6; }
    QMenuBar::item { padding: 5px 10px; background: transparent; }
    QMenuBar::item:selected { background-color: #d9f4ef; }
    QMenu { background-color: #ffffff; border: 1px solid #cfe9e4; padding: 2px; }
    QMenu::item { padding: 6px 22px; border-radius: 2px; }
    QMenu::item:selected { background-color: #d9f4ef; color: #0d3b38; }
    QStatusBar { background-color: transparent; color: #0d3b38; border-top: 1px solid #d4ebe6; }
    QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
    QScrollBar::handle:vertical { background: #a7dcd4; border-radius: 3px; min-height: 28px; }
    QScrollBar::handle:vertical:hover { background: #8fd5cc; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
    QScrollBar::handle:horizontal { background: #a7dcd4; border-radius: 3px; min-width: 28px; }
    QScrollBar::handle:horizontal:hover { background: #8fd5cc; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
    QSplitter::handle { background-color: #d4ebe6; }
    QProgressDialog { background-color: #ffffff; }
"""


# 像素粒子装饰用色（与主色同色系）
PIXEL_COLORS = ("#81D8D0", "#82D9A5", "#82B6D9")


def paint_soft_gradient(painter: QPainter, rect: QRect, phase: float):
    """三种主题色光斑缓慢移动、叠加混合的柔和渐变背景。"""
    painter.fillRect(rect, QColor("#f4fcfa"))
    w = max(1, rect.width())
    h = max(1, rect.height())
    spots = (
        (0.25, 0.25, 0.0, "#81D8D0"),
        (0.78, 0.20, 1.9, "#82D9A5"),
        (0.62, 0.78, 3.4, "#82B6D9"),
        (0.15, 0.75, 4.7, "#81D8D0"),
        (0.50, 0.50, 2.6, "#82D9A5"),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for fx, fy, offset, hex_color in spots:
        angle = phase * 0.45 + offset
        cx = rect.left() + w * (fx + 0.10 * math.cos(angle))
        cy = rect.top() + h * (fy + 0.10 * math.sin(angle * 0.9))
        radius = max(w, h) * 0.72
        gradient = QRadialGradient(cx, cy, radius)
        inner = QColor(hex_color)
        inner.setAlpha(100)
        outer = QColor(hex_color)
        outer.setAlpha(0)
        gradient.setColorAt(0.0, inner)
        gradient.setColorAt(1.0, outer)
        painter.setBrush(QBrush(gradient))
        painter.drawRect(rect)


class PixelBackdrop(QWidget):
    """整窗流动渐变背景（慢速颜色循环）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        self._phase += 0.06
        self.update()
        win = self.window()
        if win is not self:
            win.update()

    def showEvent(self, event):
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_soft_gradient(painter, self.rect(), self._phase)
        painter.end()


class ChapterItemDelegate(QStyledItemDelegate):
    """勾选状态由委托绘制：全选/框选只改数据，视图刷新一次，避免卡死。"""

    def __init__(self, dialog):
        super().__init__(dialog.table)
        self.dialog = dialog

    def paint(self, painter, option, index):
        infos = self.dialog.chapter_infos
        row = index.row()
        checked = 0 <= row < len(infos) and infos[row].checked
        if checked:
            painter.fillRect(option.rect.adjusted(1, 1, -1, -1), QColor("#e3f7f3"))
        super().paint(painter, option, index)
        if checked and index.column() == self.dialog.COL_SEL:
            painter.drawText(option.rect, Qt.AlignmentFlag.AlignCenter, "✓")


class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules = []
        
        header_format = QTextCharFormat()
        header_format.setForeground(QColor("#0d3b38"))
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
        code_format.setForeground(QColor("#c2255c"))
        code_format.setFontFamily("Consolas")
        self.rules.append((re.compile(r'`(.+?)`'), code_format))
        
        link_format = QTextCharFormat()
        link_format.setForeground(QColor("#1971c2"))
        link_format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
        self.rules.append((re.compile(r'\[(.+?)\]\((.+?)\)'), link_format))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class ChapterInfo:
    def __init__(self, text: str, line_num: int):
        self.text = text
        self.original_text = text  # original line as-is, including any leading #
        self.line_num = line_num
        self.checked = False
        self.level = 2  # target heading level (editable), 0 = body (no #)
        self.current_level = 0  # existing heading level based on # count
        self.category = ""


class RubberTableWidget(QTableWidget):
    """左键拖拽=框选选中，右键拖拽=框选取消；左键单击=切换该行；右键单击=菜单。"""

    rectSelected = pyqtSignal(QRect, bool)  # (viewport rect, 是否选中)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._rubber = QRubberBand(QRubberBand.Shape.Rectangle, self.viewport())
        self._rubber.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._rubber.setStyleSheet(
            "QRubberBand { border: 1px dashed #82D9A5;"
            " background-color: rgba(130, 217, 165, 40); }")
        self._dragging = False
        self._start = QPoint()
        self._button = None

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            self._dragging = True
            self._button = event.button()
            self._start = event.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            if not self._rubber.isVisible():
                if (event.pos() - self._start).manhattanLength() > 3:
                    self._rubber.setGeometry(QRect(self._start, QSize()))
                    self._rubber.show()
            if self._rubber.isVisible():
                self._rubber.setGeometry(QRect(self._start, event.pos()).normalized())
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging:
            self._dragging = False
            button = self._button
            self._button = None
            if self._rubber.isVisible():
                self._rubber.hide()
                rect = QRect(self._start, event.pos()).normalized()
                self.rectSelected.emit(rect, button == Qt.MouseButton.LeftButton)
                return
            if button == Qt.MouseButton.LeftButton:
                index = self.indexAt(event.pos())
                if index.isValid():
                    self.cellClicked.emit(index.row(), index.column())
                return
            if button == Qt.MouseButton.RightButton:
                self.customContextMenuRequested.emit(event.pos())
                return
            return
        super().mouseReleaseEvent(event)


class ChapterDialog(QDialog):
    """章节识别：默认按内置规则列出候选标题；筛选框里输入关键字或正则时，
    直接对全文逐行扫描，把匹配行拉进列表（不再受内置识别规则限制）。"""

    LEVELS = ['不限', 'H0', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6']

    # 常用正则公式：(菜单文字, 正则)
    QUICK_PATTERNS = [
        ("篇 / 卷 / 部", r"^第\s*[0-9一二三四五六七八九十百]+\s*[篇卷部集]"),
        ("章", r"^第\s*[0-9一二三四五六七八九十百]+\s*章"),
        ("节 / 课 / 讲", r"^第\s*[0-9一二三四五六七八九十百]+\s*[节课文讲]"),
        ("任意「第 x …」", r"^第\s*[0-9一二三四五六七八九十百]+\s*[篇卷部集章节回节课文讲]"),
        ("括号序号（一）", r"^[（(]\s*[0-9一二三四五六七八九十百]+\s*[)）]"),
        ("数字编号 1. / 1.2", r"^\d+(\.\d+)*[.、\s]"),
        ("中文序号 一、", r"^[一二三四五六七八九十百]+[、．.\s]"),
        ("英文章节 Chapter 1", r"^(Chapter|Section|Part|Article)\s+\d+"),
        ("已有 # 标题行", r"^#+\s+\S"),
        ("序言 / 结语 / 附录等", r"^(序言|前言|引言|结语|后记|编后记|附录|参考文献|致谢)"),
    ]

    COL_SEL, COL_CAT, COL_TEXT, COL_LEVEL, COL_PREVIEW = 0, 1, 2, 3, 4

    def __init__(self, mw=None):
        super().__init__(None)
        self.mw = mw
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint | Qt.WindowType.WindowSystemMenuHint)
        self.setWindowTitle("识别章节")
        self.setStyleSheet(GREEN_THEME)
        self.resize(880, 660)
        self.chapter_infos: List[ChapterInfo] = []
        self.filter_level = '不限'
        self.filter_text = ''
        self.show_all_rows = False
        self._full_text = ""
        self._bg_phase = 0.0
        self._bg_timer = QTimer(self)
        self._bg_timer.setInterval(200)
        self._bg_timer.timeout.connect(self._bg_tick)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(220)
        self._debounce.timeout.connect(self._reload_with_filter)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # 筛选行：关键字 / 正则 + 常用正则菜单 + 刷新
        search_bar = QHBoxLayout()
        search_bar.setSpacing(6)
        search_bar.addWidget(QLabel("筛选:"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(
            "输入关键字或正则，回车/停顿后扫描全文，如 第\\d+章、^第.{1,4}节（Ctrl+F 聚焦）")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self.on_filter_changed)
        self.filter_edit.returnPressed.connect(self._reload_with_filter)
        search_bar.addWidget(self.filter_edit, 1)

        quick_btn = QToolButton()
        quick_btn.setText("常用正则")
        quick_btn.setToolTip("点选现成的正则公式，直接填入筛选框")
        quick_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        quick_menu = QMenu(quick_btn)
        for label, pattern in self.QUICK_PATTERNS:
            act = QAction(label, quick_menu)
            act.setToolTip(pattern)
            act.triggered.connect(lambda _=False, p=pattern: self._apply_quick_pattern(p))
            quick_menu.addAction(act)
        quick_btn.setMenu(quick_menu)
        search_bar.addWidget(quick_btn)

        refresh_btn = QToolButton()
        refresh_btn.setText("刷新")
        refresh_btn.setToolTip("从主窗口重新读取最新文本")
        refresh_btn.clicked.connect(self.refresh_from_editor)
        search_bar.addWidget(refresh_btn)
        layout.addLayout(search_bar)

        # 现有层级（按已有 # 数量筛选）
        level_filter_layout = QHBoxLayout()
        level_filter_layout.setSpacing(4)
        level_filter_layout.addWidget(QLabel("现有层级:"))
        self.level_group = QButtonGroup(self)
        self.level_group.setExclusive(True)
        for lv in self.LEVELS:
            btn = QPushButton(lv)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, l=lv: self.on_level_filter(l))
            self.level_group.addButton(btn)
            level_filter_layout.addWidget(btn)
        self.level_group.buttons()[0].setChecked(True)  # 不限
        layout.addLayout(level_filter_layout)

        # 表格：选择 / 类别(隐藏) / 标题文本 / 级别 / 预览
        self.table = RubberTableWidget(0, 5)
        # 表格内容与正文一致，使用普通字体（界面其余部分仍是点阵体）
        table_font = QFont("Microsoft YaHei", 10)
        self.table.setFont(table_font)
        self.table.horizontalHeader().setFont(table_font)
        self.table.rectSelected.connect(self.on_rubber_select)
        self.table.setHorizontalHeaderLabels(["选择", "类别", "标题文本", "级别", "预览"])
        self.table.horizontalHeader().setSectionResizeMode(self.COL_SEL, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(self.COL_CAT, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(self.COL_TEXT, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(self.COL_LEVEL, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(self.COL_PREVIEW, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnHidden(self.COL_CAT, True)
        self.table.setItemDelegate(ChapterItemDelegate(self))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellClicked.connect(self.on_row_clicked)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.table.customContextMenuRequested.connect(self.on_context_menu)
        layout.addWidget(self.table, 1)

        btn_layout = QHBoxLayout()
        self.all_rows_cb = QCheckBox("全部行")
        self.all_rows_cb.setToolTip("勾选后列出全文所有非空行（含正文段落），方便自己挑标题")
        self.all_rows_cb.toggled.connect(self.on_show_all_rows)
        btn_layout.addWidget(self.all_rows_cb)
        btn_layout.addStretch(1)
        btn_layout.addWidget(QLabel("选中项统一设为:"))
        self.level_combo = QComboBox()
        for i in range(0, 7):
            self.level_combo.addItem(f"H{i}", i)
        self.level_combo.setCurrentIndex(1)  # default H1
        btn_layout.addWidget(self.level_combo)
        apply_level_btn = QPushButton("应用级别")
        apply_level_btn.clicked.connect(self.apply_level_to_checked)
        btn_layout.addWidget(apply_level_btn)
        layout.addLayout(btn_layout)

        button_box = QHBoxLayout()
        ok_btn = QPushButton("应用修改")
        ok_btn.setProperty("variant", "primary")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        button_box.addWidget(ok_btn)
        button_box.addWidget(cancel_btn)
        layout.addLayout(button_box)

        info_label = QLabel("默认只列出“像标题”的行；勾选「全部行」可列出全文所有非空行（含正文段落）。"
                            "筛选框支持关键字与正则，输入后直接扫描全文，匹配的行不论是否符合内置规则都会列出；"
                            "「现有层级」叠加过滤，“不限”表示不按层级筛。点“级别”列可逐行改层级，"
                            "勾选行后点“应用修改”才写回主页。")
        info_label.setStyleSheet("color: #0d3b38; padding: 4px;")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

    # ---------------------------------------------------------------- 筛选
    def _apply_quick_pattern(self, pattern: str):
        self.filter_edit.setText(pattern)
        self.filter_edit.setFocus()
        self._reload_with_filter()

    def on_filter_changed(self, text: str):
        self.filter_text = text.strip()
        self._debounce.start()

    def _reload_with_filter(self):
        if self._debounce.isActive():
            self._debounce.stop()
        self.load_chapters(self._full_text, self.filter_text or None, self.show_all_rows)

    def on_show_all_rows(self, checked: bool):
        self.show_all_rows = checked
        self._reload_with_filter()

    def on_level_filter(self, lv: str):
        self.filter_level = lv
        self.apply_filters()

    def apply_filters(self):
        first_match = None
        for r in range(self.table.rowCount()):
            info = self.chapter_infos[r]
            visible = self.filter_level == '不限' or f"H{info.current_level}" == self.filter_level
            self.table.setRowHidden(r, not visible)
            if visible and first_match is None:
                first_match = r
        if first_match is not None:
            self.table.scrollToItem(self.table.item(first_match, self.COL_TEXT))

    # ---------------------------------------------------------------- 扫描 / 装载
    def load_chapters(self, text: str, pattern: Optional[str] = None,
                      show_all: bool = False):
        self._full_text = text
        self.chapter_infos = []
        lines = text.splitlines()

        rx = None
        if pattern:
            try:
                rx = re.compile(pattern, re.IGNORECASE)
            except re.error:
                rx = None  # 非法正则退化为普通包含匹配

        for line_num, line in enumerate(lines, 1):
            stripped = line.lstrip()
            if not stripped:
                continue
            m = re.match(r'^(#+)\s*(.*)$', stripped)
            if m:
                current_level = len(m.group(1))
                content = m.group(2)
            else:
                current_level = 0
                content = stripped.strip()
            if not content:
                continue

            if pattern:
                # 关键：筛选时对全文每一行做关键字/正则匹配，不再依赖内置规则
                if rx is not None:
                    hit = rx.search(content) is not None
                else:
                    hit = pattern.lower() in content.lower()
                if not hit:
                    continue
                res = self.analyze_line(content)
                cat = res[0] if res else ''
            elif show_all:
                # 全部行：不按内置规则过滤，列出全文所有非空行
                res = self.analyze_line(content)
                cat = res[0] if res else ''
            else:
                res = self.analyze_line(content)
                if not res:
                    continue
                cat, _suggested = res
                # 默认扫描时保持原有的“像标题”的保守过滤
                if len(content) > 50:
                    continue
                if any(p in content for p in '。！？；：'):
                    continue
                if re.search(r'\d+年|\d+月|\d+日|\d+倍|%', content):
                    continue

            info = ChapterInfo(content, line_num)
            info.original_text = stripped
            info.category = cat
            info.current_level = current_level
            info.level = current_level
            info.checked = False
            self.chapter_infos.append(info)

        self._fill_table()
        self.apply_filters()

    def _fill_table(self):
        table = self.table
        table.setUpdatesEnabled(False)
        try:
            table.clearContents()
            table.setRowCount(len(self.chapter_infos))
            for r, info in enumerate(self.chapter_infos):
                self._add_row(r, info)
        finally:
            table.setUpdatesEnabled(True)

    def _add_row(self, row: int, info: ChapterInfo):
        sel_item = QTableWidgetItem('')
        sel_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setItem(row, self.COL_SEL, sel_item)

        cat_item = QTableWidgetItem(info.category)
        self.table.setItem(row, self.COL_CAT, cat_item)

        text_item = QTableWidgetItem(info.original_text)
        text_item.setToolTip(info.original_text)
        self.table.setItem(row, self.COL_TEXT, text_item)

        lvl_item = QTableWidgetItem(f"H{info.level}")
        lvl_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        lvl_item.setToolTip("点击选择 H0~H6")
        self.table.setItem(row, self.COL_LEVEL, lvl_item)

        prev_item = QTableWidgetItem(self._preview_text(info.text, info.level))
        self.table.setItem(row, self.COL_PREVIEW, prev_item)

    def _paint_row(self, row: int):
        """勾选状态由委托绘制，这里只需请求重绘。"""
        self.table.viewport().update()

    def refresh_row(self, row: int):
        info = self.chapter_infos[row]
        lvl_item = self.table.item(row, self.COL_LEVEL)
        if lvl_item is not None:
            lvl_item.setText(f"H{info.level}")
        prev_item = self.table.item(row, self.COL_PREVIEW)
        if prev_item is not None:
            prev_item.setText(self._preview_text(info.text, info.level))
        self._paint_row(row)

    def refresh_preview(self, row: int):
        self.refresh_row(row)

    def on_level_changed(self, row: int):
        self.refresh_row(row)

    def _preview_text(self, text: str, level: int) -> str:
        if level and level > 0:
            return ('#' * level) + ' ' + text
        return text

    # ---------------------------------------------------------------- 交互
    def on_row_clicked(self, row: int, column: int):
        if column == self.COL_LEVEL:
            self._show_level_menu(row)
            return
        if column == self.COL_PREVIEW:
            return
        info = self.chapter_infos[row]
        info.checked = not info.checked
        self._paint_row(row)

    def _show_level_menu(self, row: int):
        info = self.chapter_infos[row]
        menu = QMenu(self)
        for i in range(7):
            act = menu.addAction(f"H{i}")
            act.setCheckable(True)
            act.setChecked(i == info.level)
        chosen = menu.exec(QCursor.pos())
        if chosen is not None:
            info.level = menu.actions().index(chosen)
            self.refresh_row(row)

    def set_all_checked(self, state: bool):
        self.table.setUpdatesEnabled(False)
        try:
            for r in range(self.table.rowCount()):
                if self.table.isRowHidden(r):
                    continue
                self.chapter_infos[r].checked = state
            self.table.viewport().update()
        finally:
            self.table.setUpdatesEnabled(True)

    def apply_level_to_checked(self):
        lvl = self.level_combo.currentData()
        self.table.setUpdatesEnabled(False)
        try:
            for r in range(self.table.rowCount()):
                if self.chapter_infos[r].checked:
                    self.chapter_infos[r].level = lvl
                    self.refresh_row(r)
        finally:
            self.table.setUpdatesEnabled(True)

    def on_context_menu(self, pos):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        row = index.row()
        menu = QMenu(self)
        locate_action = menu.addAction("在主页定位原文")
        menu.addSeparator()
        all_action = menu.addAction("全选")
        none_action = menu.addAction("全不选")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == locate_action:
            self.locate_in_editor(row)
        elif chosen == all_action:
            self.set_all_checked(True)
        elif chosen == none_action:
            self.set_all_checked(False)

    def on_rubber_select(self, rect: QRect, select: bool):
        """左键框选=选中扫过的行；右键框选=取消扫过的行。"""
        self.table.setUpdatesEnabled(False)
        try:
            for r in range(self.table.rowCount()):
                if self.table.isRowHidden(r):
                    continue
                top = self.table.rowViewportPosition(r)
                h = self.table.rowHeight(r)
                if rect.top() <= top + h and rect.bottom() >= top:
                    self.chapter_infos[r].checked = select
            self.table.viewport().update()
        finally:
            self.table.setUpdatesEnabled(True)

    def locate_in_editor(self, row: int):
        info = self.chapter_infos[row]
        mw = self.mw
        if not isinstance(mw, MainWindow):
            return
        editor = mw.editor
        doc = editor.document()
        target = info.text.strip()
        if not target:
            return
        start_pos = 0
        hint = doc.findBlockByLineNumber(max(info.line_num - 1, 0))
        if hint.isValid():
            start_pos = hint.position()
        start_cursor = QTextCursor(doc)
        start_cursor.setPosition(start_pos)
        found = doc.find(target, start_cursor, QTextDocument.FindFlag(0))
        if found.isNull():
            found = doc.find(target, QTextCursor(doc), QTextDocument.FindFlag(0))
        if found.isNull():
            mw.status.showMessage(f"未找到：{info.text}")
            return
        found.select(QTextCursor.SelectionType.LineUnderCursor)
        editor.setTextCursor(found)
        editor.ensureCursorVisible()
        editor.setFocus()
        mw.raise_()
        mw.activateWindow()
        mw.status.showMessage(f"已定位到第 {info.line_num} 行：{info.text}")

    # ---------------------------------------------------------------- 识别规则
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
        m = re.match(r'^[0-9]+\s*[.、]\s*(?!\d)', s)
        if m:
            return ('序号', 2)

        m = re.match(r'^(Part|Chapter|Section|Article)\s+[0-9]+', s, re.IGNORECASE)
        if m:
            chapter_type = m.group(1).lower()
            if chapter_type == 'part':
                return ('篇/卷/部', 1)
            elif chapter_type == 'chapter':
                return ('章', 2)
            elif chapter_type == 'section':
                return ('节/课', 3)
            elif chapter_type == 'article':
                return ('序号', 4)

        m = re.match(r'^[0-9]+\.[\s]+', s)
        if m:
            return ('序号', 2)
        m = re.match(r'^[A-Z][.][\s]+', s)
        if m:
            return ('序号', 2)
        if re.match(r'^[一-龥A-Za-z]', s) and re.search(r'[0-9零一二三四五六七八九十百千万亿]', s):
            return ('序号', 2)
        return None

    def _bg_tick(self):
        self._bg_phase += 0.06
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_soft_gradient(painter, self.rect(), self._bg_phase)
        painter.end()

    def showEvent(self, event):
        self._bg_timer.start()
        super().showEvent(event)

    def closeEvent(self, event):
        self._debounce.stop()
        self._bg_timer.stop()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier
                and event.key() == Qt.Key.Key_F):
            self.filter_edit.setFocus()
            self.filter_edit.selectAll()
            event.accept()
            return
        super().keyPressEvent(event)

    def refresh_from_editor(self):
        """从主窗口重新读取文本；只有内容变化时才重新加载。"""
        if not isinstance(self.mw, MainWindow):
            return
        text = self.mw.editor.toPlainText()
        if text == self._full_text:
            return
        self.load_chapters(text, self.filter_text or None, self.show_all_rows)

    def get_selected_chapters(self):
        """Rows to apply: explicitly checked, OR whose level differs from the original."""
        result = []
        for info in self.chapter_infos:
            if info.checked or info.level != info.current_level:
                result.append(info)
        return result


class MergeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(None)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint | Qt.WindowType.WindowSystemMenuHint)
        self.setWindowTitle("合并 Markdown 文档")
        self.setStyleSheet(GREEN_THEME)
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
                border: 2px dashed #81D8D0;
                border-radius: 0px;
                background-color: #f4fffd;
                min-height: 80px;
            }
            QWidget#dropArea:hover {
                border-color: #2f9e8f;
                background-color: #e2faf6;
            }
        """)
        self.drop_area.setObjectName("dropArea")
        drop_layout = QVBoxLayout(self.drop_area)
        drop_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_label = QLabel("将文件拖拽至此\n或点击「添加文件」")
        self.drop_label.setStyleSheet("color: #5c7a77; font-size: 12px;")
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
        merge_btn.setProperty("variant", "primary")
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
    """主编辑区：支持拖入文件打开；右键 = 直接取消全部选择。"""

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

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            cursor = self.textCursor()
            cursor.clearSelection()
            self.setTextCursor(cursor)
            event.accept()
            return
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_file: Optional[str] = None
        self._suppress_geo_save = True
        self._first_show = True
        self.setup_ui()
        self.apply_theme()
        geo = load_window_geometry()
        if geo:
            self.restoreGeometry(QByteArray.fromHex(geo.encode("utf-8")))
        self._suppress_geo_save = False

    def _default_size(self):
        """默认窗口尺寸：屏幕可用区域的 85%，上限 1100×780。"""
        screen = self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        if area is None:
            return 1100, 780
        width = min(1100, max(720, int(area.width() * 0.85)))
        height = min(780, max(520, int(area.height() * 0.85)))
        return width, height

    def _center_on_screen(self):
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(area.x() + (area.width() - self.width()) // 2,
                  area.y() + (area.height() - self.height()) // 2)

    def showEvent(self, event):
        super().showEvent(event)
        # 上次退出时若是最大化，这里恢复成普通窗口，避免一打开就像全屏
        if self._first_show:
            self._first_show = False
            if self.isMaximized():
                self.showNormal()

    def _save_geometry(self):
        hex_str = bytes(self.saveGeometry().toHex()).decode("ascii")
        save_window_geometry(hex_str)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._suppress_geo_save:
            self._save_geometry()

    def moveEvent(self, event):
        super().moveEvent(event)
        if not self._suppress_geo_save:
            self._save_geometry()

    def restore_default_size(self):
        self._suppress_geo_save = True
        width, height = self._default_size()
        self.resize(width, height)
        self._center_on_screen()
        self._suppress_geo_save = False
        clear_window_geometry()

    def paintEvent(self, event):
        painter = QPainter(self)
        central = self.centralWidget()
        phase = getattr(central, "_phase", 0.0)
        paint_soft_gradient(painter, self.rect(), phase)
        painter.end()

    def setup_ui(self):
        self.setWindowTitle(f"Markdown 编辑器 {APP_VERSION}")
        width, height = self._default_size()
        self.resize(width, height)
        self._center_on_screen()
        self.setAcceptDrops(True)

        central = PixelBackdrop()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        self.create_toolbar(layout)

        self.editor = MarkdownTextEdit(self)
        # 正文用 Consolas（英文）+ 微软雅黑（中文），不跟随界面的点阵字体
        font = QFont("Consolas", 12)
        font.setStyleHint(QFont.StyleHint.Monospace)
        try:
            font.setFamilies(["Consolas", "Microsoft YaHei"])
        except AttributeError:
            pass
        self.editor.setFont(font)
        self.editor.setPlaceholderText(
            "把 .md / .txt 文件拖进来，或用「文件 → 导入」打开…\n右键拖拽可整段框选。")
        self.highlighter = MarkdownHighlighter(self.editor.document())
        layout.addWidget(self.editor, 1)

        self.create_menu()
        self.create_statusbar(layout)

    def create_toolbar(self, parent_layout):
        toolbar = QToolBar()
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setMovable(False)
        parent_layout.addWidget(toolbar)

        clear_btn = QPushButton("清除标题")
        clear_btn.setToolTip("移除全部 # 标题标记")
        clear_btn.clicked.connect(self.clear_headings)
        toolbar.addWidget(clear_btn)

        heading_btn = QToolButton()
        heading_btn.setText("添加标题")
        heading_btn.setToolTip("为选中行/当前行设置标题层级")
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

        chapter_btn = QPushButton("识别章节")
        chapter_btn.setToolTip("打开章节识别面板，批量调整标题层级（支持拖拽框选）")
        chapter_btn.clicked.connect(self.detect_chapters)
        toolbar.addWidget(chapter_btn)

        find_btn = QToolButton()
        find_btn.setText("查找")
        find_btn.setToolTip("查找 / 替换（支持正则）")
        find_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        find_menu = QMenu(find_btn)
        act_find = QAction("查找", find_menu)
        act_find.triggered.connect(lambda: self.open_find_replace(False))
        find_menu.addAction(act_find)
        act_rep = QAction("替换", find_menu)
        act_rep.triggered.connect(lambda: self.open_find_replace(True))
        find_menu.addAction(act_rep)
        find_btn.setMenu(find_menu)
        toolbar.addWidget(find_btn)

        toolbar.addSeparator()

        merge_btn = QPushButton("合并文档")
        merge_btn.setToolTip("按顺序上下拼接多个 MD 文件")
        merge_btn.clicked.connect(self.merge_documents)
        toolbar.addWidget(merge_btn)

    def create_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件(&F)")

        new_action = QAction("新建(&N)", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self.new_document)
        file_menu.addAction(new_action)

        import_action = QAction("打开(&O)", self)
        import_action.setShortcut(QKeySequence.StandardKey.Open)
        import_action.triggered.connect(self.import_file)
        file_menu.addAction(import_action)

        save_action = QAction("保存(&S)", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self.save_file)
        file_menu.addAction(save_action)

        export_action = QAction("另存为(&A)", self)
        export_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        export_action.triggered.connect(self.export_file)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction("退出(&Q)", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        edit_menu = menubar.addMenu("编辑(&E)")
        act_find = QAction("查找(&F)", self)
        act_find.setShortcut(QKeySequence.StandardKey.Find)
        act_find.triggered.connect(lambda: self.open_find_replace(False))
        edit_menu.addAction(act_find)
        act_replace = QAction("替换(&H)", self)
        act_replace.setShortcut(QKeySequence("Ctrl+H"))
        act_replace.triggered.connect(lambda: self.open_find_replace(True))
        edit_menu.addAction(act_replace)

        settings_menu = menubar.addMenu("设置(&O)")
        reset_size_action = QAction("恢复窗口尺寸", self)
        reset_size_action.triggered.connect(self.restore_default_size)
        settings_menu.addAction(reset_size_action)

    def create_statusbar(self, parent_layout):
        self.status = QStatusBar()
        self.status.setSizeGripEnabled(False)
        self.status.setStyleSheet("QStatusBar { background: transparent; }")
        self.status.showMessage("就绪 · 拖入文件即可开始")
        parent_layout.addWidget(self.status)

    def apply_theme(self):
        self.setStyleSheet(GREEN_THEME)
    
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
        self._chapter_dlg = dialog
        dialog.load_chapters(text)
        # Non-modal: keep main window usable so "定位原文" can show it
        dialog.accepted.connect(
            lambda: self._apply_chapter_dialog(dialog, self.editor.toPlainText())
        )
        dialog.show()

    def _apply_chapter_dialog(self, dialog: "ChapterDialog", text: str):
        infos = dialog.get_selected_chapters()
        if not infos:
            self.status.showMessage("未选择任何章节")
            return
        items = [(info.line_num, info.text, info.level) for info in infos]
        self.apply_chapter_markings(text, items)
        self.status.showMessage(f"已应用 {len(items)} 个章节标记")
    
    def apply_chapter_markings(self, current_text: str, items):
        """Apply heading markings against the CURRENT editor text.

        items: list of (line_num, content_without_hash, level).
        Primary定位用对话框打开时的原始行号（line_num，1-based），这样内容
        完全相同的多行也能各自独立修改。若该行内容已被用户改动（对不上），
        则回退为按内容匹配，并跳过已修改过的行，避免重复命中同一处。"""
        lines = current_text.splitlines()
        new_lines = list(lines)
        consumed = set()  # 已被修改的行索引，回退匹配时跳过

        # 先按原始行号定位（能精确区分内容相同的不同位置）
        for line_num, content, level in items:
            applied = False
            idx = line_num - 1
            if 0 <= idx < len(lines) and idx not in consumed:
                line = lines[idx]
                stripped = line.lstrip()
                m = re.match(r'^#+\s*(.*)$', stripped)
                base = m.group(1) if m else stripped
                if base == content:
                    leading = ' ' * (len(line) - len(stripped))
                    if level and level > 0:
                        new_lines[idx] = f"{leading}{'#' * level} {content}"
                    else:
                        new_lines[idx] = f"{leading}{content}"
                    consumed.add(idx)
                    applied = True
            if applied:
                continue
            # 回退：按内容匹配，跳过已修改过的行
            for i, line in enumerate(lines):
                if i in consumed:
                    continue
                stripped = line.lstrip()
                m = re.match(r'^#+\s*(.*)$', stripped)
                base = m.group(1) if m else stripped
                if base == content:
                    leading = ' ' * (len(line) - len(stripped))
                    if level and level > 0:
                        new_lines[i] = f"{leading}{'#' * level} {content}"
                    else:
                        new_lines[i] = f"{leading}{content}"
                    consumed.add(i)
                    break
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
        dialog = MergeDialog()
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
    
    

    def open_find_replace(self, replace_mode=False):
        launch_find_replace(self.editor, self, replace_mode)

    def keyPressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            key = event.key()
            if key == Qt.Key.Key_F:
                self.open_find_replace(False)
                event.accept()
                return
            if key == Qt.Key.Key_H:
                self.open_find_replace(True)
                event.accept()
                return
        super().keyPressEvent(event)


class FindReplacePanel(QDialog):
    """查找 / 替换面板：普通文本查找，勾选「正则」后按正则搜索与替换。"""
    def __init__(self, editor, parent=None, replace_mode=False):
        super().__init__(None)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint | Qt.WindowType.WindowSystemMenuHint)
        self.editor = editor
        self.setWindowTitle("查找" if not replace_mode else "查找和替换")
        self.setStyleSheet(GREEN_THEME)
        self.resize(480, 220 if replace_mode else 190)
        layout = QVBoxLayout(self)

        h1 = QHBoxLayout()
        h1.addWidget(QLabel("查找内容:"))
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("支持普通文本；勾选下方「正则」后按正则表达式匹配")
        h1.addWidget(self.find_edit)
        layout.addLayout(h1)

        self.replace_edit = QLineEdit()
        if replace_mode:
            h2 = QHBoxLayout()
            h2.addWidget(QLabel("替换为:"))
            h2.addWidget(self.replace_edit)
            layout.addLayout(h2)

        opt = QHBoxLayout()
        self.regex_cb = QCheckBox("正则表达式")
        self.case_cb = QCheckBox("区分大小写")
        opt.addWidget(self.regex_cb)
        opt.addWidget(self.case_cb)
        opt.addStretch(1)
        layout.addLayout(opt)

        btn = QHBoxLayout()
        prev_btn = QPushButton("查找上一个")
        prev_btn.clicked.connect(self.find_prev)
        btn.addWidget(prev_btn)
        find_btn = QPushButton("查找下一个")
        find_btn.clicked.connect(self.find_next)
        btn.addWidget(find_btn)
        if replace_mode:
            rep_btn = QPushButton("替换")
            rep_btn.clicked.connect(self.replace_one)
            btn.addWidget(rep_btn)
            all_btn = QPushButton("全部替换")
            all_btn.clicked.connect(self.replace_all)
            btn.addWidget(all_btn)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        btn.addWidget(close_btn)
        layout.addLayout(btn)

        self.find_edit.setFocus()
        self.find_edit.returnPressed.connect(self.find_next)

    # ------------------------------------------------------------ 内部工具
    def _flags(self):
        f = QTextDocument.FindFlag(0)
        if self.case_cb.isChecked():
            f |= QTextDocument.FindFlag.FindCaseSensitively
        return f

    def _regex(self):
        """构造 QRegularExpression；语法非法时返回 None。"""
        rx = QRegularExpression(self.find_edit.text())
        if not rx.isValid():
            return None
        if not self.case_cb.isChecked():
            rx.setPatternOptions(
                rx.patternOptions() | QRegularExpression.PatternOption.CaseInsensitiveOption)
        return rx

    def _warn_invalid_regex(self):
        QMessageBox.warning(self, "正则表达式", "正则表达式无效，请检查语法后再试。")

    def find_next(self):
        text = self.find_edit.text()
        if not text:
            return
        doc = self.editor.document()
        cur = self.editor.textCursor()
        if cur.hasSelection():
            cur.setPosition(cur.selectionEnd())
        if self.regex_cb.isChecked():
            rx = self._regex()
            if rx is None:
                self._warn_invalid_regex()
                return
            found = doc.find(rx, cur, QTextDocument.FindFlag(0))
            if found.isNull():
                found = doc.find(rx, QTextCursor(doc), QTextDocument.FindFlag(0))
            if not found.isNull() and found.selectionStart() == found.selectionEnd():
                # 零宽匹配：向后挪一格继续找，避免原地打转
                nxt = QTextCursor(doc)
                nxt.setPosition(min(found.selectionStart() + 1, doc.characterCount() - 1))
                found = doc.find(rx, nxt, QTextDocument.FindFlag(0))
                if found.isNull():
                    found = doc.find(rx, QTextCursor(doc), QTextDocument.FindFlag(0))
        else:
            found = doc.find(text, cur, self._flags())
            if found.isNull():
                found = doc.find(text, QTextCursor(doc), self._flags())
        if found.isNull():
            QMessageBox.information(self, "查找", "找不到匹配的内容。")
            return
        self.editor.setTextCursor(found)
        self.editor.ensureCursorVisible()
        self.raise_()
        self.activateWindow()

    def find_prev(self):
        text = self.find_edit.text()
        if not text:
            return
        doc = self.editor.document()
        cur = self.editor.textCursor()
        if cur.hasSelection():
            cur.setPosition(cur.selectionStart())
        flags = self._flags() | QTextDocument.FindFlag.FindBackward
        if self.regex_cb.isChecked():
            rx = self._regex()
            if rx is None:
                self._warn_invalid_regex()
                return
            found = doc.find(rx, cur, flags)
            if found.isNull():
                end = QTextCursor(doc)
                end.movePosition(QTextCursor.MoveOperation.End)
                found = doc.find(rx, end, flags)
        else:
            found = doc.find(text, cur, flags)
            if found.isNull():
                end = QTextCursor(doc)
                end.movePosition(QTextCursor.MoveOperation.End)
                found = doc.find(text, end, flags)
        if found.isNull():
            QMessageBox.information(self, "查找", "找不到匹配的内容。")
            return
        self.editor.setTextCursor(found)
        self.editor.ensureCursorVisible()
        self.raise_()
        self.activateWindow()

    def _selection_matches(self):
        cur = self.editor.textCursor()
        if not cur.hasSelection():
            return False
        selected = cur.selectedText()
        text = self.find_edit.text()
        if self.regex_cb.isChecked():
            rx = self._regex()
            if rx is None:
                return False
            m = rx.match(selected)
            if not m.hasMatch():
                return False
            try:
                return m.capturedLength() == len(selected)
            except AttributeError:
                return m.captured(0) == selected
        if self.case_cb.isChecked():
            return selected == text
        return selected.lower() == text.lower()

    @staticmethod
    def _expand_replacement(repl: str, selected: str, rx) -> str:
        """把替换串里的 \\1/$1 反向引用展开成捕获组内容（Qt 正则）。"""
        m = rx.match(selected)
        if not m.hasMatch():
            return repl
        out = []
        i = 0
        n = len(repl)
        while i < n:
            ch = repl[i]
            if ch in ('\\', '$') and i + 1 < n and repl[i + 1].isdigit():
                idx = int(repl[i + 1])
                if idx == 0 or idx <= m.lastCapturedIndex():
                    out.append(m.captured(idx))
                    i += 2
                    continue
            out.append(ch)
            i += 1
        return ''.join(out)

    def replace_one(self):
        if not self.find_edit.text():
            return
        if self._selection_matches():
            cur = self.editor.textCursor()
            repl = self.replace_edit.text()
            if self.regex_cb.isChecked():
                rx = self._regex()
                if rx is not None:
                    repl = self._expand_replacement(repl, cur.selectedText(), rx)
            cur.insertText(repl)
            self.find_next()
        else:
            self.find_next()
        self.raise_()
        self.activateWindow()

    def replace_all(self):
        text = self.find_edit.text()
        if not text:
            return
        doc = self.editor.document()
        count = 0
        repl = self.replace_edit.text()
        if self.regex_cb.isChecked():
            rx = self._regex()
            if rx is None:
                self._warn_invalid_regex()
                return
            cur = QTextCursor(doc)
            while True:
                found = doc.find(rx, cur, QTextDocument.FindFlag(0))
                if found.isNull():
                    break
                start, end = found.selectionStart(), found.selectionEnd()
                if start == end:  # 零宽匹配跳过，避免死循环
                    cur.setPosition(min(start + 1, doc.characterCount() - 1))
                    if cur.position() >= doc.characterCount() - 1:
                        break
                    continue
                found.insertText(self._expand_replacement(repl, found.selectedText(), rx))
                count += 1
                cur.setPosition(found.position())
        else:
            flags = self._flags()
            cur = QTextCursor(doc)
            while True:
                found = doc.find(text, cur, flags)
                if found.isNull():
                    break
                found.insertText(repl)
                count += 1
                cur.setPosition(found.position())
        QMessageBox.information(self, "替换", f"已替换 {count} 处。")
        self.editor.setTextCursor(QTextCursor(doc))
        self.raise_()
        self.activateWindow()


def launch_find_replace(editor, parent=None, replace_mode=False):
    """Open the find/replace dialog targeting any QTextEdit (works from any window)."""
    # 如果已经存在查找面板，先关闭它
    if hasattr(parent, '_find_replace_panel') and parent._find_replace_panel:
        parent._find_replace_panel.close()
        parent._find_replace_panel = None
    
    # 创建新的查找面板
    panel = FindReplacePanel(editor, parent, replace_mode)
    panel.show()
    parent._find_replace_panel = panel


# 本地安装的“精品点阵体9×9 1.5”（简中家族名）；找不到时回退微软雅黑
UI_FONT_CANDIDATES = (
    "精品点阵体9×9 1.5 R",
    "精品点阵体9×9 1.5",
    "BoutiqueBitmap9x9 1.5 R",
    "BoutiqueBitmap9x9 1.5",
    "精品点阵体9×9 1.5 B",
)


UI_FONT_FILE = os.path.join(
    os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts",
    "BoutiqueBitmap9x9_1.5.ttf")


def pick_ui_font() -> Tuple[str, int]:
    """返回 (家族名, 字号)：点阵字体用 9 号，回退字体用 10 号。

    先查系统已注册字体；若没注册，就把用户字体目录里的 ttf 直接加载进来，
    这样即使字体只是放在 Windows/Fonts 目录、打包后的 exe 也能正常显示。
    """
    try:
        families = set(QFontDatabase.families())
    except Exception:
        families = set()
    for name in UI_FONT_CANDIDATES:
        if name in families:
            return name, 9
    try:
        if os.path.exists(UI_FONT_FILE):
            font_id = QFontDatabase.addApplicationFont(UI_FONT_FILE)
            if font_id >= 0:
                loaded = QFontDatabase.applicationFontFamilies(font_id)
                if loaded:
                    return loaded[0], 9
    except Exception:
        pass
    return "Microsoft YaHei", 10


def resource_path(relative: str) -> str:
    """Locate a bundled resource, works both in source and in PyInstaller exe."""
    import sys
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative)


# Window geometry persistence (per user, stored in the user's home directory)
def _config_path() -> str:
    return os.path.join(os.path.expanduser("~"), "md_editor_config.json")


def load_window_geometry() -> Optional[str]:
    try:
        with open(_config_path(), "r", encoding="utf-8") as f:
            return json.load(f).get("geometry")
    except Exception:
        return None


def save_window_geometry(hex_str: str):
    try:
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump({"geometry": hex_str}, f)
    except Exception:
        pass


def clear_window_geometry():
    try:
        os.remove(_config_path())
    except Exception:
        pass


def main():
    app = QApplication(sys.argv)
    font_family, font_size = pick_ui_font()
    app.setFont(QFont(font_family, font_size))

    # Window icon (also covers the running window title bar / taskbar)
    icon_path = resource_path("app_icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()