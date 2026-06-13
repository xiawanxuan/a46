import csv
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np


@dataclass
class SpectrumData:
    name: str = ""
    filepath: str = ""
    format_type: str = ""
    wavelength: np.ndarray = field(default_factory=lambda: np.array([]))
    intensity: np.ndarray = field(default_factory=lambda: np.array([]))
    metadata: dict = field(default_factory=dict)


def detect_format(filepath: str) -> str:
    path = Path(filepath)
    ext = path.suffix.lower()
    if ext == ".spc":
        return "spc"
    if ext == ".csv":
        return "csv"
    if ext in (".txt", ".tsv", ".dat"):
        return "txt"
    try:
        with open(filepath, "rb") as f:
            header = f.read(4)
            if header[:2] == b"\x4d\x46" or header[0:1] in (b"\x80", b"\x81", b"\x82", b"\x83", b"\x84", b"\x85"):
                return "spc"
    except Exception:
        pass
    return "csv"


def parse_spectrum(filepath: str) -> SpectrumData:
    fmt = detect_format(filepath)
    if fmt == "spc":
        return _parse_spc(filepath)
    if fmt == "txt":
        return _parse_txt(filepath)
    return _parse_csv(filepath)


def _parse_csv(filepath: str) -> SpectrumData:
    data = SpectrumData()
    data.filepath = filepath
    data.format_type = "csv"
    data.name = Path(filepath).stem

    wavelengths = []
    intensities = []
    metadata = {}

    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.reader(f)
        header_lines = []
        data_started = False
        for row in reader:
            if not row:
                continue
            stripped = [c.strip() for c in row]
            is_numeric_row = True
            numeric_vals = []
            for c in stripped:
                if not c:
                    is_numeric_row = False
                    break
                try:
                    numeric_vals.append(float(c))
                except ValueError:
                    is_numeric_row = False
                    break

            if is_numeric_row and len(numeric_vals) >= 2:
                data_started = True
                wavelengths.append(numeric_vals[0])
                intensities.append(numeric_vals[1])
            elif not data_started:
                header_lines.append(stripped)
                if len(stripped) >= 2:
                    metadata[stripped[0]] = stripped[1]
                elif len(stripped) == 1:
                    metadata[stripped[0]] = ""

    data.wavelength = np.array(wavelengths)
    data.intensity = np.array(intensities)
    data.metadata = metadata
    return data


def _parse_txt(filepath: str) -> SpectrumData:
    data = SpectrumData()
    data.filepath = filepath
    data.format_type = "txt"
    data.name = Path(filepath).stem

    wavelengths = []
    intensities = []
    metadata = {}

    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            if line.startswith("#") or line.startswith(";") or line.startswith("!"):
                parts = line[1:].strip()
                if "=" in parts:
                    k, v = parts.split("=", 1)
                    metadata[k.strip()] = v.strip()
                continue

            parts = None
            for sep in ["\t", ",", " ", ";"]:
                trial = line.split(sep)
                trial = [p.strip() for p in trial if p.strip()]
                if len(trial) >= 2:
                    parts = trial
                    break

            if parts is None:
                continue

            try:
                w = float(parts[0])
                i = float(parts[1])
                wavelengths.append(w)
                intensities.append(i)
            except ValueError:
                if "=" in line:
                    k, v = line.split("=", 1)
                    metadata[k.strip()] = v.strip()

    data.wavelength = np.array(wavelengths)
    data.intensity = np.array(intensities)
    data.metadata = metadata
    return data


def _parse_spc(filepath: str) -> SpectrumData:
    data = SpectrumData()
    data.filepath = filepath
    data.format_type = "spc"
    data.name = Path(filepath).stem

    with open(filepath, "rb") as f:
        content = f.read()

    if len(content) < 256:
        raise ValueError("SPC file too small")

    ftflgs = content[0]
    fversn = content[1]
    fexp = struct.unpack_from("<h", content, 2)[0]
    fnpts = struct.unpack_from("<i", content, 4)[0]
    ffirst = struct.unpack_from("<f", content, 8)[0]
    flast = struct.unpack_from("<f", content, 12)[0]

    fxcmt_len = struct.unpack_from("<i", content, 216)[0] if len(content) > 220 else 0
    try:
        flen = struct.unpack_from("<i", content, 212)[0]
    except struct.error:
        flen = 0

    metadata = {
        "version": fversn,
        "flags": ftflgs,
        "exponent": fexp,
        "npts": fnpts,
        "first_x": ffirst,
        "last_x": flast,
    }

    if fnpts > 1:
        step = (flast - ffirst) / (fnpts - 1)
        wavelength = ffirst + np.arange(fnpts) * step
    else:
        wavelength = np.array([ffirst])

    is_multifile = bool(ftflgs & 0x80)
    ts_sub = bool(ftflgs & 0x01)
    tcgram = bool(ftflgs & 0x04)
    even_x = bool(ftflgs & 0x10) if (ftflgs & 0x10) else True

    offset = 512
    if is_multifile:
        sub_count = 0
        if len(content) > 514:
            sub_count = struct.unpack_from("<h", content, 514)[0] or 1

        all_intensities = []
        sub_offset = offset

        for _ in range(sub_count):
            if sub_offset + 32 > len(content):
                break
            sub_fnpts = struct.unpack_from("<i", content, sub_offset)[0]
            sub_exp = struct.unpack_from("<f", content, sub_offset + 12)[0] if len(content) > sub_offset + 16 else 0

            y_offset = sub_offset + 32
            if ts_sub:
                y_offset = sub_offset + 44

            sub_bytes = 4
            y_size = sub_fnpts * sub_bytes
            if y_offset + y_size > len(content):
                break

            try:
                y_raw = np.frombuffer(content, dtype="<f", count=sub_fnpts, offset=y_offset)
                all_intensities.append(y_raw)
            except Exception:
                break

            sub_offset = y_offset + y_size
            remaining = len(content) - sub_offset
            if remaining > 12:
                sublog = struct.unpack_from("<h", content, sub_offset + 10)[0] if len(content) > sub_offset + 12 else 0
                sub_offset += 32 + sublog

        if all_intensities:
            if len(all_intensities) == 1:
                intensity = all_intensities[0].copy()
            else:
                max_len = max(len(arr) for arr in all_intensities)
                padded = []
                for arr in all_intensities:
                    if len(arr) < max_len:
                        padded_arr = np.zeros(max_len)
                        padded_arr[: len(arr)] = arr
                        padded.append(padded_arr)
                    else:
                        padded.append(arr)
                intensity = np.mean(padded, axis=0)
                if len(wavelength) != len(intensity):
                    if len(all_intensities[0]) == fnpts:
                        wavelength = np.linspace(ffirst, flast, fnpts)
                    else:
                        wavelength = np.linspace(ffirst, flast, len(intensity))
        else:
            intensity = np.zeros(fnpts)
    else:
        y_offset = offset
        if y_offset + fnpts * 4 <= len(content):
            try:
                intensity = np.frombuffer(content, dtype="<f", count=fnpts, offset=y_offset).copy()
            except Exception:
                intensity = np.zeros(fnpts)
        else:
            intensity = np.zeros(fnpts)

    if len(intensity) != len(wavelength):
        min_len = min(len(intensity), len(wavelength))
        intensity = intensity[:min_len]
        wavelength = wavelength[:min_len]

    data.wavelength = wavelength
    data.intensity = intensity
    data.metadata = metadata
    return data


def parse_batch(filepaths: list[str]) -> list[SpectrumData]:
    results = []
    for fp in filepaths:
        try:
            spec = parse_spectrum(fp)
            if spec.wavelength.size > 0:
                results.append(spec)
        except Exception as e:
            spec = SpectrumData()
            spec.filepath = fp
            spec.name = Path(fp).stem
            spec.metadata["error"] = str(e)
            results.append(spec)
    return results
