"""Creates notebooks/statistical_analysis.ipynb and runs its cells to store the outputs.

Only needed if you want to regenerate the notebook; you can also open it in
Jupyter and choose 'Run All'.
"""
import base64, contextlib, io, json, os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

M, C = "markdown", "code"
cells = [
(M, "# Statistical simulation (Task 4)\n\n**ALL DATA IN THIS NOTEBOOK IS SIMULATED.** None of it comes from Deepak Nitrite's annual report. "
    "The variables only *resemble* business quantities so the statistics are easy to read."),
(C, "import numpy as np\nimport pandas as pd\nimport matplotlib.pyplot as plt\n\nSEED = 42\nMEAN, SD = 12.0, 3.0   # assumed parameters of a SIMULATED operating margin (%)"),
(M, "## 1. Normal simulation and its distribution"),
(C, "rng = np.random.default_rng(SEED)\nmargin = rng.normal(MEAN, SD, 100_000)\n\nfig, ax = plt.subplots(figsize=(8, 4))\nax.hist(margin, bins=80, density=True, alpha=0.7)\nx = np.linspace(margin.min(), margin.max(), 300)\nax.plot(x, np.exp(-0.5*((x-MEAN)/SD)**2) / (SD*np.sqrt(2*np.pi)), 'k', label='theoretical N(12, 3)')\nfor v, name in [(np.percentile(margin, 5), 'P5'), (np.median(margin), 'median'), (np.percentile(margin, 95), 'P95')]:\n    ax.axvline(v, ls='--', color='tab:red'); ax.text(v, ax.get_ylim()[1]*0.95, name)\nax.set(title='SIMULATED operating margin, n = 100,000', xlabel='margin (%)', ylabel='density')\nax.legend(loc='center right'); plt.show()"),
(M, "## 2. Descriptive statistics and the effect of sample size"),
(C, "def describe(x):\n    sd = x.std(ddof=1)\n    return {'n': len(x), 'mean': x.mean(), 'std_dev': sd, 'median': np.median(x),\n            'p5': np.percentile(x, 5), 'p95': np.percentile(x, 95), 'std_error': sd/np.sqrt(len(x))}\n\nrng = np.random.default_rng(SEED)\nsummary = pd.DataFrame([describe(rng.normal(MEAN, SD, n)) for n in (100, 1_000, 10_000, 100_000)])\nprint(summary.round(4).to_string(index=False))\nprint('\\nTheoretical: mean 12, sd 3, median 12, p5', round(MEAN-1.6449*SD, 3), 'p95', round(MEAN+1.6449*SD, 3))"),
(C, "fig, ax = plt.subplots(figsize=(8, 4))\nax.errorbar(summary.n, summary['mean'], yerr=1.96*summary.std_error, fmt='o-', capsize=4)\nax.axhline(MEAN, color='k', ls='--', label='true mean')\nax.set(xscale='log', title='SIMULATED: sample mean with approx. 95% interval', xlabel='sample size', ylabel='mean margin (%)')\nax.legend(); plt.show()"),
(M, "## 3. Standard error vs standard deviation\n\n* **Standard deviation** measures how spread out the individual observations are. It stays near 3 however many observations are drawn.\n"
    "* **Standard error** of the mean, SD/sqrt(n), measures how much the *sample mean* would vary between repeated samples. It shrinks as n grows: 100 times more data gives a standard error about 10 times smaller.\n\n"
    "A single sample need not move closer to the truth at every step; it is the typical error that shrinks."),
(C, "rng = np.random.default_rng(SEED)\nfor n in (100, 1_000, 10_000):\n    means = rng.normal(MEAN, SD, (1_000, n)).mean(axis=1)\n    print(f'n={n:>6}: sd of 1,000 sample means = {means.std(ddof=1):.4f}   SD/sqrt(n) = {SD/np.sqrt(n):.4f}')"),
(M, "## 4. Correlation between two simulated variables"),
(C, "rng = np.random.default_rng(SEED)\nfeedstock = rng.normal(100, 10, 1_000)                     # SIMULATED price index\nop_margin = 12 - 0.25*(feedstock - 100) + rng.normal(0, 2, 1_000)  # built with a negative link\nr = np.corrcoef(feedstock, op_margin)[0, 1]\nprint(f'Pearson r = {r:.3f},  r squared = {r*r:.3f}')\nfig, ax = plt.subplots(figsize=(7, 4))\nax.scatter(feedstock, op_margin, s=8, alpha=0.5)\nslope, intercept = np.polyfit(feedstock, op_margin, 1)\nxs = np.array([feedstock.min(), feedstock.max()]); ax.plot(xs, slope*xs+intercept, 'k')\nax.set(title=f'SIMULATED data, r = {r:.2f}', xlabel='feedstock price index', ylabel='operating margin (%)')\nplt.show()"),
(M, "**Interpretation.** The strong negative r means that in this simulated data, higher feedstock prices go with lower margins. It is strong because the generating formula put that link there.\n\n"
    "> **Warning: correlation does not establish causation.** With real data the same r could come from a third factor (global demand, exchange rates, dumping), reverse causation or chance. "
    "It says nothing about Deepak Nitrite."),
]

os.environ["MPLBACKEND"] = "Agg"
namespace, out_cells, count = {}, [], 0
images = []

def capture_show():
    buf = io.BytesIO()
    plt.gcf().savefig(buf, format="png", dpi=130, bbox_inches="tight")
    images.append(buf.getvalue()); plt.close("all")

plt.show = capture_show
Path("outputs/figures").mkdir(parents=True, exist_ok=True)
figure_no = 0
for i, (kind, source) in enumerate(cells):
    cell = {"cell_type": kind, "id": f"cell{i}", "metadata": {}, "source": source.splitlines(keepends=True)}
    if kind == C:
        count += 1
        images.clear()
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exec(source, namespace)
        outputs = []
        if stdout.getvalue():
            outputs.append({"output_type": "stream", "name": "stdout", "text": stdout.getvalue().splitlines(keepends=True)})
        for png in images:
            figure_no += 1
            Path(f"outputs/figures/sim_{figure_no}.png").write_bytes(png)
            outputs.append({"output_type": "display_data", "metadata": {},
                            "data": {"image/png": base64.b64encode(png).decode()}})
        cell.update(execution_count=count, outputs=outputs)
        if "summary = pd.DataFrame" in source:
            namespace["summary"].round(4).to_csv("outputs/simulation_summary_SIMULATED.csv", index=False)
            print(stdout.getvalue())
        elif stdout.getvalue():
            print(stdout.getvalue())
    out_cells.append(cell)

Path("notebooks/statistical_analysis.ipynb").write_text(json.dumps({
    "cells": out_cells, "nbformat": 4, "nbformat_minor": 5,
    "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                 "language_info": {"name": "python"}}}, indent=1))
