"""README ve notebook'taki grafikler. Kullanım: python -m saha_disi.plots"""

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from saha_disi import analysis
from saha_disi.analysis import CLOSED, NORMAL
from saha_disi.config import FIGURES_DIR, SEASONS

logger = logging.getLogger(__name__)

# Sade eksenler, ince çizgiler ve en fazla üç renk. Renk üçlüsü renk körlüğüne uygun.
SURFACE, INK, INK_2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
STYLE = {
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans"],  # matplotlib ile gelir, her işletim sisteminde aynı
    "text.color": INK,
    "axes.labelcolor": INK_2,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 1,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 1,
    "axes.axisbelow": True,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "lines.linewidth": 2,
    "lines.solid_capstyle": "round",
    "lines.markersize": 8,
    "legend.frameon": False,
    "figure.dpi": 110,
    "savefig.dpi": 150,
    "savefig.bbox": "tight",
}


def set_style() -> None:
    plt.rcParams.update(STYLE)


def season_label(season: int) -> str:
    return f"{season}/{str(season + 1)[-2:]}"


def _footnote(fig: Figure, text: str, y: float = -0.02) -> None:
    fig.text(0.01, y, text, color=MUTED, fontsize=8)


def closed_door_by_league(by_league: pd.DataFrame) -> Figure:
    order = analysis.home_advantage_change(by_league).index.tolist()[::-1]  # en üstte "Tüm ligler"
    y = {name: i for i, name in enumerate(order)}
    fig, ax = plt.subplots(figsize=(8, 5.2))
    for offset, period, color in [(0.15, NORMAL, BLUE), (-0.15, CLOSED, ORANGE)]:
        part = by_league[by_league["dönem"] == period]
        ys = part["lig"].map(y) + offset
        low, high = part["puan_farkı"] - part["ci"], part["puan_farkı"] + part["ci"]
        ax.hlines(ys, low, high, color=color, linewidth=1, alpha=0.6)
        ax.scatter(
            part["puan_farkı"], ys, s=64, color=color, edgecolor=SURFACE, linewidth=2, zorder=3, label=period
        )
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_yticks(range(len(order)), order)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Ev sahibi avantajı (maç başına puan farkı)")
    ax.set_title("Seyirci yokken ev sahibi avantajı her ligde azaldı")
    ax.legend(loc="lower right")
    _footnote(
        fig,
        "Çizgiler %95 güven aralığı. Seyircisiz: Mart 2020 – Mayıs 2022 arasında 0 seyircili maçlar.",
    )
    return fig


def occupancy(by_occupancy: pd.DataFrame, normal_mean: float) -> Figure:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.arange(len(by_occupancy))
    label = f"Normal dönem ortalaması ({normal_mean:.2f})".replace(".", ",")
    ax.axhline(normal_mean, color=MUTED, linewidth=1, label=label)
    ax.errorbar(
        x,
        by_occupancy["puan_farkı"],
        yerr=by_occupancy["ci"],
        color=BLUE,
        ecolor=BLUE,
        elinewidth=1,
        capsize=0,
        marker="o",
        markersize=8,
        markeredgecolor=SURFACE,
        markeredgewidth=2,
    )
    counts = [f"{n:,} maç".replace(",", ".") for n in by_occupancy["maç"]]
    ax.set_xticks(x, [f"{band}\n{n}" for band, n in zip(by_occupancy.index, counts, strict=True)])
    ax.legend(loc="lower right")
    ax.set_ylim(0, None)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Seyirci, ev sahibinin normal seyircisine oranla (pandemi dönemi)")
    ax.set_ylabel("Ev sahibi avantajı\n(maç başına puan farkı)")
    ax.set_title("Az seyircili maçlarda avantaj daha yüksek, ama belirsizlik büyük")
    return fig


def season_trend(by_season: pd.DataFrame) -> Figure:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for period, color in [(NORMAL, BLUE), (CLOSED, ORANGE)]:
        part = by_season[by_season["period"] == period].set_index("season").reindex(SEASONS)
        ax.plot(
            part.index,
            part["mean"],
            color=color,
            marker="o",
            markeredgecolor=SURFACE,
            markeredgewidth=2,
            label=period,
        )
    ax.axvspan(2019.5, 2021.5, color=GRID, alpha=0.5, linewidth=0)
    ax.set_xticks(SEASONS, [season_label(s) for s in SEASONS], rotation=45)
    ax.set_ylim(0, None)
    ax.text(2020.5, 0.59, "Pandemi sezonları", ha="center", va="top", color=MUTED, fontsize=8)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Ev sahibi avantajı\n(maç başına puan farkı)")
    ax.set_title("Seyircisiz maçlar sezonlar arası dalgalanmanın çok altında kaldı")
    ax.legend(loc="lower left", ncols=2)
    return fig


def squad_correlation(correlations: pd.DataFrame) -> Figure:
    order = analysis.correlation_table(correlations).index.tolist()[::-1]
    y = {name: i for i, name in enumerate(order)}
    fig, ax = plt.subplots(figsize=(8, 5.6))
    plotted = [(0.22, "Ortalama yaş", BLUE), (0, "Kadro büyüklüğü", ORANGE), (-0.22, "Yabancı oranı", AQUA)]
    for offset, label, color in plotted:
        part = correlations[correlations["ölçü"] == label]
        ys = part["lig"].map(y) + offset
        ax.hlines(ys, part["alt"], part["üst"], color=color, linewidth=1, alpha=0.6)
        ax.scatter(part["r"], ys, s=56, color=color, edgecolor=SURFACE, linewidth=2, zorder=3, label=label)
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_yticks(range(len(order)), order)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(-0.8, 0.8)
    ax.set_xlabel("Maç başına puanla korelasyon (r, lig-sezon içinde)")
    ax.set_title("Yabancı oranı puanla pozitif, kadro büyüklüğü negatif ilişkili")
    ax.legend(loc="upper right")
    _footnote(fig, "Çizgiler %95 güven aralığı. Sağdaki değerler: ölçü yükseldikçe puan da yükseliyor.")
    return fig


def squad_quintiles(quintiles: dict[str, pd.DataFrame]) -> Figure:
    ends = {
        "Ortalama yaş": ("En genç", "En yaşlı"),
        "Kadro büyüklüğü": ("En az\noyuncu", "En çok\noyuncu"),
        "Yabancı oranı": ("En az\nyabancı", "En çok\nyabancı"),
    }
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.8), sharey=True)
    for ax, (label, table) in zip(axes, quintiles.items(), strict=True):
        mean, ci = table["ortalama"], table["ci"]
        ax.fill_between(table.index, mean - ci, mean + ci, color=BLUE, alpha=0.1, linewidth=0)
        ax.plot(table.index, mean, color=BLUE, marker="o", markeredgecolor=SURFACE, markeredgewidth=2)
        first, last = ends[label]
        ax.set_xticks([1, 2, 3, 4, 5], [first, "", "", "", last])
        ax.grid(axis="x", visible=False)
        ax.set_title(label, fontsize=11)
    axes[0].set_ylabel("Maç başına puan")
    fig.suptitle(
        "Az oyuncu kullanan ve yabancı oranı yüksek takımlar daha çok puan topluyor",
        x=0.01,
        ha="left",
        fontsize=13,
        fontweight="bold",
    )
    _footnote(
        fig,
        "Her lig-sezondaki takımlar her ölçüye göre beş dilime ayrıldı; eşit değerli takımlar aynı dilimde. "
        "Bant: %95 güven aralığı.",
        y=-0.04,
    )
    fig.tight_layout()
    return fig


def top_scorer_ranks(standings: pd.DataFrame) -> Figure:
    ranks = standings.loc[standings["has_top_scorer"], "rank"]
    counts = ranks.value_counts().reindex(range(1, ranks.max() + 1), fill_value=0)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.bar(counts.index, counts.values, width=0.6, color=BLUE)
    ax.annotate(
        f"{counts.iloc[0]}",
        (1, counts.iloc[0]),
        xytext=(0, 4),
        textcoords="offset points",
        ha="center",
        color=INK_2,
        fontsize=9,
    )
    ax.set_xticks(counts.index)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Gol kralının takımının sezon sonu sırası")
    ax.set_ylabel("Takım-sezon sayısı")
    ax.set_title(f"Gol krallarının %{100 * (ranks == 1).mean():.0f}'si şampiyon takımdan çıktı")
    return fig


def paired_teams(paired: pd.DataFrame) -> Figure:
    shown = paired.sort_values("fark", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 0.22 * len(shown) + 1.2))
    ys = np.arange(len(shown))
    ax.hlines(
        ys, shown["çıkardığı sezonlar"], shown["çıkarmadığı sezonlar"], color=AXIS, linewidth=2, zorder=1
    )
    for col, color in [("çıkarmadığı sezonlar", BLUE), ("çıkardığı sezonlar", ORANGE)]:
        ax.scatter(
            shown[col],
            ys,
            s=48,
            color=color,
            edgecolor=SURFACE,
            linewidth=2,
            zorder=3,
            label=f"Gol kralı {col}",
        )
    ax.set_yticks(ys, shown["takım"], fontsize=8)
    ax.set_ylim(-1, len(shown))
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_ticks_position("top")
    ax.xaxis.set_label_position("top")
    ax.set_xlabel("Ortalama sezon sonu sırası (solda daha iyi)")
    ax.set_xlim(0.5, None)
    ax.set_xticks([1, 5, 10, 15, 20])
    better = (shown["fark"] < 0).sum()
    ax.set_title(
        f"{len(shown)} takımın {better}'i gol kralı çıkardığı sezonlarda daha üst sırada bitirdi", pad=36
    )
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0), ncols=2)
    return fig


def build_figures(tables: dict[str, pd.DataFrame]) -> dict[str, Figure]:
    matches = analysis.add_home_advantage(tables["matches"])
    by_league = analysis.home_advantage_by_league(matches)
    normal_mean = analysis.home_advantage_change(by_league).loc[analysis.ALL_LEAGUES, NORMAL]
    team = analysis.squad_table(tables["players"], tables["standings"])
    standings = analysis.add_top_scorer_flag(tables["standings"], tables["top_scorers"])
    return {
        "q1_seyircisiz_ev_avantaji": closed_door_by_league(by_league),
        "q1_doluluk_ev_avantaji": occupancy(analysis.home_advantage_by_occupancy(matches), normal_mean),
        "q1_sezonlara_gore_ev_avantaji": season_trend(analysis.home_advantage_by_season(matches)),
        "q2_kadro_korelasyon": squad_correlation(analysis.squad_correlations(team)),
        "q2_kadro_dilimler": squad_quintiles(analysis.squad_quintiles(team)),
        "q3_gol_krali_takim_sirasi": top_scorer_ranks(standings),
        "q3_ayni_takim_karsilastirma": paired_teams(analysis.paired_ranks(standings)),
    }


def main(out_dir: Path = FIGURES_DIR) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    set_style()
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, fig in build_figures(analysis.load_tables()).items():
        fig.savefig(out_dir / f"{name}.png")
        plt.close(fig)
        logger.info("%s.png", name)


if __name__ == "__main__":
    main()
