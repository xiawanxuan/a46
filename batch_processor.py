import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from data_exporter import export_excel, export_batch_csv, export_report
from optical_calculator import (
    calculate_area,
    calculate_bandwidth,
    calculate_peak_valley,
    convert_wavelength_unit,
)
from plot_canvas import SpectrumCanvas
from spectrum_parser import SpectrumData, parse_batch, detect_format


SUPPORTED_EXTENSIONS = {".csv", ".txt", ".tsv", ".dat", ".spc", ".spa", ".spa"}


@dataclass
class BatchResult:
    directory: str = ""
    total_files: int = 0
    parsed_files: int = 0
    failed_files: int = 0
    spectra: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    output_files: list = field(default_factory=list)


def scan_directory(directory: str, recursive: bool = True,
                   extensions: Optional[set] = None) -> list[str]:
    if extensions is None:
        extensions = SUPPORTED_EXTENSIONS

    dir_path = Path(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        raise ValueError(f"目录不存在: {directory}")

    filepaths = []
    if recursive:
        for root, _, files in os.walk(dir_path):
            for fname in files:
                ext = Path(fname).suffix.lower()
                if ext in extensions:
                    filepaths.append(str(Path(root) / fname))
    else:
        for fname in dir_path.iterdir():
            if fname.is_file() and fname.suffix.lower() in extensions:
                filepaths.append(str(fname))

    filepaths.sort(key=lambda p: Path(p).name.lower())
    return filepaths


def batch_parse_directory(directory: str, recursive: bool = True,
                          extensions: Optional[set] = None,
                          progress_cb: Optional[Callable[[int, int, str], None]] = None
                          ) -> BatchResult:
    result = BatchResult(directory=directory)

    filepaths = scan_directory(directory, recursive, extensions)
    result.total_files = len(filepaths)

    if result.total_files == 0:
        return result

    spectra = parse_batch(filepaths)
    result.spectra = [s for s in spectra if s.wavelength.size > 0 and "error" not in s.metadata]
    result.errors = [s for s in spectra if "error" in s.metadata]
    result.parsed_files = len(result.spectra)
    result.failed_files = len(result.errors)

    if progress_cb:
        progress_cb(result.total_files, result.parsed_files, "")

    return result


def batch_compute_summary(spectra: list[SpectrumData],
                          x_unit: str = "nm",
                          y_mode: str = "absorbance") -> list[dict]:
    from optical_calculator import (
        absorbance_to_transmittance,
        convert_absorbance_unit,
        convert_transmittance_unit,
        transmittance_to_absorbance,
    )

    results = []
    for spec in spectra:
        wl = convert_wavelength_unit(spec.wavelength, "nm", x_unit)
        val = spec.intensity.copy()

        if y_mode == "absorbance":
            y_data = (
                transmittance_to_absorbance(np.clip(val, 1e-10, None))
                if val.max() <= 100 and val.min() >= 0
                else val
            )
        elif y_mode == "transmittance":
            y_data = (
                absorbance_to_transmittance(val)
                if val.min() < 0 or val.max() > 100
                else val
            )
        else:
            y_data = val

        pv = calculate_peak_valley(wl, y_data)
        area = calculate_area(wl, y_data)
        bw = calculate_bandwidth(wl, y_data)

        entry = {
            "name": spec.name,
            "filepath": spec.filepath,
            "format": spec.format_type,
            "num_points": len(wl),
            "wl_min": float(wl.min()),
            "wl_max": float(wl.max()),
            "peak_wl": pv["global_max"]["wavelength"],
            "peak_value": pv["global_max"]["value"],
            "valley_wl": pv["global_min"]["wavelength"],
            "valley_value": pv["global_min"]["value"],
            "mean": pv["mean"],
            "std": pv["std"],
            "range": pv["range"],
            "area": area,
            "fwhm": bw if bw is not None else float("nan"),
            "peaks": pv.get("peaks", []),
            "valleys": pv.get("valleys", []),
        }
        results.append(entry)

    return results


def batch_plot_all(spectra: list[SpectrumData],
                   canvas: Optional[SpectrumCanvas] = None,
                   x_min: Optional[float] = None,
                   x_max: Optional[float] = None,
                   y_min: Optional[float] = None,
                   y_max: Optional[float] = None,
                   x_unit: str = "nm",
                   y_mode: str = "absorbance",
                   y_unit: str = "AU",
                   show_grid: bool = True,
                   show_legend: bool = True) -> SpectrumCanvas:
    if canvas is None:
        canvas = SpectrumCanvas()

    canvas.clear_spectra()
    canvas.set_x_unit(x_unit)
    canvas.set_y_mode(y_mode)
    canvas.set_y_unit(y_unit)
    canvas._show_grid = show_grid
    canvas._show_legend = show_legend

    for spec in spectra:
        canvas.add_spectrum(spec)

    canvas.plot_all(x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max)
    return canvas


def batch_export_excel(spectra: list[SpectrumData],
                       output_path: str,
                       x_unit: str = "nm",
                       y_mode: str = "absorbance",
                       y_unit: str = "AU",
                       include_metadata: bool = True) -> str:
    export_excel(spectra, output_path, x_unit, y_mode, y_unit, include_metadata)
    return output_path


def batch_export_summary_excel(spectra: list[SpectrumData],
                               output_path: str,
                               x_unit: str = "nm",
                               y_mode: str = "absorbance") -> str:
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ImportError("需要安装 openpyxl: pip install openpyxl")

    summaries = batch_compute_summary(spectra, x_unit, y_mode)

    wb = Workbook()
    ws = wb.active
    ws.title = "批量分析汇总"

    headers = [
        "序号", "文件名", "格式", "数据点数",
        "波长最小", "波长最大",
        "峰值波长", "峰值",
        "谷值波长", "谷值",
        "均值", "标准差", "极差",
        "积分面积", "半高全宽(FWHM)",
    ]
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = cell.font.copy(bold=True)

    for row_idx, entry in enumerate(summaries, 2):
        ws.cell(row=row_idx, column=1, value=row_idx - 1)
        ws.cell(row=row_idx, column=2, value=entry["name"])
        ws.cell(row=row_idx, column=3, value=entry["format"].upper())
        ws.cell(row=row_idx, column=4, value=entry["num_points"])
        ws.cell(row=row_idx, column=5, value=round(entry["wl_min"], 3))
        ws.cell(row=row_idx, column=6, value=round(entry["wl_max"], 3))
        ws.cell(row=row_idx, column=7, value=round(entry["peak_wl"], 3))
        ws.cell(row=row_idx, column=8, value=round(entry["peak_value"], 4))
        ws.cell(row=row_idx, column=9, value=round(entry["valley_wl"], 3))
        ws.cell(row=row_idx, column=10, value=round(entry["valley_value"], 4))
        ws.cell(row=row_idx, column=11, value=round(entry["mean"], 4))
        ws.cell(row=row_idx, column=12, value=round(entry["std"], 4))
        ws.cell(row=row_idx, column=13, value=round(entry["range"], 4))
        ws.cell(row=row_idx, column=14, value=round(entry["area"], 4))
        ws.cell(row=row_idx, column=15, value=round(entry["fwhm"], 3) if not np.isnan(entry["fwhm"]) else "N/A")

    for col_idx in range(1, len(headers) + 1):
        ws.column_dimensions[chr(64 + col_idx) if col_idx <= 26 else "A"].width = 14

    ws2 = wb.create_sheet(title="详细峰谷信息")
    headers2 = ["序号", "文件名", "峰/谷", "排名", "波长", "值"]
    for col_idx, header in enumerate(headers2, 1):
        cell = ws2.cell(row=1, column=col_idx, value=header)
        cell.font = cell.font.copy(bold=True)

    row_idx = 2
    for entry_idx, entry in enumerate(summaries, 1):
        for rank, peak in enumerate(entry.get("peaks", [])[:5], 1):
            ws2.cell(row=row_idx, column=1, value=entry_idx)
            ws2.cell(row=row_idx, column=2, value=entry["name"])
            ws2.cell(row=row_idx, column=3, value="峰")
            ws2.cell(row=row_idx, column=4, value=rank)
            ws2.cell(row=row_idx, column=5, value=round(peak["wavelength"], 3))
            ws2.cell(row=row_idx, column=6, value=round(peak["value"], 4))
            row_idx += 1

        for rank, valley in enumerate(entry.get("valleys", [])[:5], 1):
            ws2.cell(row=row_idx, column=1, value=entry_idx)
            ws2.cell(row=row_idx, column=2, value=entry["name"])
            ws2.cell(row=row_idx, column=3, value="谷")
            ws2.cell(row=row_idx, column=4, value=rank)
            ws2.cell(row=row_idx, column=5, value=round(valley["wavelength"], 3))
            ws2.cell(row=row_idx, column=6, value=round(valley["value"], 4))
            row_idx += 1

    info_ws = wb.create_sheet(title="导出信息", index=0)
    info_ws.cell(row=1, column=1, value="批量光谱分析汇总报告")
    info_ws.cell(row=1, column=1).font = info_ws.cell(row=1, column=1).font.copy(bold=True, size=14)
    info_ws.cell(row=2, column=1, value=f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    info_ws.cell(row=3, column=1, value=f"光谱文件总数: {len(summaries)}")
    info_ws.cell(row=4, column=1, value=f"横轴单位: {x_unit}")
    info_ws.cell(row=5, column=1, value=f"纵轴模式: {y_mode}")

    wb.save(output_path)
    return output_path


def batch_export_pngs(spectra: list[SpectrumData],
                      output_dir: str,
                      x_unit: str = "nm",
                      y_mode: str = "absorbance",
                      y_unit: str = "AU",
                      dpi: int = 300,
                      width_inches: float = 12,
                      height_inches: float = 8,
                      combined: bool = True,
                      individual: bool = False) -> list[str]:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    output_files = []

    if combined and spectra:
        canvas = SpectrumCanvas()
        batch_plot_all(spectra, canvas=canvas, x_unit=x_unit, y_mode=y_mode, y_unit=y_unit)
        combined_file = out_path / f"combined_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        canvas.export_png(str(combined_file), dpi=dpi, width_inches=width_inches, height_inches=height_inches)
        output_files.append(str(combined_file))

    if individual:
        for spec in spectra:
            canvas = SpectrumCanvas()
            canvas.clear_spectra()
            canvas.set_x_unit(x_unit)
            canvas.set_y_mode(y_mode)
            canvas.set_y_unit(y_unit)
            canvas.add_spectrum(spec)
            canvas.plot_all()
            fname = f"{spec.name}.png"
            fpath = out_path / fname
            canvas.export_png(str(fpath), dpi=dpi, width_inches=width_inches, height_inches=height_inches)
            output_files.append(str(fpath))

    return output_files


def process_folder(directory: str,
                   output_dir: Optional[str] = None,
                   recursive: bool = True,
                   x_unit: str = "nm",
                   y_mode: str = "absorbance",
                   y_unit: str = "AU",
                   export_excel_result: bool = True,
                   export_summary: bool = True,
                   export_csv_files: bool = False,
                   export_png_combined: bool = True,
                   export_png_individual: bool = False,
                   export_report_txt: bool = False,
                   progress_cb: Optional[Callable[[int, int, str], None]] = None,
                   ) -> BatchResult:
    result = batch_parse_directory(directory, recursive=recursive, progress_cb=progress_cb)

    if result.parsed_files == 0:
        return result

    if output_dir is None:
        output_dir = str(Path(directory) / "spectrolab_output")

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if export_excel_result:
        excel_path = out_path / f"batch_result_{timestamp}.xlsx"
        try:
            batch_export_excel(result.spectra, str(excel_path), x_unit, y_mode, y_unit)
            result.output_files.append(str(excel_path))
        except ImportError:
            pass

    if export_summary:
        summary_path = out_path / f"batch_summary_{timestamp}.xlsx"
        try:
            batch_export_summary_excel(result.spectra, str(summary_path), x_unit, y_mode)
            result.output_files.append(str(summary_path))
        except ImportError:
            pass

    if export_csv_files:
        csv_dir = out_path / "csv_files"
        try:
            csv_files = export_batch_csv(result.spectra, str(csv_dir), x_unit, y_mode, y_unit)
            result.output_files.extend(csv_files)
        except Exception:
            pass

    if export_png_combined or export_png_individual:
        png_dir = out_path / "png_plots"
        try:
            png_files = batch_export_pngs(
                result.spectra,
                str(png_dir),
                x_unit=x_unit,
                y_mode=y_mode,
                y_unit=y_unit,
                combined=export_png_combined,
                individual=export_png_individual,
            )
            result.output_files.extend(png_files)
        except Exception:
            pass

    if export_report_txt:
        report_path = out_path / f"batch_report_{timestamp}.txt"
        try:
            export_report(result.spectra, str(report_path), x_unit, y_mode, y_unit)
            result.output_files.append(str(report_path))
        except Exception:
            pass

    return result
