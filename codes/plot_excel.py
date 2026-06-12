"""
Read 'RD.P12 FAI sublimation vs HCN formation (1).xlsx' and reproduce
every chart embedded in the workbook with the same axis ranges and
scaling Excel uses.

Underlying relations (already computed in the workbook cells):

    Clausius-Clapeyron vapor pressure:
        ln P = -dH_vap / (R * T) + dS_vap / R
    Arrhenius decomposition rate (HCN formation):
        rate = exp(-Ea / (R * T))
    Normalization: each series divided by its value at 260 C (row 23).

Constants on Sheet1 (FAI):     dH=130 kJ/mol, dS=0.215, Ea=250 kJ/mol
Constants on 'triazine' sheet: dH=39  kJ/mol, dS=39/355, Ea=250 kJ/mol
R = 0.008314 kJ/mol/K

The pandas read returns Excel's computed values, so plotting those
reproduces the exact shapes — we only need to match scale (lin/log)
and the axis ranges Excel sets on each chart.
"""

# %%

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

XLSX_PATH = Path(__file__).parent.parent / "RD.P12 FAI sublimation vs HCN formation (1).xlsx"


def load_sheets(path: Path) -> dict[str, pd.DataFrame]:
    sheets = pd.read_excel(path, sheet_name=None)
    return {
        name: df.dropna(subset=["Temperature (C)"]).reset_index(drop=True)
        for name, df in sheets.items()
    }


def plot_normalized_rates(df: pd.DataFrame, ax: plt.Axes, title: str) -> None:
    x = df["Temperature (C)"]
    ax.plot(x, df["Normalized rate of decomposition to 260C"],
            color="tab:blue", linewidth=2,
            label="Normalized rate of decomposition to 260C")
    ax.plot(x, df["Normalized rate of evaporation (same as vapor pressure) to 260C"],
            color="tab:red", linewidth=2,
            label="Normalized rate of evaporation (same as vapor pressure) to 260C")
    ax.set_xlim(200, 300)
    ax.set_ylim(0, 5)
    ax.set_title(title)
    ax.grid(True, linestyle="-", alpha=0.3)
    ax.legend(loc="upper left", fontsize=8)


def plot_ratio_triazine_to_fa(df: pd.DataFrame, ax: plt.Axes) -> None:
    x = df["Temperature (C)"]
    ax.plot(x, df["Ratio triazine to FA"], color="tab:blue", linewidth=2)
    ax.set_xlim(50, 200)
    ax.set_yscale("log")
    ax.set_ylim(1e3, 1e9)
    ax.set_title("Ratio Trazine to FA vapor pressure")
    ax.grid(True, which="both", linestyle="-", alpha=0.3)


def plot_relative_decomp_vs_baseline(df: pd.DataFrame, ax: plt.Axes) -> None:
    x = df["Temperature (C)"]
    ax.plot(x, df["Relative decomposition vs baseline"],
            color="tab:blue", linewidth=2)
    ax.set_xlim(200, 280)
    ax.set_ylim(0, 2)
    ax.set_xlabel("Temperature (C)")
    ax.set_ylabel("Relative decomposition vs baseline")
    ax.set_title("Relative decomposition vs baseline vs. Temperature (C)")
    ax.grid(True, linestyle="-", alpha=0.3)


def main() -> None:
    sheets = load_sheets(XLSX_PATH)
    fai = sheets["Sheet1"]
    triazine = sheets["triazine"]

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    plot_normalized_rates(fai, axes[0, 0],
                          "FAI: Normalized decomposition vs evaporation rate")
    plot_ratio_triazine_to_fa(fai, axes[0, 1])
    plot_relative_decomp_vs_baseline(fai, axes[1, 0])
    plot_normalized_rates(triazine, axes[1, 1],
                          "Triazine: Normalized decomposition vs evaporation rate")

    fig.suptitle("FAI sublimation vs HCN formation — all workbook charts",
                 fontsize=14, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.97])

    out_path = XLSX_PATH.with_name("plots_all.png")
    fig.savefig(out_path, dpi=150)
    print(f"Saved combined figure to: {out_path}")

    plt.show()


if __name__ == "__main__":
    main()

# %%
