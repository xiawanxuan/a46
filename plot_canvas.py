from pathlib import Path
from typing import Optional

import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from optical_calculator import (
    absorbance_to_transmittance,
    calculate_peak_valley,
    convert_absorbance_unit,
    convert_transmittance_unit,
    convert_wavelength_unit,
    transmittance_to_absorbance,
)
from spectrum_parser import SpectrumData


COLOR_PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5",
]


class SpectrumCanvas(FigureCanvas):
    def __init__(self, parent=None, width=10, height=7, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi, tight_layout=True)
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)
        self._spectra: list[SpectrumData] = []
        self._y_mode = "absorbance"
        self._x_unit = "nm"
        self._y_unit = "AU"
        self._show_grid = True
        self._show_legend = True
        self._line_width = 1.5
        self._peak_valley_results: dict[str, dict] = {}
        self._init_axes()

    def _init_axes(self):
        self.ax.set_xlabel("波长 (nm)", fontsize=12)
        self.ax.set_ylabel("吸光度 (AU)", fontsize=12)
        self.ax.set_title("光谱对比图谱", fontsize=14)
        self.ax.grid(self._show_grid, alpha=0.3)
        self.ax.tick_params(labelsize=10)

    def set_y_mode(self, mode: str):
        self._y_mode = mode
        if mode == "absorbance":
            self._y_unit = "AU"
        elif mode == "transmittance":
            self._y_unit = "%"

    def set_x_unit(self, unit: str):
        self._x_unit = unit

    def set_y_unit(self, unit: str):
        self._y_unit = unit

    def add_spectrum(self, spectrum: SpectrumData):
        self._spectra.append(spectrum)

    def remove_spectrum(self, name: str):
        self._spectra = [s for s in self._spectra if s.name != name]
        self._peak_valley_results.pop(name, None)

    def clear_spectra(self):
        self._spectra.clear()
        self._peak_valley_results.clear()

    def get_peak_valley(self, name: str) -> Optional[dict]:
        return self._peak_valley_results.get(name)

    def plot_all(self, x_min: Optional[float] = None, x_max: Optional[float] = None,
                 y_min: Optional[float] = None, y_max: Optional[float] = None):
        self.ax.clear()
        self._peak_valley_results.clear()

        all_wl = []
        all_y = []
        plot_data_list = []

        for idx, spec in enumerate(self._spectra):
            color = COLOR_PALETTE[idx % len(COLOR_PALETTE)]

            wl = spec.wavelength.copy()
            val = spec.intensity.copy()

            if self._y_mode == "absorbance":
                y_data = transmittance_to_absorbance(np.clip(val, 1e-10, None)) if val.max() <= 100 and val.min() >= 0 else val
                y_data = convert_absorbance_unit(y_data, "AU", self._y_unit)
            elif self._y_mode == "transmittance":
                y_data = absorbance_to_transmittance(val) if val.min() < 0 or val.max() > 100 else val
                y_data = convert_transmittance_unit(y_data, "%", self._y_unit)
            else:
                y_data = val

            wl = convert_wavelength_unit(wl, "nm", self._x_unit)

            plot_data_list.append((wl, y_data, color, spec.name, idx))
            all_wl.append(wl)
            all_y.append(y_data)

        if all_wl:
            wl_concat = np.concatenate([w[np.isfinite(w)] for w in all_wl])
            y_concat = np.concatenate([y[np.isfinite(y)] for y in all_y])

            if wl_concat.size > 0:
                wl_min_auto = float(np.nanmin(wl_concat))
                wl_max_auto = float(np.nanmax(wl_concat))
                if wl_min_auto == wl_max_auto:
                    wl_max_auto = wl_min_auto + 1.0
                wl_pad = (wl_max_auto - wl_min_auto) * 0.02
                if self._x_unit in ("cm-1",):
                    wl_max_auto += wl_pad
                    wl_min_auto = max(wl_min_auto - wl_pad, wl_min_auto * 0.98 if wl_min_auto > 0 else 0.0)
                else:
                    if wl_min_auto >= 0 and wl_min_auto - wl_pad < 0:
                        wl_min_auto = 0.0
                    else:
                        wl_min_auto -= wl_pad
                    wl_max_auto += wl_pad
            else:
                wl_min_auto = 0.0
                wl_max_auto = 1.0

            if y_concat.size > 0:
                y_min_auto = float(np.nanmin(y_concat))
                y_max_auto = float(np.nanmax(y_concat))
                if y_min_auto == y_max_auto:
                    y_max_auto = y_min_auto + 1.0
                y_pad = (y_max_auto - y_min_auto) * 0.05
                if self._y_mode == "transmittance" and self._y_unit in ("%", "T"):
                    y_min_auto = max(0.0, y_min_auto - y_pad)
                elif self._y_mode == "absorbance" and 0 < y_min_auto < (y_max_auto - y_min_auto) * 0.1:
                    y_min_auto = 0.0
                else:
                    y_min_auto -= y_pad
                y_max_auto += y_pad
            else:
                y_min_auto = 0.0
                y_max_auto = 1.0

        for wl, y_data, color, name, idx in plot_data_list:
            valid_mask = np.isfinite(wl) & np.isfinite(y_data)
            wl_clean = wl[valid_mask]
            y_clean = y_data[valid_mask]
            if wl_clean.size == 0:
                continue

            self.ax.plot(wl_clean, y_clean, color=color, linewidth=self._line_width,
                         label=name, alpha=0.9)

            pv = calculate_peak_valley(wl_clean, y_clean)
            self._peak_valley_results[name] = pv

            if pv["peaks"]:
                peak_wl = [p["wavelength"] for p in pv["peaks"][:3]]
                peak_val = [p["value"] for p in pv["peaks"][:3]]
                self.ax.scatter(peak_wl, peak_val, color=color, marker="^",
                                s=50, zorder=5, edgecolors="black", linewidths=0.5)

            if pv["valleys"]:
                valley_wl = [v["wavelength"] for v in pv["valleys"][:3]]
                valley_val = [v["value"] for v in pv["valleys"][:3]]
                self.ax.scatter(valley_wl, valley_val, color=color, marker="v",
                                s=50, zorder=5, edgecolors="black", linewidths=0.5)

        if all_wl:
            final_x_min = x_min if x_min is not None else wl_min_auto
            final_x_max = x_max if x_max is not None else wl_max_auto
            if final_x_min != final_x_max:
                self.ax.set_xlim(final_x_min, final_x_max)

            final_y_min = y_min if y_min is not None else y_min_auto
            final_y_max = y_max if y_max is not None else y_max_auto
            if final_y_min != final_y_max:
                self.ax.set_ylim(final_y_min, final_y_max)

        x_labels = {"nm": "波长 (nm)", "um": "波长 (μm)", "cm-1": "波数 (cm⁻¹)"}
        y_labels = {"AU": "吸光度 (AU)", "mAU": "吸光度 (mAU)", "%": "透射率 (%)", "T": "透射率 (T)"}

        self.ax.set_xlabel(x_labels.get(self._x_unit, "波长"), fontsize=12)
        self.ax.set_ylabel(y_labels.get(self._y_unit, "光强"), fontsize=12)
        self.ax.set_title("光谱对比图谱", fontsize=14)
        self.ax.grid(self._show_grid, alpha=0.3)
        self.ax.tick_params(labelsize=10)

        if self._show_legend and self._spectra:
            self.ax.legend(loc="best", fontsize=9, framealpha=0.8)

        self.fig.tight_layout()
        self.draw()

    def export_png(self, filepath: str, dpi: int = 300, width_inches: float = 12, height_inches: float = 8):
        self.fig.set_size_inches(width_inches, height_inches)
        self.fig.savefig(filepath, dpi=dpi, bbox_inches="tight", facecolor="white", edgecolor="none")
        self.fig.set_size_inches(10, 7)
        self.draw()

    def get_spectra_names(self) -> list[str]:
        return [s.name for s in self._spectra]


class SpectrumToolbar(NavigationToolbar):
    def __init__(self, canvas, parent=None):
        super().__init__(canvas, parent)
