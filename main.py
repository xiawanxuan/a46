import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from ui_layout import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    app.setStyleSheet("""
        QMainWindow {
            background-color: #f5f5f5;
        }
        QTreeWidget {
            background-color: #ffffff;
            alternate-background-color: #f0f4f8;
            border: 1px solid #d0d0d0;
            border-radius: 4px;
        }
        QTreeWidget::item:selected {
            background-color: #3d8ec9;
            color: white;
        }
        QGroupBox {
            font-weight: bold;
            border: 1px solid #c0c0c0;
            border-radius: 6px;
            margin-top: 8px;
            padding-top: 14px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
        QPushButton {
            background-color: #e8e8e8;
            border: 1px solid #b0b0b0;
            border-radius: 4px;
            padding: 5px 12px;
            min-height: 22px;
        }
        QPushButton:hover {
            background-color: #d0d0d0;
        }
        QPushButton:pressed {
            background-color: #c0c0c0;
        }
        QComboBox {
            border: 1px solid #b0b0b0;
            border-radius: 4px;
            padding: 3px 8px;
            min-height: 22px;
        }
        QLineEdit {
            border: 1px solid #b0b0b0;
            border-radius: 4px;
            padding: 3px 6px;
        }
        QTableWidget {
            background-color: #ffffff;
            alternate-background-color: #f8f8f0;
            gridline-color: #d0d0d0;
            border: 1px solid #c0c0c0;
        }
        QStatusBar {
            background-color: #e0e0e0;
            color: #333333;
        }
        QMenuBar {
            background-color: #f0f0f0;
        }
        QMenuBar::item:selected {
            background-color: #3d8ec9;
            color: white;
        }
        QSplitter::handle {
            background-color: #c0c0c0;
            width: 3px;
        }
    """)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
