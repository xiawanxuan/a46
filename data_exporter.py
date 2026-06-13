import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np

from optical_calculator import (
    absorbance_to_transmittance,
    calculate_area,
    calculate_bandwidth,
    calculate_peak_valley,
    convert_absorbance_unit,
    convert_transmittance_unit,
    convert_wavelength_unit,
    transmittance_to_absorbance,
)
from spectrum_parser import SpectrumData


def export_single_csv(spectrum: SpectrumData, filepath: str,
                      x_unit: str = "nm", y_mode: str = "absorbance", y_unit: str = "AU",
                      include_metadata: bool = True):
    wl = convert_wavelength_unit(spectrum.wavelength, "nm", x_unit)

    if y_mode == "absorbance":
        y_data = transmittance_to_absorbance(
            np.clip(spectrum.intensity, 1e-10, None)
        ) if spectrum.intensity.max() <= 100 and spectrum.intensity.min() >= 0 else spectrum.intensity
        y_data = convert_absorbance_unit(y_data, "AU", y_unit)
    elif y_mode == "transmittance":
        y_data = absorbance_to_transmittance(
            spectrum.intensity
        ) if spectrum.intensity.min() < 0 or spectrum.intensity.max() > 100 else spectrum.intensity
        y_data = convert_transmittance_unit(y_data, "%", y_unit)
    else:
        y_data = spectrum.intensity

    x_headers = {"nm": "波长(nm)", "um": "波长(μm)", "cm-1": "波数(cm⁻¹)"}
    y_headers = {"AU": "吸光度(AU)", "mAU": "吸光度(mAU)", "%": "透射率(%)", "T": "透射率(T)"}

    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if include_metadata:
            writer.writerow([f"# 文件: {spectrum.name}"])
            writer.writerow([f"# 格式: {spectrum.format_type}"])
            writer.writerow([f"# 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
            for k, v in spectrum.metadata.items():
                writer.writerow([f"# {k}: {v}"])

        writer.writerow([x_headers.get(x_unit, "波长"), y_headers.get(y_unit, "光强")])
        for i in range(len(wl)):
            writer.writerow([f"{wl[i]:.4f}", f"{y_data[i]:.6f}"])


def export_batch_csv(spectra: list[SpectrumData], dirpath: str,
                     x_unit: str = "nm", y_mode: str = "absorbance", y_unit: str = "AU",
                     include_metadata: bool = True):
    out_dir = Path(dirpath)
    out_dir.mkdir(parents=True, exist_ok=True)
    exported = []
    for spec in spectra:
        fname = f"{spec.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        fpath = out_dir / fname
        export_single_csv(spec, str(fpath), x_unit, y_mode, y_unit, include_metadata)
        exported.append(str(fpath))
    return exported


def export_merged_csv(spectra: list[SpectrumData], filepath: str,
                      x_unit: str = "nm", y_mode: str = "absorbance", y_unit: str = "AU",
                      include_metadata: bool = True):
    x_headers = {"nm": "波长(nm)", "um": "波长(μm)", "cm-1": "波数(cm⁻¹)"}
    y_headers = {"AU": "吸光度(AU)", "mAU": "吸光度(mAU)", "%": "透射率(%)", "T": "透射率(T)"}

    all_wl = []
    all_y = []
    for spec in spectra:
        wl = convert_wavelength_unit(spec.wavelength, "nm", x_unit)
        if y_mode == "absorbance":
            y_data = transmittance_to_absorbance(
                np.clip(spec.intensity, 1e-10, None)
            ) if spec.intensity.max() <= 100 and spec.intensity.min() >= 0 else spec.intensity
            y_data = convert_absorbance_unit(y_data, "AU", y_unit)
        elif y_mode == "transmittance":
            y_data = absorbance_to_transmittance(
                spec.intensity
            ) if spec.intensity.min() < 0 or spec.intensity.max() > 100 else spec.intensity
            y_data = convert_transmittance_unit(y_data, "%", y_unit)
        else:
            y_data = spec.intensity
        all_wl.append(wl)
        all_y.append(y_data)

    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if include_metadata:
            writer.writerow([f"# 合并导出 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"])
            writer.writerow([f"# 共 {len(spectra)} 条光谱"])

        header = [x_headers.get(x_unit, "波长")]
        for spec in spectra:
            header.append(f"{spec.name}_{y_headers.get(y_unit, '光强')}")
        writer.writerow(header)

        max_len = max(len(w) for w in all_wl) if all_wl else 0
        for i in range(max_len):
            row = []
            has_wl = False
            for j, spec in enumerate(spectra):
                if i < len(all_wl[j]):
                    if not has_wl:
                        row.append(f"{all_wl[j][i]:.4f}")
                        has_wl = True
                    row.append(f"{all_y[j][i]:.6f}")
                else:
                    if not has_wl:
                        row.append("")
                    row.append("")
            if has_wl:
                writer.writerow(row)


def export_excel(spectra: list[SpectrumData], filepath: str,
                 x_unit: str = "nm", y_mode: str = "absorbance", y_unit: str = "AU",
                 include_metadata: bool = True):
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ImportError("需要安装 openpyxl: pip install openpyxl")

    wb = Workbook()
    wb.remove(wb.active)

    x_headers = {"nm": "波长(nm)", "um": "波长(μm)", "cm-1": "波数(cm⁻¹)"}
    y_headers = {"AU": "吸光度(AU)", "mAU": "吸光度(mAU)", "%": "透射率(%)", "T": "透射率(T)"}

    for spec in spectra:
        ws = wb.create_sheet(title=spec.name[:31])

        wl = convert_wavelength_unit(spec.wavelength, "nm", x_unit)
        if y_mode == "absorbance":
            y_data = transmittance_to_absorbance(
                np.clip(spec.intensity, 1e-10, None)
            ) if spec.intensity.max() <= 100 and spec.intensity.min() >= 0 else spec.intensity
            y_data = convert_absorbance_unit(y_data, "AU", y_unit)
        elif y_mode == "transmittance":
            y_data = absorbance_to_transmittance(
                spec.intensity
            ) if spec.intensity.min() < 0 or spec.intensity.max() > 100 else spec.intensity
            y_data = convert_transmittance_unit(y_data, "%", y_unit)
        else:
            y_data = spec.intensity

        row = 1
        if include_metadata:
            ws.cell(row=row, column=1, value=f"文件: {spec.name}")
            row += 1
            ws.cell(row=row, column=1, value=f"格式: {spec.format_type}")
            row += 1
            ws.cell(row=row, column=1, value=f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            row += 1
            for k, v in spec.metadata.items():
                ws.cell(row=row, column=1, value=f"{k}: {v}")
                row += 1
            row += 1

        ws.cell(row=row, column=1, value=x_headers.get(x_unit, "波长"))
        ws.cell(row=row, column=2, value=y_headers.get(y_unit, "光强"))
        row += 1

        for i in range(len(wl)):
            ws.cell(row=row, column=1, value=round(float(wl[i]), 4))
            ws.cell(row=row, column=2, value=round(float(y_data[i]), 6))
            row += 1

    summary_ws = wb.create_sheet(title="分析汇总", index=0)
    summary_ws.cell(row=1, column=1, value="光谱名称")
    summary_ws.cell(row=1, column=2, value="峰值波长")
    summary_ws.cell(row=1, column=3, value="峰值")
    summary_ws.cell(row=1, column=4, value="谷值波长")
    summary_ws.cell(row=1, column=5, value="谷值")
    summary_ws.cell(row=1, column=6, value="均值")
    summary_ws.cell(row=1, column=7, value="标准差")
    summary_ws.cell(row=1, column=8, value="面积")

    row = 2
    for spec in spectra:
        wl = convert_wavelength_unit(spec.wavelength, "nm", x_unit)
        if y_mode == "absorbance":
            y_data = transmittance_to_absorbance(
                np.clip(spec.intensity, 1e-10, None)
            ) if spec.intensity.max() <= 100 and spec.intensity.min() >= 0 else spec.intensity
            y_data = convert_absorbance_unit(y_data, "AU", y_unit)
        elif y_mode == "transmittance":
            y_data = absorbance_to_transmittance(
                spec.intensity
            ) if spec.intensity.min() < 0 or spec.intensity.max() > 100 else spec.intensity
            y_data = convert_transmittance_unit(y_data, "%", y_unit)
        else:
            y_data = spec.intensity

        pv = calculate_peak_valley(wl, y_data)
        area = calculate_area(wl, y_data)

        summary_ws.cell(row=row, column=1, value=spec.name)
        summary_ws.cell(row=row, column=2, value=round(pv["global_max"]["wavelength"], 2))
        summary_ws.cell(row=row, column=3, value=round(pv["global_max"]["value"], 4))
        summary_ws.cell(row=row, column=4, value=round(pv["global_min"]["wavelength"], 2))
        summary_ws.cell(row=row, column=5, value=round(pv["global_min"]["value"], 4))
        summary_ws.cell(row=row, column=6, value=round(pv["mean"], 4))
        summary_ws.cell(row=row, column=7, value=round(pv["std"], 4))
        summary_ws.cell(row=row, column=8, value=round(area, 4))
        row += 1

    wb.save(filepath)


def export_report(spectra: list[SpectrumData], filepath: str,
                  x_unit: str = "nm", y_mode: str = "absorbance", y_unit: str = "AU"):
    lines = []
    lines.append("=" * 60)
    lines.append("光谱分析报告")
    lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"光谱数量: {len(spectra)}")
    lines.append("=" * 60)

    for spec in spectra:
        lines.append("")
        lines.append(f"--- {spec.name} ---")
        lines.append(f"文件路径: {spec.filepath}")
        lines.append(f"数据格式: {spec.format_type}")
        lines.append(f"数据点数: {len(spec.wavelength)}")

        wl = convert_wavelength_unit(spec.wavelength, "nm", x_unit)
        if y_mode == "absorbance":
            y_data = transmittance_to_absorbance(
                np.clip(spec.intensity, 1e-10, None)
            ) if spec.intensity.max() <= 100 and spec.intensity.min() >= 0 else spec.intensity
            y_data = convert_absorbance_unit(y_data, "AU", y_unit)
        elif y_mode == "transmittance":
            y_data = absorbance_to_transmittance(
                spec.intensity
            ) if spec.intensity.min() < 0 or spec.intensity.max() > 100 else spec.intensity
            y_data = convert_transmittance_unit(y_data, "%", y_unit)
        else:
            y_data = spec.intensity

        pv = calculate_peak_valley(wl, y_data)
        area = calculate_area(wl, y_data)
        bw = calculate_bandwidth(wl, y_data)

        lines.append(f"波长范围: {wl.min():.2f} ~ {wl.max():.2f}")
        lines.append(f"峰值波长: {pv['global_max']['wavelength']:.2f}  值: {pv['global_max']['value']:.4f}")
        lines.append(f"谷值波长: {pv['global_min']['wavelength']:.2f}  值: {pv['global_min']['value']:.4f}")
        lines.append(f"均值: {pv['mean']:.4f}  标准差: {pv['std']:.4f}")
        lines.append(f"面积: {area:.4f}")
        if bw is not None:
            lines.append(f"半高全宽(FWHM): {bw:.2f}")

        if pv["peaks"]:
            lines.append("主要峰值:")
            for i, p in enumerate(pv["peaks"][:5], 1):
                lines.append(f"  {i}. λ={p['wavelength']:.2f}  值={p['value']:.4f}")

        if pv["valleys"]:
            lines.append("主要谷值:")
            for i, v in enumerate(pv["valleys"][:5], 1):
                lines.append(f"  {i}. λ={v['wavelength']:.2f}  值={v['value']:.4f}")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
