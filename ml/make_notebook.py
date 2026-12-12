"""Builds train_leaf_model.ipynb from train_leaf_model.py (cells start at `# %%`)."""
import json
from pathlib import Path

here = Path(__file__).parent
cells = []
for chunk in (here / "train_leaf_model.py").read_text().split("# %%"):
    if not chunk.strip():
        continue
    markdown = chunk.startswith(" [markdown]")
    body = chunk.split("\n", 1)[1].strip("\n")
    if markdown:
        body = "\n".join(line[2:] for line in body.split("\n"))
    cell = {"cell_type": "markdown" if markdown else "code", "metadata": {}, "source": body.splitlines(keepends=True)}
    if not markdown:
        cell |= {"execution_count": None, "outputs": []}
    cells.append(cell)
notebook = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"accelerator": "GPU", "kernelspec": {"name": "python3", "display_name": "Python 3"}}}
(here / "train_leaf_model.ipynb").write_text(json.dumps(notebook, indent=1))
