"""I/O Boundary: Pencetakan terminal & rendering matplotlib untuk M10.8."""

from typing import Any, Dict, Mapping, Optional, Sequence, Union

from ..pure.visualization_prep import (
    build_visualization_data,
    format_analytical_report,
)


def display_analytical_results(
    land_cover_results: Optional[Sequence[Mapping[str, Any]]] = None,
    tree_results: Optional[Sequence[Mapping[str, Any]]] = None,
    veg_results: Optional[
        Union[Mapping[str, Any], Sequence[Mapping[str, Any]]]
    ] = None,
    magnitude_results: Optional[Sequence[Mapping[str, Any]]] = None,
    significant_results: Optional[Sequence[Mapping[str, Any]]] = None,
    period_label: Optional[str] = None,
) -> str:
    """Side-effect I/O: mencetak laporan hasil analisis ke stdout."""
    report = format_analytical_report(
        land_cover_results=land_cover_results,
        tree_results=tree_results,
        veg_results=veg_results,
        magnitude_results=magnitude_results,
        significant_results=significant_results,
        period_label=period_label,
    )
    print("\n" + report)
    return report


def visualize_changes(
    before_image_path: str,
    after_image_path: str,
    analysis_results: Optional[Any] = None,
    save_path: Optional[str] = None,
    show: bool = True,
) -> Dict[str, Any]:
    """
    Side-effect I/O: merender citra before-and-after beserta grafik perubahan
    menggunakan matplotlib (lazy import agar core tidak bergantung pada matplotlib).
    """
    viz_data = build_visualization_data(
        before_image_path, after_image_path, analysis_results
    )

    try:
        import matplotlib.image as mpimg
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            "matplotlib diperlukan untuk rendering gambar lokal di visualize_changes. "
            "Install dengan: pip install matplotlib, atau gunakan Web UI: python src/main.py --serve"
        ) from exc

    has_chart = len(viz_data["chart_series"]) > 0
    ncols = 3 if has_chart else 2
    fig, axes = plt.subplots(1, ncols, figsize=(5 * ncols, 5))

    def _draw_image(ax: Any, path: str, title: str, fallback: str) -> None:
        try:
            img = mpimg.imread(path)
            ax.imshow(img)
        except (FileNotFoundError, OSError):
            ax.text(0.5, 0.5, fallback, ha="center", va="center", fontsize=11)
        ax.set_title(title)
        ax.axis("off")

    _draw_image(
        axes[0], before_image_path, "Sebelum (Before)", "Gambar Before\nTidak Ditemukan"
    )
    _draw_image(
        axes[1], after_image_path, "Sesudah (After)", "Gambar After\nTidak Ditemukan"
    )

    if has_chart:
        labels = [row["location_id"] for row in viz_data["chart_series"]]
        values = [row["value"] for row in viz_data["chart_series"]]
        colors = [
            "#d9534f" if row["significant"] else "#5bc0de"
            for row in viz_data["chart_series"]
        ]
        axes[2].bar(labels, values, color=colors)
        axes[2].set_title("Ringkasan Perubahan per Lokasi")
        axes[2].set_ylabel("Magnitude / Perubahan")

    plt.suptitle("M10.8: Before-and-After Imagery & Analytical Results", fontsize=14)
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150)
    if show:
        plt.show()
    else:
        plt.close(fig)

    return viz_data
