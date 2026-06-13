import os
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QSettings, QSize
from PyQt6.QtGui import QAction, QIcon, QFont
from PyQt6.QtWidgets import (
    QMainWindow,
    QFileDialog,
    QTreeWidgetItem,
    QHeaderView,
    QMessageBox,
    QLabel,
    QComboBox,
    QLineEdit,
    QDoubleSpinBox,
    QDialog,
    QFormLayout,
    QDialogButtonBox,
    QTabWidget,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QSplitter,
    QTreeWidget,
    QPushButton,
    QCheckBox,
    QTableWidget,
    QTableWidgetItem,
    QStatusBar,
    QScrollArea,
    QSizePolicy,
)

from spectrum_parser import SpectrumData, parse_spectrum, parse_batch
from plot_canvas import SpectrumCanvas, SpectrumToolbar
from data_exporter import (
    export_single_csv,
    export_batch_csv,
    export_merged_csv,
    export_excel,
    export_report,
)
from optical_calculator import (
    calculate_area,
    calculate_bandwidth,
    calculate_peak_valley,
    convert_wavelength_unit,
)
from device_config import (
    load_config,
    save_config,
    get_active_device,
    update_device,
    set_active_device,
    get_plot_settings,
    save_plot_settings,
    get_export_settings,
    save_export_settings,
    apply_wavelength_correction,
    apply_baseline_correction,
)


Y_MODE_MAP = {"吸光度": "absorbance", "透射率": "transmittance", "原始强度": "raw"}
Y_MODE_REVERSE = {v: k for k, v in Y_MODE_MAP.items()}

Y_UNIT_OPTIONS = {
    "absorbance": ["AU", "mAU"],
    "transmittance": ["%", "T"],
    "raw": ["counts", "mV"],
}


class DeviceConfigDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("仪器校准参数配置")
        self.setMinimumWidth(500)
        self._config = load_config()
        self._build_ui()
        self._load_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        device_group = QGroupBox("设备选择")
        device_layout = QHBoxLayout()
        self.comboDevice = QComboBox()
        self.btnNewDevice = QPushButton("新建")
        self.btnDeleteDevice = QPushButton("删除")
        device_layout.addWidget(QLabel("当前设备:"))
        device_layout.addWidget(self.comboDevice, 1)
        device_layout.addWidget(self.btnNewDevice)
        device_layout.addWidget(self.btnDeleteDevice)
        device_group.setLayout(device_layout)
        layout.addWidget(device_group)

        form_group = QGroupBox("校准参数")
        form_layout = QFormLayout()

        self.editDeviceName = QLineEdit()
        self.editDeviceModel = QLineEdit()
        self.spinWlCorrection = QDoubleSpinBox()
        self.spinWlCorrection.setRange(-100, 100)
        self.spinWlCorrection.setDecimals(3)
        self.spinBaselineOffset = QDoubleSpinBox()
        self.spinBaselineOffset.setRange(-1e6, 1e6)
        self.spinBaselineOffset.setDecimals(4)
        self.spinDarkCurrent = QDoubleSpinBox()
        self.spinDarkCurrent.setRange(-1e6, 1e6)
        self.spinDarkCurrent.setDecimals(4)
        self.spinRefIntensity = QDoubleSpinBox()
        self.spinRefIntensity.setRange(0.001, 1e9)
        self.spinRefIntensity.setDecimals(4)
        self.spinRefIntensity.setValue(1.0)
        self.spinIntegTime = QDoubleSpinBox()
        self.spinIntegTime.setRange(1, 60000)
        self.spinIntegTime.setDecimals(0)
        self.spinIntegTime.setSuffix(" ms")
        self.spinAverages = QDoubleSpinBox()
        self.spinAverages.setRange(1, 1000)
        self.spinAverages.setDecimals(0)
        self.editCalibDate = QLineEdit()
        self.editCalibCoeffs = QLineEdit()

        form_layout.addRow("设备名称:", self.editDeviceName)
        form_layout.addRow("设备型号:", self.editDeviceModel)
        form_layout.addRow("波长校正值 (nm):", self.spinWlCorrection)
        form_layout.addRow("基线偏移:", self.spinBaselineOffset)
        form_layout.addRow("暗电流:", self.spinDarkCurrent)
        form_layout.addRow("参考光强:", self.spinRefIntensity)
        form_layout.addRow("积分时间:", self.spinIntegTime)
        form_layout.addRow("平均次数:", self.spinAverages)
        form_layout.addRow("校准日期:", self.editCalibDate)
        form_layout.addRow("校准系数 (a0,a1,a2):", self.editCalibCoeffs)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.accepted.connect(self._save_and_accept)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

        self.comboDevice.currentTextChanged.connect(self._on_device_changed)
        self.btnNewDevice.clicked.connect(self._new_device)
        self.btnDeleteDevice.clicked.connect(self._delete_device)

    def _load_data(self):
        self.comboDevice.blockSignals(True)
        self.comboDevice.clear()
        devices = self._config.get("devices", {})
        for dev_id in devices:
            self.comboDevice.addItem(dev_id)
        active = self._config.get("active_device", "default")
        idx = self.comboDevice.findText(active)
        if idx >= 0:
            self.comboDevice.setCurrentIndex(idx)
        self.comboDevice.blockSignals(False)
        self._on_device_changed(self.comboDevice.currentText())

    def _on_device_changed(self, device_id):
        if not device_id:
            return
        dev = self._config.get("devices", {}).get(device_id, {})
        self.editDeviceName.setText(dev.get("name", ""))
        self.editDeviceModel.setText(dev.get("model", ""))
        self.spinWlCorrection.setValue(dev.get("wavelength_correction", 0.0))
        self.spinBaselineOffset.setValue(dev.get("baseline_offset", 0.0))
        self.spinDarkCurrent.setValue(dev.get("dark_current", 0.0))
        self.spinRefIntensity.setValue(dev.get("reference_intensity", 1.0))
        self.spinIntegTime.setValue(dev.get("integration_time_ms", 100))
        self.spinAverages.setValue(dev.get("averages", 1))
        self.editCalibDate.setText(dev.get("calibration_date", ""))
        coeffs = dev.get("calibration_coeffs", [0.0, 1.0, 0.0])
        self.editCalibCoeffs.setText(",".join(str(c) for c in coeffs))

    def _new_device(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "新建设备", "设备ID:")
        if ok and name:
            if "devices" not in self._config:
                self._config["devices"] = {}
            if name not in self._config["devices"]:
                self._config["devices"][name] = {
                    "name": name,
                    "model": "",
                    "wavelength_correction": 0.0,
                    "baseline_offset": 0.0,
                    "dark_current": 0.0,
                    "reference_intensity": 1.0,
                    "integration_time_ms": 100,
                    "averages": 1,
                    "calibration_date": "",
                    "calibration_coeffs": [0.0, 1.0, 0.0],
                }
            self.comboDevice.addItem(name)
            self.comboDevice.setCurrentText(name)

    def _delete_device(self):
        device_id = self.comboDevice.currentText()
        if device_id == "default":
            QMessageBox.warning(self, "提示", "不能删除默认设备")
            return
        reply = QMessageBox.question(
            self, "确认", f"确定删除设备 '{device_id}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._config.get("devices", {}).pop(device_id, None)
            self.comboDevice.removeItem(self.comboDevice.currentIndex())

    def _save_and_accept(self):
        device_id = self.comboDevice.currentText()
        if not device_id:
            return
        try:
            coeffs_text = self.editCalibCoeffs.text().strip()
            coeffs = [float(c.strip()) for c in coeffs_text.split(",")] if coeffs_text else [0.0, 1.0, 0.0]
        except ValueError:
            coeffs = [0.0, 1.0, 0.0]

        params = {
            "name": self.editDeviceName.text(),
            "model": self.editDeviceModel.text(),
            "wavelength_correction": self.spinWlCorrection.value(),
            "baseline_offset": self.spinBaselineOffset.value(),
            "dark_current": self.spinDarkCurrent.value(),
            "reference_intensity": self.spinRefIntensity.value(),
            "integration_time_ms": int(self.spinIntegTime.value()),
            "averages": int(self.spinAverages.value()),
            "calibration_date": self.editCalibDate.text(),
            "calibration_coeffs": coeffs,
        }
        update_device(device_id, params, self._config)
        set_active_device(device_id, self._config)
        self._config = load_config()
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._spectra: list[SpectrumData] = []
        self._config = load_config()
        self._setup_ui()
        self._connect_signals()
        self._apply_saved_settings()
        self._update_status("就绪 - 请导入光谱数据文件")

    def _setup_ui(self):
        self.setWindowTitle("SpectroLab - 光谱分析工作站")
        self.setMinimumSize(QSize(1024, 700))
        self.resize(1400, 900)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_panel = self._build_left_panel()
        splitter.addWidget(left_panel)

        center_panel = self._build_center_panel()
        splitter.addWidget(center_panel)

        right_panel = self._build_right_panel()
        splitter.addWidget(right_panel)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([250, 700, 350])

        main_layout.addWidget(splitter)

        self._build_menus()
        self._build_statusbar()

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel("📂 光谱文件列表")
        title.setStyleSheet("font-weight: bold; font-size: 13px; padding: 4px;")
        layout.addWidget(title)

        btn_layout = QHBoxLayout()
        self.btnAddFiles = QPushButton("添加文件")
        self.btnAddFiles.setToolTip("导入光谱原始数据文件 (CSV/SPC/TXT)")
        self.btnAddFolder = QPushButton("添加文件夹")
        self.btnAddFolder.setToolTip("批量导入文件夹内所有光谱文件")
        self.btnRemoveFile = QPushButton("移除")
        self.btnClearAll = QPushButton("清空")
        btn_layout.addWidget(self.btnAddFiles)
        btn_layout.addWidget(self.btnAddFolder)
        btn_layout.addWidget(self.btnRemoveFile)
        btn_layout.addWidget(self.btnClearAll)
        layout.addLayout(btn_layout)

        self.fileTree = QTreeWidget()
        self.fileTree.setHeaderLabels(["文件 / 数据组", "格式", "数据点数"])
        self.fileTree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.fileTree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.fileTree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.fileTree.setAlternatingRowColors(True)
        self.fileTree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.fileTree)

        return panel

    def _build_center_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        toolbar = QWidget()
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(2, 2, 2, 2)

        tb_layout.addWidget(QLabel("纵轴模式:"))
        self.comboYMode = QComboBox()
        self.comboYMode.addItems(["吸光度", "透射率", "原始强度"])
        tb_layout.addWidget(self.comboYMode)

        tb_layout.addWidget(QLabel("横轴单位:"))
        self.comboXUnit = QComboBox()
        self.comboXUnit.addItems(["nm", "μm", "cm⁻¹"])
        tb_layout.addWidget(self.comboXUnit)

        tb_layout.addWidget(QLabel("纵轴单位:"))
        self.comboYUnit = QComboBox()
        self._update_y_unit_combo("absorbance")
        tb_layout.addWidget(self.comboYUnit)

        self.chkGrid = QCheckBox("网格")
        self.chkGrid.setChecked(True)
        tb_layout.addWidget(self.chkGrid)

        self.chkLegend = QCheckBox("图例")
        self.chkLegend.setChecked(True)
        tb_layout.addWidget(self.chkLegend)

        tb_layout.addStretch()

        self.btnRefreshPlot = QPushButton("🔄 刷新图谱")
        tb_layout.addWidget(self.btnRefreshPlot)

        layout.addWidget(toolbar)

        self.canvas = SpectrumCanvas(self, width=10, height=7, dpi=100)
        self.toolbar_nav = SpectrumToolbar(self.canvas, self)
        layout.addWidget(self.toolbar_nav)
        layout.addWidget(self.canvas, 1)

        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(260)
        panel.setMaximumWidth(420)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel("📊 参数计算面板")
        title.setStyleSheet("font-weight: bold; font-size: 13px; padding: 4px;")
        layout.addWidget(title)

        self.comboSelectedSpectrum = QComboBox()
        self.comboSelectedSpectrum.setToolTip("选择要分析的光谱曲线")
        layout.addWidget(self.comboSelectedSpectrum)

        pv_group = QGroupBox("峰值 / 谷值")
        pv_layout = QVBoxLayout()
        self.peakValleyTable = QTableWidget()
        self.peakValleyTable.setColumnCount(3)
        self.peakValleyTable.setHorizontalHeaderLabels(["类型", "波长", "值"])
        self.peakValleyTable.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.peakValleyTable.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.peakValleyTable.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.peakValleyTable.setAlternatingRowColors(True)
        self.peakValleyTable.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.peakValleyTable.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        pv_layout.addWidget(self.peakValleyTable)
        pv_group.setLayout(pv_layout)
        layout.addWidget(pv_group)

        stats_group = QGroupBox("统计信息")
        stats_layout = QFormLayout()
        self.lblMaxWl = QLabel("-")
        self.lblMinWl = QLabel("-")
        self.lblMean = QLabel("-")
        self.lblStd = QLabel("-")
        self.lblRange = QLabel("-")
        self.lblArea = QLabel("-")
        self.lblFWHM = QLabel("-")
        stats_layout.addRow("峰值波长:", self.lblMaxWl)
        stats_layout.addRow("谷值波长:", self.lblMinWl)
        stats_layout.addRow("均值:", self.lblMean)
        stats_layout.addRow("标准差:", self.lblStd)
        stats_layout.addRow("极差:", self.lblRange)
        stats_layout.addRow("积分面积:", self.lblArea)
        stats_layout.addRow("半高全宽:", self.lblFWHM)
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)

        range_group = QGroupBox("坐标轴范围")
        range_layout = QHBoxLayout()
        range_layout.addWidget(QLabel("X:"))
        self.editXMin = QLineEdit()
        self.editXMin.setPlaceholderText("最小")
        self.editXMin.setMaximumWidth(80)
        range_layout.addWidget(self.editXMin)
        range_layout.addWidget(QLabel("~"))
        self.editXMax = QLineEdit()
        self.editXMax.setPlaceholderText("最大")
        self.editXMax.setMaximumWidth(80)
        range_layout.addWidget(self.editXMax)
        range_layout.addWidget(QLabel("Y:"))
        self.editYMin = QLineEdit()
        self.editYMin.setPlaceholderText("最小")
        self.editYMin.setMaximumWidth(80)
        range_layout.addWidget(self.editYMin)
        range_layout.addWidget(QLabel("~"))
        self.editYMax = QLineEdit()
        self.editYMax.setPlaceholderText("最大")
        self.editYMax.setMaximumWidth(80)
        range_layout.addWidget(self.editYMax)
        range_group.setLayout(range_layout)
        layout.addWidget(range_group)

        layout.addStretch()
        return panel

    def _build_menus(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件(&F)")
        self.actionOpenFiles = QAction("打开光谱文件(&O)...", self)
        self.actionOpenFiles.setShortcut("Ctrl+O")
        self.actionOpenFolder = QAction("打开文件夹...(&B)", self)
        self.actionOpenFolder.setShortcut("Ctrl+B")
        self.actionExportCSV = QAction("导出 CSV(&C)...", self)
        self.actionExportExcel = QAction("导出 Excel(&E)...", self)
        self.actionBatchExport = QAction("批量导出 Excel 汇总...(&M)", self)
        self.actionExportPNG = QAction("导出高清 PNG(&P)...", self)
        self.actionExportPNG.setShortcut("Ctrl+P")
        self.actionExportReport = QAction("导出分析报告(&R)...", self)
        self.actionExit = QAction("退出(&X)", self)
        self.actionExit.setShortcut("Ctrl+Q")

        file_menu.addAction(self.actionOpenFiles)
        file_menu.addAction(self.actionOpenFolder)
        file_menu.addSeparator()
        file_menu.addAction(self.actionExportCSV)
        file_menu.addAction(self.actionExportExcel)
        file_menu.addAction(self.actionBatchExport)
        file_menu.addAction(self.actionExportPNG)
        file_menu.addAction(self.actionExportReport)
        file_menu.addSeparator()
        file_menu.addAction(self.actionExit)

        settings_menu = menubar.addMenu("设置(&S)")
        self.actionDeviceConfig = QAction("仪器校准参数(&D)...", self)
        self.actionResetConfig = QAction("重置配置(&R)", self)
        settings_menu.addAction(self.actionDeviceConfig)
        settings_menu.addAction(self.actionResetConfig)

        help_menu = menubar.addMenu("帮助(&H)")
        self.actionAbout = QAction("关于 SpectroLab(&A)", self)
        help_menu.addAction(self.actionAbout)

    def _build_statusbar(self):
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        self.statusLabel = QLabel("就绪")
        self.spectrumCountLabel = QLabel("光谱: 0")
        self.statusbar.addWidget(self.statusLabel, 1)
        self.statusbar.addPermanentWidget(self.spectrumCountLabel)

    def _connect_signals(self):
        self.btnAddFiles.clicked.connect(self._on_add_files)
        self.btnAddFolder.clicked.connect(self._on_add_folder)
        self.btnRemoveFile.clicked.connect(self._on_remove_file)
        self.btnClearAll.clicked.connect(self._on_clear_all)
        self.btnRefreshPlot.clicked.connect(self._on_refresh_plot)
        self.comboYMode.currentTextChanged.connect(self._on_y_mode_changed)
        self.comboXUnit.currentTextChanged.connect(self._on_x_unit_changed)
        self.comboYUnit.currentTextChanged.connect(self._on_y_unit_changed)
        self.comboSelectedSpectrum.currentTextChanged.connect(self._on_spectrum_selected)
        self.chkGrid.stateChanged.connect(self._on_refresh_plot)
        self.chkLegend.stateChanged.connect(self._on_refresh_plot)

        self.actionOpenFiles.triggered.connect(self._on_add_files)
        self.actionOpenFolder.triggered.connect(self._on_add_folder)
        self.actionExportCSV.triggered.connect(self._on_export_csv)
        self.actionExportExcel.triggered.connect(self._on_export_excel)
        self.actionBatchExport.triggered.connect(self._on_batch_export_summary)
        self.actionExportPNG.triggered.connect(self._on_export_png)
        self.actionExportReport.triggered.connect(self._on_export_report)
        self.actionExit.triggered.connect(self.close)
        self.actionDeviceConfig.triggered.connect(self._on_device_config)
        self.actionResetConfig.triggered.connect(self._on_reset_config)
        self.actionAbout.triggered.connect(self._on_about)

        self.fileTree.itemDoubleClicked.connect(self._on_tree_double_click)

    def _apply_saved_settings(self):
        plot_settings = get_plot_settings(self._config)
        x_unit = plot_settings.get("x_unit", "nm")
        y_mode = plot_settings.get("y_mode", "absorbance")
        y_unit = plot_settings.get("y_unit", "AU")

        x_idx = self.comboXUnit.findText(x_unit)
        if x_idx >= 0:
            self.comboXUnit.setCurrentIndex(x_idx)

        y_mode_text = Y_MODE_REVERSE.get(y_mode, "吸光度")
        y_idx = self.comboYMode.findText(y_mode_text)
        if y_idx >= 0:
            self.comboYMode.setCurrentIndex(y_idx)

        self._update_y_unit_combo(y_mode)
        yu_idx = self.comboYUnit.findText(y_unit)
        if yu_idx >= 0:
            self.comboYUnit.setCurrentIndex(yu_idx)

        self.chkGrid.setChecked(plot_settings.get("show_grid", True))
        self.chkLegend.setChecked(plot_settings.get("show_legend", True))

        geometry = self._config.get("window_geometry", "")
        if geometry:
            self.restoreGeometry(bytes.fromhex(geometry))

    def _update_y_unit_combo(self, y_mode: str):
        self.comboYUnit.blockSignals(True)
        current = self.comboYUnit.currentText()
        self.comboYUnit.clear()
        units = Y_UNIT_OPTIONS.get(y_mode, ["AU"])
        self.comboYUnit.addItems(units)
        idx = self.comboYUnit.findText(current)
        if idx >= 0:
            self.comboYUnit.setCurrentIndex(idx)
        self.comboYUnit.blockSignals(False)

    def _update_status(self, msg: str):
        self.statusLabel.setText(msg)

    def _on_add_files(self):
        last_dir = self._config.get("last_open_dir", "")
        filepaths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择光谱数据文件",
            last_dir,
            "光谱文件 (*.csv *.txt *.tsv *.dat *.spc);;CSV (*.csv);;文本 (*.txt *.tsv *.dat);;SPC (*.spc);;所有文件 (*)",
        )
        if not filepaths:
            return

        self._config["last_open_dir"] = str(Path(filepaths[0]).parent)
        save_config(self._config)

        self._update_status(f"正在加载 {len(filepaths)} 个文件...")
        new_spectra = parse_batch(filepaths)
        loaded = 0
        for spec in new_spectra:
            if "error" in spec.metadata:
                self._update_status(f"文件 {spec.name} 加载失败: {spec.metadata['error']}")
                continue
            self._spectra.append(spec)
            loaded += 1

        self._refresh_file_tree()
        self._refresh_canvas()
        self._update_status(f"成功加载 {loaded} 个光谱文件")

    def _on_add_folder(self):
        last_dir = self._config.get("last_open_dir", "")
        dirpath = QFileDialog.getExistingDirectory(self, "选择光谱数据文件夹", last_dir)
        if not dirpath:
            return

        self._config["last_open_dir"] = dirpath
        save_config(self._config)

        self._update_status("正在扫描文件夹...")

        from batch_processor import scan_directory, batch_parse_directory

        filepaths = scan_directory(dirpath, recursive=True)
        if not filepaths:
            QMessageBox.information(self, "提示", "该文件夹中没有找到支持的光谱文件")
            self._update_status("未找到光谱文件")
            return

        self._update_status(f"正在加载 {len(filepaths)} 个光谱文件...")
        result = batch_parse_directory(dirpath, recursive=True)
        loaded = result.parsed_files
        failed = result.failed_files

        existing_names = {s.name for s in self._spectra}
        for spec in result.spectra:
            if spec.name in existing_names:
                base_name = spec.name
                i = 1
                while f"{base_name}_{i}" in existing_names:
                    i += 1
                spec.name = f"{base_name}_{i}"
                existing_names.add(spec.name)
            self._spectra.append(spec)

        self._refresh_file_tree()
        self._refresh_canvas()

        status_msg = f"已加载 {loaded} 个光谱文件"
        if failed > 0:
            status_msg += f"，失败 {failed} 个"
        self._update_status(status_msg)

    def _on_remove_file(self):
        items = self.fileTree.selectedItems()
        if not items:
            return
        for item in items:
            name = item.data(0, Qt.ItemDataRole.UserRole)
            if name:
                self._spectra = [s for s in self._spectra if s.name != name]
                self.canvas.remove_spectrum(name)

        self._refresh_file_tree()
        self._refresh_canvas()
        self._update_status(f"已移除 {len(items)} 个文件")

    def _on_clear_all(self):
        self._spectra.clear()
        self.canvas.clear_spectra()
        self._refresh_file_tree()
        self._refresh_canvas()
        self._update_status("已清空所有文件")

    def _on_tree_double_click(self, item, column):
        name = item.data(0, Qt.ItemDataRole.UserRole)
        if name:
            self.comboSelectedSpectrum.setCurrentText(name)

    def _refresh_file_tree(self):
        self.fileTree.clear()
        self.comboSelectedSpectrum.clear()
        for spec in self._spectra:
            item = QTreeWidgetItem()
            item.setText(0, spec.name)
            item.setText(1, spec.format_type.upper())
            item.setText(2, str(len(spec.wavelength)))
            item.setData(0, Qt.ItemDataRole.UserRole, spec.name)
            self.fileTree.addTopLevelItem(item)
            self.comboSelectedSpectrum.addItem(spec.name)
        self.spectrumCountLabel.setText(f"光谱: {len(self._spectra)}")

    def _refresh_canvas(self):
        self.canvas.clear_spectra()
        y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
        x_unit = self.comboXUnit.currentText()
        y_unit = self.comboYUnit.currentText()

        self.canvas.set_y_mode(y_mode)
        self.canvas.set_x_unit(x_unit)
        self.canvas.set_y_unit(y_unit)
        self.canvas._show_grid = self.chkGrid.isChecked()
        self.canvas._show_legend = self.chkLegend.isChecked()

        for spec in self._spectra:
            corrected_spec = SpectrumData(
                name=spec.name,
                filepath=spec.filepath,
                format_type=spec.format_type,
                wavelength=apply_wavelength_correction(spec.wavelength, self._config),
                intensity=apply_baseline_correction(spec.intensity, self._config),
                metadata=spec.metadata,
            )
            self.canvas.add_spectrum(corrected_spec)

        x_min = self._parse_float(self.editXMin.text())
        x_max = self._parse_float(self.editXMax.text())
        y_min = self._parse_float(self.editYMin.text())
        y_max = self._parse_float(self.editYMax.text())

        self.canvas.plot_all(x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max)
        self._update_param_panel()

    def _parse_float(self, text: str):
        try:
            return float(text.strip())
        except (ValueError, AttributeError):
            return None

    def _on_refresh_plot(self):
        self._refresh_canvas()
        self._save_current_plot_settings()
        self._update_status("图谱已刷新")

    def _on_y_mode_changed(self, text):
        y_mode = Y_MODE_MAP.get(text, "absorbance")
        self._update_y_unit_combo(y_mode)
        self._on_refresh_plot()

    def _on_x_unit_changed(self, text):
        self._on_refresh_plot()

    def _on_y_unit_changed(self, text):
        self._on_refresh_plot()

    def _on_spectrum_selected(self, name):
        self._update_param_panel()

    def _update_param_panel(self):
        name = self.comboSelectedSpectrum.currentText()
        pv = self.canvas.get_peak_valley(name)

        self.peakValleyTable.setRowCount(0)
        if not pv:
            self.lblMaxWl.setText("-")
            self.lblMinWl.setText("-")
            self.lblMean.setText("-")
            self.lblStd.setText("-")
            self.lblRange.setText("-")
            self.lblArea.setText("-")
            self.lblFWHM.setText("-")
            return

        self.lblMaxWl.setText(f"{pv['global_max']['wavelength']:.2f}")
        self.lblMinWl.setText(f"{pv['global_min']['wavelength']:.2f}")
        self.lblMean.setText(f"{pv['mean']:.4f}")
        self.lblStd.setText(f"{pv['std']:.4f}")
        self.lblRange.setText(f"{pv['range']:.4f}")

        spec = None
        for s in self._spectra:
            if s.name == name:
                spec = s
                break

        if spec:
            from optical_calculator import convert_wavelength_unit as cwu
            x_unit = self.comboXUnit.currentText()
            wl = cwu(spec.wavelength, "nm", x_unit)
            y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
            if y_mode == "absorbance":
                import numpy as np
                from optical_calculator import transmittance_to_absorbance
                y_data = transmittance_to_absorbance(np.clip(spec.intensity, 1e-10, None)) if spec.intensity.max() <= 100 and spec.intensity.min() >= 0 else spec.intensity
            elif y_mode == "transmittance":
                y_data = spec.intensity
            else:
                y_data = spec.intensity

            area = calculate_area(wl, y_data)
            bw = calculate_bandwidth(wl, y_data)
            self.lblArea.setText(f"{area:.4f}")
            self.lblFWHM.setText(f"{bw:.2f}" if bw else "N/A")

        rows = []
        for p in pv.get("peaks", []):
            rows.append(("峰值", f"{p['wavelength']:.2f}", f"{p['value']:.4f}"))
        for v in pv.get("valleys", []):
            rows.append(("谷值", f"{v['wavelength']:.2f}", f"{v['value']:.4f}"))

        self.peakValleyTable.setRowCount(len(rows))
        for i, (typ, wl_str, val_str) in enumerate(rows):
            self.peakValleyTable.setItem(i, 0, QTableWidgetItem(typ))
            self.peakValleyTable.setItem(i, 1, QTableWidgetItem(wl_str))
            self.peakValleyTable.setItem(i, 2, QTableWidgetItem(val_str))
            if typ == "峰值":
                for c in range(3):
                    item = self.peakValleyTable.item(i, c)
                    if item:
                        item.setForeground(Qt.GlobalColor.red)
            elif typ == "谷值":
                for c in range(3):
                    item = self.peakValleyTable.item(i, c)
                    if item:
                        item.setForeground(Qt.GlobalColor.blue)

    def _save_current_plot_settings(self):
        y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
        settings = {
            "x_unit": self.comboXUnit.currentText(),
            "y_mode": y_mode,
            "y_unit": self.comboYUnit.currentText(),
            "show_grid": self.chkGrid.isChecked(),
            "show_legend": self.chkLegend.isChecked(),
            "x_min": self._parse_float(self.editXMin.text()),
            "x_max": self._parse_float(self.editXMax.text()),
            "y_min": self._parse_float(self.editYMin.text()),
            "y_max": self._parse_float(self.editYMax.text()),
        }
        save_plot_settings(settings, self._config)
        self._config = load_config()

    def _on_export_csv(self):
        if not self._spectra:
            QMessageBox.information(self, "提示", "没有可导出的光谱数据")
            return

        if len(self._spectra) == 1:
            filepath, _ = QFileDialog.getSaveFileName(
                self, "导出 CSV", "", "CSV 文件 (*.csv)"
            )
            if filepath:
                x_unit = self.comboXUnit.currentText()
                y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
                y_unit = self.comboYUnit.currentText()
                export_single_csv(self._spectra[0], filepath, x_unit, y_mode, y_unit)
                self._update_status(f"已导出: {filepath}")
        else:
            dirpath = QFileDialog.getExistingDirectory(self, "选择导出目录")
            if dirpath:
                x_unit = self.comboXUnit.currentText()
                y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
                y_unit = self.comboYUnit.currentText()
                exported = export_batch_csv(self._spectra, dirpath, x_unit, y_mode, y_unit)
                self._update_status(f"已导出 {len(exported)} 个 CSV 文件")

    def _on_export_excel(self):
        if not self._spectra:
            QMessageBox.information(self, "提示", "没有可导出的光谱数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出 Excel", "", "Excel 文件 (*.xlsx)"
        )
        if filepath:
            x_unit = self.comboXUnit.currentText()
            y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
            y_unit = self.comboYUnit.currentText()
            try:
                export_excel(self._spectra, filepath, x_unit, y_mode, y_unit)
                self._update_status(f"已导出: {filepath}")
            except ImportError as e:
                QMessageBox.warning(self, "错误", str(e))

    def _on_export_png(self):
        if not self._spectra:
            QMessageBox.information(self, "提示", "没有可导出的图谱")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出高清 PNG", "", "PNG 图片 (*.png)"
        )
        if filepath:
            export_cfg = get_export_settings(self._config)
            dpi = export_cfg.get("png_dpi", 300)
            w = export_cfg.get("png_width_inches", 12)
            h = export_cfg.get("png_height_inches", 8)
            self.canvas.export_png(filepath, dpi=dpi, width_inches=w, height_inches=h)
            self._update_status(f"已导出高清 PNG: {filepath} ({dpi} DPI)")

    def _on_export_report(self):
        if not self._spectra:
            QMessageBox.information(self, "提示", "没有可导出的数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出分析报告", "", "文本文件 (*.txt)"
        )
        if filepath:
            x_unit = self.comboXUnit.currentText()
            y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
            y_unit = self.comboYUnit.currentText()
            export_report(self._spectra, filepath, x_unit, y_mode, y_unit)
            self._update_status(f"已导出报告: {filepath}")

    def _on_batch_export_summary(self):
        if not self._spectra:
            QMessageBox.information(self, "提示", "没有可导出的数据")
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "批量导出 Excel 汇总", "", "Excel 文件 (*.xlsx)"
        )
        if filepath:
            x_unit = self.comboXUnit.currentText()
            y_mode = Y_MODE_MAP.get(self.comboYMode.currentText(), "absorbance")
            try:
                from batch_processor import batch_export_summary_excel
                batch_export_summary_excel(self._spectra, filepath, x_unit, y_mode)
                self._update_status(f"已导出批量汇总: {filepath}")
            except ImportError as e:
                QMessageBox.warning(self, "错误", str(e))

    def _on_device_config(self):
        dlg = DeviceConfigDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._config = load_config()
            self._refresh_canvas()
            self._update_status("仪器校准参数已更新")

    def _on_reset_config(self):
        reply = QMessageBox.question(
            self, "确认", "确定重置所有配置为默认值?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            from device_config import _default_config
            save_config(_default_config())
            self._config = load_config()
            self._apply_saved_settings()
            self._update_status("配置已重置为默认值")

    def _on_about(self):
        QMessageBox.about(
            self,
            "关于 SpectroLab",
            "SpectroLab 光谱分析工作站 v1.0\n\n"
            "理化检测实验室光谱数据处理工具\n\n"
            "支持格式: CSV / TXT(TSV/DAT) / SPC\n"
            "功能: 吸光度/透射率计算、峰谷检测、\n"
            "多曲线叠加对比、批量数据导出\n\n"
            "基于 Python + Qt6 + Matplotlib 构建",
        )

    def closeEvent(self, event):
        self._save_current_plot_settings()
        self._config["window_geometry"] = self.saveGeometry().toHex().data().decode()
        save_config(self._config)
        event.accept()
