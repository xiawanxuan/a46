from typing import Optional

import numpy as np


def intensity_to_absorbance(intensity: np.ndarray, reference: np.ndarray) -> np.ndarray:
    ref = np.where(reference == 0, 1e-10, reference)
    ratio = intensity / ref
    ratio = np.clip(ratio, 1e-10, None)
    return -np.log10(ratio)


def intensity_to_transmittance(intensity: np.ndarray, reference: np.ndarray) -> np.ndarray:
    ref = np.where(reference == 0, 1e-10, reference)
    return (intensity / ref) * 100.0


def absorbance_to_transmittance(absorbance: np.ndarray) -> np.ndarray:
    return 10.0 ** (-absorbance) * 100.0


def transmittance_to_absorbance(transmittance: np.ndarray) -> np.ndarray:
    t = np.clip(transmittance, 1e-10, None)
    return -np.log10(t / 100.0)


def find_peaks(wavelength: np.ndarray, intensity: np.ndarray, num_peaks: int = 5) -> list[dict]:
    if len(wavelength) < 3 or len(intensity) < 3:
        return []

    peaks = []
    for i in range(1, len(intensity) - 1):
        if intensity[i] > intensity[i - 1] and intensity[i] > intensity[i + 1]:
            peaks.append({
                "index": i,
                "wavelength": float(wavelength[i]),
                "value": float(intensity[i]),
            })

    peaks.sort(key=lambda p: p["value"], reverse=True)
    return peaks[:num_peaks]


def find_valleys(wavelength: np.ndarray, intensity: np.ndarray, num_valleys: int = 5) -> list[dict]:
    if len(wavelength) < 3 or len(intensity) < 3:
        return []

    valleys = []
    for i in range(1, len(intensity) - 1):
        if intensity[i] < intensity[i - 1] and intensity[i] < intensity[i + 1]:
            valleys.append({
                "index": i,
                "wavelength": float(wavelength[i]),
                "value": float(intensity[i]),
            })

    valleys.sort(key=lambda v: v["value"])
    return valleys[:num_valleys]


def calculate_peak_valley(wavelength: np.ndarray, intensity: np.ndarray) -> dict:
    max_idx = int(np.argmax(intensity))
    min_idx = int(np.argmin(intensity))

    peaks = find_peaks(wavelength, intensity)
    valleys = find_valleys(wavelength, intensity)

    return {
        "global_max": {
            "wavelength": float(wavelength[max_idx]),
            "value": float(intensity[max_idx]),
        },
        "global_min": {
            "wavelength": float(wavelength[min_idx]),
            "value": float(intensity[min_idx]),
        },
        "peaks": peaks,
        "valleys": valleys,
        "mean": float(np.mean(intensity)),
        "std": float(np.std(intensity)),
        "range": float(np.ptp(intensity)),
    }


def calculate_area(wavelength: np.ndarray, intensity: np.ndarray,
                   wl_start: Optional[float] = None, wl_end: Optional[float] = None) -> float:
    if wl_start is not None or wl_end is not None:
        mask = np.ones(len(wavelength), dtype=bool)
        if wl_start is not None:
            mask &= wavelength >= wl_start
        if wl_end is not None:
            mask &= wavelength <= wl_end
        wl = wavelength[mask]
        it = intensity[mask]
    else:
        wl = wavelength
        it = intensity

    if len(wl) < 2:
        return 0.0
    trapz_fn = getattr(np, "trapezoid", None) or np.trapz
    return float(trapz_fn(it, wl))


def calculate_bandwidth(wavelength: np.ndarray, intensity: np.ndarray,
                        peak_wavelength: Optional[float] = None) -> Optional[float]:
    max_idx = int(np.argmax(intensity))
    if peak_wavelength is not None:
        idx_diffs = np.abs(wavelength - peak_wavelength)
        max_idx = int(np.argmin(idx_diffs))

    peak_val = intensity[max_idx]
    half_max = peak_val / 2.0

    left_idx = max_idx
    for i in range(max_idx, -1, -1):
        if intensity[i] <= half_max:
            left_idx = i
            break

    right_idx = max_idx
    for i in range(max_idx, len(intensity)):
        if intensity[i] <= half_max:
            right_idx = i
            break

    if left_idx < right_idx:
        if left_idx > 0:
            frac = (half_max - intensity[left_idx + 1]) / (intensity[left_idx] - intensity[left_idx + 1])
            left_wl = wavelength[left_idx] * frac + wavelength[left_idx + 1] * (1 - frac)
        else:
            left_wl = wavelength[left_idx]

        if right_idx < len(intensity) - 1:
            frac = (half_max - intensity[right_idx - 1]) / (intensity[right_idx] - intensity[right_idx - 1])
            right_wl = wavelength[right_idx] * frac + wavelength[right_idx - 1] * (1 - frac)
        else:
            right_wl = wavelength[right_idx]

        return float(abs(right_wl - left_wl))

    return None


def convert_wavelength_unit(wavelength: np.ndarray, from_unit: str, to_unit: str) -> np.ndarray:
    if from_unit == to_unit:
        return wavelength.copy()

    if from_unit == "nm" and to_unit == "um":
        return wavelength / 1000.0
    if from_unit == "um" and to_unit == "nm":
        return wavelength * 1000.0
    if from_unit == "nm" and to_unit == "cm-1":
        return np.where(wavelength != 0, 1e7 / wavelength, 0.0)
    if from_unit == "cm-1" and to_unit == "nm":
        return np.where(wavelength != 0, 1e7 / wavelength, 0.0)
    if from_unit == "um" and to_unit == "cm-1":
        nm = wavelength * 1000.0
        return np.where(nm != 0, 1e7 / nm, 0.0)
    if from_unit == "cm-1" and to_unit == "um":
        nm = np.where(wavelength != 0, 1e7 / wavelength, 0.0)
        return nm / 1000.0

    return wavelength.copy()


def convert_absorbance_unit(absorbance: np.ndarray, from_unit: str, to_unit: str) -> np.ndarray:
    if from_unit == to_unit:
        return absorbance.copy()
    if from_unit == "AU" and to_unit == "mAU":
        return absorbance * 1000.0
    if from_unit == "mAU" and to_unit == "AU":
        return absorbance / 1000.0
    return absorbance.copy()


def convert_transmittance_unit(transmittance: np.ndarray, from_unit: str, to_unit: str) -> np.ndarray:
    if from_unit == to_unit:
        return transmittance.copy()
    if from_unit == "%" and to_unit == "ratio":
        return transmittance / 100.0
    if from_unit == "ratio" and to_unit == "%":
        return transmittance * 100.0
    return transmittance.copy()
