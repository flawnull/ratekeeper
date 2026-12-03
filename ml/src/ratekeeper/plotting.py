"""Figures in the style of the paper's rate and efficiency plots.

Plots carry "CMS 2016 Open Data" in plain text, never the bold CMS label:
these are not CMS results.
"""

from pathlib import Path
from typing import Any, Final

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import mplhep

from ratekeeper.control.replay import cumulative_efficiency, relative_efficiency
from ratekeeper.reproduction import MenuComparison, time_fraction
from ratekeeper.trigger.rates import TOLERANCE_BAND_KHZ

SIGNAL_LABELS: Final = {"tt": r"$t\bar{t}$", "haa4b": r"$h \rightarrow aa \rightarrow 4b$"}
SIGNAL_COLOURS: Final = {"tt": "#1f77b4", "haa4b": "#d62728"}
DATA_LABEL: Final = "CMS 2016 Open Data"


def label(ax: Any, title: str, run: str = "Run 283408") -> None:
    """Write the data source on the left and the run and title on the right."""
    ax.text(0.0, 1.01, DATA_LABEL, transform=ax.transAxes, ha="left", va="bottom")
    ax.text(1.0, 1.01, f"{run}, {title}", transform=ax.transAxes, ha="right", va="bottom")


def save(fig: Any, path: Path) -> Path:
    """Write a PNG without the matplotlib version in its metadata, and close it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    return path


def menu_figures(
    comparison: MenuComparison, trigger: str, file_prefix: str, out_dir: Path
) -> list[Path]:
    """Background rate, relative efficiency and relative cumulative efficiency."""
    mplhep.style.use("CMS")
    fixed, pd = comparison.fixed, comparison.pd
    t_fixed, t_pd = time_fraction(fixed), time_fraction(pd)

    fig, ax = plt.subplots(figsize=(10, 7))
    rates_fixed = [r.background_rate_khz for r in fixed]
    rates_pd = [r.background_rate_khz for r in pd]
    ax.plot(t_fixed, rates_fixed, "o--", ms=4, color="grey", label="Fixed menu")
    ax.plot(t_pd, rates_pd, "s-", ms=4, color="black", label="PD controller")
    ax.axhspan(*TOLERANCE_BAND_KHZ, color="tab:green", alpha=0.15, label="90 to 110 kHz")
    ax.set_xlabel("Time (fraction of run)")
    ax.set_ylabel("Background rate [kHz]")
    ax.set_ylim(0, 200)
    ax.legend(loc="upper right")
    label(ax, trigger)
    paths = [save(fig, out_dir / f"{file_prefix}_rate_run283408.png")]

    fig2, ax2 = plt.subplots(figsize=(10, 7))
    fig3, ax3 = plt.subplots(figsize=(10, 7))
    for name, text in SIGNAL_LABELS.items():
        eps0 = fixed[0].signal_efficiency[name]
        for records, t, style, menu in ((fixed, t_fixed, "--", "Fixed"), (pd, t_pd, "-", "PD")):
            legend = rf"{menu}, {text} ($\epsilon(t_0)$ = {100 * eps0:.2f}%)"
            colour = SIGNAL_COLOURS[name]
            ax2.plot(t, relative_efficiency(records, name), style, color=colour, label=legend)
            cum = cumulative_efficiency(records, name) / records[0].signal_efficiency[name]
            ax3.plot(t, cum, style, color=colour, label=legend)
    for ax_, ylabel in (
        (ax2, r"Relative efficiency $\epsilon(t)/\epsilon(t_0)$"),
        (ax3, "Relative cumulative efficiency"),
    ):
        ax_.axhline(1.0, color="grey", lw=1)
        ax_.set_xlabel("Time (fraction of run)")
        ax_.set_ylabel(ylabel)
        ax_.legend(fontsize=14, loc="upper left")
        label(ax_, trigger)
    paths.append(save(fig2, out_dir / f"{file_prefix}_relative_efficiency_run283408.png"))
    paths.append(save(fig3, out_dir / f"{file_prefix}_cumulative_efficiency_run283408.png"))
    return paths
