import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QTextEdit, QVBoxLayout, QWidget, QPushButton, QDialog, QListWidget, QLabel, QHBoxLayout, QComboBox, QAbstractButton, QCheckBox
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

app = QApplication(sys.argv)

# Create a test main window
window = QMainWindow()
window.resize(800, 600)

# Test content WITHOUT # markers - pure chapter text
text = '''第一章 介绍
这是第一章的内容。

第1.1节 背景
一些背景信息。

第二章 正文
这是第二章的内容。

第2.1节 内容
更多内容。

第三章 总结
总结部分。
'''

editor = QTextEdit()
editor.setPlainText(text)
window.setCentralWidget(editor)

# Now test the chapter detection
sys.path.insert(0, r'G:\WORK\vibecoding\md编辑')
from main import ChapterDialog

dialog = ChapterDialog(window)
dialog.load_chapters(text)
print(f'Found {dialog.list_widget.count()} chapter markers in list')
for i in range(dialog.list_widget.count()):
    item = dialog.list_widget.item(i)
    widget = dialog.list_widget.itemWidget(item)
    chapter_info = item.data(Qt.ItemDataRole.UserRole) if item else None
    if chapter_info:
        print(f'  Line {chapter_info.line_num}: {chapter_info.text[:50]}...')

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