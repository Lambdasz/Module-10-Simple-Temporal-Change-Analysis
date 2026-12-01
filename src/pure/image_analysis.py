"""
Pure Pixel Analysis untuk citra drone nyata (100% Pure, Zero Mutation, Zero I/O).

Menggunakan rumus Excess Green (ExG) yang identik dengan
`src-tauri/src/modules/module_10/coverage.rs`:
  ExG = 2 * G - R - B > 20.0
"""

from functools import reduce
from typing import Any, Dict, Mapping, Sequence, Tuple

EXCESS_GREEN_THRESHOLD: float = 20.0
CANOPY_EXG_THRESHOLD: float = 42.0
SECTOR_NAMES: Tuple[str, str, str] = ("sektor-barat", "sektor-tengah", "sektor-timur")


def is_vegetation_pixel(red: int, green: int, blue: int) -> bool:
    """Rumus ExG murni persis `coverage.rs`: 2G - R - B > 20."""
    return (2.0 * green - red - blue) > EXCESS_GREEN_THRESHOLD


def classify_pixel_land_cover(red: int, green: int, blue: int) -> str:
    """Klasifikasi tutupan lahan berbasis RGB murni untuk satu piksel citra udara."""
    if is_vegetation_pixel(red, green, blue):
        return "vegetation"
    if blue > red + 12 and blue > green + 5:
        return "water"
    if red > blue + 20 and red >= green and green > blue + 8:
        return "bare_soil"
    return "built_area"


def _sector_index(x: int, width: int) -> int:
    if width <= 0:
        return 0
    idx = (x * 3) // width
    return 2 if idx > 2 else idx


def _summarize_sector(pixels: Sequence[Tuple[int, int, int]]) -> Dict[str, Any]:
    total = len(pixels)
    if total == 0:
        return {
            "sampled_pixels": 0,
            "vegetation_pixels": 0,
            "vegetation_pct": 0.0,
            "dominant_class": "bare_soil",
            "estimated_trees": 0,
        }

    initial = {
        "vegetation": 0,
        "water": 0,
        "bare_soil": 0,
        "built_area": 0,
        "canopy": 0,
    }

    counts = reduce(
        lambda acc, rgb: {
            **acc,
            classify_pixel_land_cover(rgb[0], rgb[1], rgb[2]): acc[
                classify_pixel_land_cover(rgb[0], rgb[1], rgb[2])
            ]
            + 1,
            "canopy": acc["canopy"]
            + (1 if (2.0 * rgb[1] - rgb[0] - rgb[2]) > CANOPY_EXG_THRESHOLD else 0),
        },
        pixels,
        initial,
    )

    class_counts = (
        ("vegetation", counts["vegetation"]),
        ("water", counts["water"]),
        ("bare_soil", counts["bare_soil"]),
        ("built_area", counts["built_area"]),
    )
    dominant_class = max(class_counts, key=lambda kv: kv[1])[0]
    veg_pct = round((counts["vegetation"] / total) * 100.0, 2)
    # Estimasi deterministik jumlah tajuk pohon dari kepadatan piksel kanopi hijau pekat
    estimated_trees = max(0, round(counts["canopy"] / 180))

    return {
        "sampled_pixels": total,
        "vegetation_pixels": counts["vegetation"],
        "vegetation_pct": veg_pct,
        "dominant_class": dominant_class,
        "estimated_trees": estimated_trees,
    }


def analyze_rgba_grid_by_sector(
    width: int,
    height: int,
    rgba_pixels: Sequence[Tuple[int, int, int, int]],
) -> Dict[str, Any]:
    """
    Pure function: menganalisis grid piksel RGBA citra drone nyata (mengabaikan piksel
    NoData transparan dengan alpha <= 10) dan memecahnya menjadi 3 sektor spasial
    (`sektor-barat`, `sektor-tengah`, `sektor-timur`).
    """
    if width <= 0 or height <= 0:
        raise ValueError("Dimensi citra harus lebih besar dari nol")

    sector_buckets = tuple(
        tuple(
            (rgba_pixels[y * width + x][0], rgba_pixels[y * width + x][1], rgba_pixels[y * width + x][2])
            for y in range(height)
            for x in range(width)
            if _sector_index(x, width) == s_idx and rgba_pixels[y * width + x][3] > 10
        )
        for s_idx in range(3)
    )

    sector_stats = {
        SECTOR_NAMES[i]: _summarize_sector(sector_buckets[i])
        for i in range(3)
    }

    total_sampled = sum(s["sampled_pixels"] for s in sector_stats.values())
    total_veg = sum(s["vegetation_pixels"] for s in sector_stats.values())
    overall_pct = (
        round((total_veg / total_sampled) * 100.0, 2) if total_sampled > 0 else 0.0
    )

    return {
        "overall_vegetation_pct": overall_pct,
        "sampled_pixels": total_sampled,
        "vegetation_pixels": total_veg,
        "vegetation_coverage": {
            name: stats["vegetation_pct"] for name, stats in sector_stats.items()
        },
        "land_cover": {
            name: stats["dominant_class"] for name, stats in sector_stats.items()
        },
        "tree_count": {
            name: stats["estimated_trees"] for name, stats in sector_stats.items()
        },
    }


def build_sector_geometries(
    bounds: Mapping[str, float],
) -> Dict[str, Dict[str, Any]]:
    """
    Pure function: membagi bounding box GPS nyata (`south`, `west`, `north`, `east`)
    dari `metadata.json` ortho menjadi 3 poligon GeoJSON (`sektor-barat`,
    `sektor-tengah`, `sektor-timur`).
    """
    south = float(bounds["south"])
    west = float(bounds["west"])
    north = float(bounds["north"])
    east = float(bounds["east"])
    step = (east - west) / 3.0

    def make_poly(idx: int) -> Dict[str, Any]:
        x0 = round(west + idx * step, 6)
        x1 = round(west + (idx + 1) * step, 6)
        return {
            "type": "Polygon",
            "coordinates": [
                [
                    [x0, south],
                    [x1, south],
                    [x1, north],
                    [x0, north],
                    [x0, south],
                ]
            ],
        }

    return {SECTOR_NAMES[i]: make_poly(i) for i in range(3)}
