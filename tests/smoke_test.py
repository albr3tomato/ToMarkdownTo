# -*- coding: utf-8 -*-
"""离屏冒烟测试（无需真实桌面）。

运行：
    py -3 tests/smoke_test.py

覆盖：字体选择、章节全文正则筛选、全部行、左右键框选语义、
全选性能、查找替换正则（含反向引用）、背景绘制。
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMessageBox  # noqa: E402
from PyQt6.QtCore import Qt, QPoint  # noqa: E402
from PyQt6.QtGui import QFont, QPixmap, QPainter  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

# 离屏环境下 QMessageBox.exec 会阻塞，统一打桩
QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
QMessageBox.critical = staticmethod(lambda *a, **k: None)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)


def visible_rows(dialog):
    return [dialog.chapter_infos[r].text for r in range(dialog.table.rowCount())
            if not dialog.table.isRowHidden(r)]


def main_test():
    app = QApplication([])
    family, size = main.pick_ui_font()
    print("UI 字体:", family, size)
    app.setFont(QFont(family, size))

    text = "\n".join(f"第{i}章 测试标题" for i in range(1, 21)) + "\n结语\n正文一段话。"
    w = main.MainWindow()
    w.editor.setPlainText(text)
    w.show()
    app.processEvents()

    d = main.ChapterDialog(w)
    d.load_chapters(text)
    d.show()
    app.processEvents()
    assert d.table.rowCount() >= 20, d.table.rowCount()

    # 1) 全文正则扫描
    d.filter_edit.setText(r"^第\d+章")
    d._reload_with_filter()
    rows = visible_rows(d)
    assert len(rows) == 20 and all("章" in t for t in rows), rows

    # 2) 全部行（含“结语”“正文”）
    d.filter_edit.setText("")
    d._reload_with_filter()
    d.all_rows_cb.setChecked(True)
    rows = visible_rows(d)
    assert "结语" in rows and "正文一段话。" in rows, rows
    d.all_rows_cb.setChecked(False)

    # 3) 层级筛选
    d.on_level_filter("H0")
    assert all(d.chapter_infos[r].current_level == 0 for r in range(d.table.rowCount())
               if not d.table.isRowHidden(r))
    d.on_level_filter("不限")

    # 4) 左键框选=选中，右键框选=取消
    vp = d.table.viewport()
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, pos=QPoint(10, 4))
    QTest.mouseMove(vp, QPoint(400, 120))
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=QPoint(400, 120))
    app.processEvents()
    assert sum(i.checked for i in d.chapter_infos) > 0

    QTest.mousePress(vp, Qt.MouseButton.RightButton, pos=QPoint(10, 4))
    QTest.mouseMove(vp, QPoint(400, 120))
    QTest.mouseRelease(vp, Qt.MouseButton.RightButton, pos=QPoint(400, 120))
    app.processEvents()
    assert sum(i.checked for i in d.chapter_infos) == 0

    # 5) 8000 行全选性能（委托绘制应 <1s）
    big = "\n".join(f"第{i}章 标题{i}" for i in range(1, 8001))
    d2 = main.ChapterDialog(w)
    d2.load_chapters(big)
    t0 = time.time()
    d2.set_all_checked(True)
    cost = time.time() - t0
    print("8000 行全选耗时: %.3f s" % cost)
    assert cost < 1.0 and all(i.checked for i in d2.chapter_infos)

    # 6) 查找替换正则 + 反向引用
    w.editor.setPlainText("Chapter 1\nChapter 2\n")
    fp = main.FindReplacePanel(w.editor, w, True)
    fp.find_edit.setText(r"Chapter (\d+)")
    fp.replace_edit.setText(r"第\1章")
    fp.regex_cb.setChecked(True)
    fp.replace_all()
    assert w.editor.toPlainText() == "第1章\n第2章\n", repr(w.editor.toPlainText())

    # 7) 背景绘制
    pix = QPixmap(800, 500)
    t0 = time.time()
    p = QPainter(pix)
    main.paint_soft_gradient(p, pix.rect(), 0.5)
    p.end()
    print("背景绘制: %.1f ms" % ((time.time() - t0) * 1000))

    # 8) 主题与版本
    assert "#81D8D0" in main.GREEN_THEME
    assert main.APP_VERSION
    print("版本:", main.APP_VERSION)

    print("SMOKE OK")


if __name__ == "__main__":
    main_test()
