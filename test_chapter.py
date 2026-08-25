import sys
import re
from PyQt6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QWidget, QPushButton, QDialog, QListWidget, QLabel, QHBoxLayout, QComboBox, QAbstractButton, QCheckBox
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

app = QApplication(sys.argv)

# Create a test main window
window = QMainWindow()
window.resize(800, 600)

# Add some test content with chapter markers
text = '''# 第一章 介绍

## 第1.1节 背景

内容。

## 第二章 正文

### 第2.1节 内容

更多内容。

# 第三章 总结
'''

editor = QTextEdit()
editor.setPlainText(text)
window.setCentralWidget(editor)

# Now test the chapter detection - import from main
sys.path.insert(0, r'G:\WORK\vibecoding\md编辑')
from main import ChapterDialog

dialog = ChapterDialog(window)
dialog.load_chapters(text)
print(f'Found {dialog.list_widget.count()} chapter markers in list')

# Show the dialog
result = dialog.exec()
print(f'Dialog result: {result}')

if result:
    selected = dialog.get_selected_chapters()
    print(f'Applied {len(selected)} chapter markings')
    for line_num, level in selected:
        print(f'  Line {line_num}: H{level}')
else:
    print('Dialog cancelled')

window.close()
app.quit()
print('Test completed successfully')