# SiliconFlow Free Model Monitor

Monitor the official [SiliconFlow model catalog](https://www.siliconflow.cn/models) and keep the IDs of models with **both input-token and output-token prices equal to zero** in [`free_models.json`](free_models.json).

## How it works

1. Discover model detail links from the SiliconFlow model catalog.
2. Read each model's official detail page and inspect its online inference pricing table.
3. Include a model only when at least one input price and one output price are explicitly present, and every listed input/output price tier is zero (`免费`, `¥ 0`, etc.).
4. Write the sorted model IDs to `free_models.json` as a JSON array.

A missing price, a non-zero tier, or a model without both input and output token pricing is excluded. If a scan fails, the existing JSON file is left unchanged.

## Automatic updates

GitHub Actions runs every 30 minutes and can also be started manually from **Actions → Monitor free SiliconFlow models → Run workflow**. When the JSON changes, the workflow commits the updated file.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m pip install -r requirements.txt
python scripts/update_free_models.py
```

Run tests:

```bash
python -m unittest discover -s tests -v
```

## Output format

`free_models.json` contains only model IDs:

```json
[
  "provider/model-id"
]
```

## Data source

- Model discovery: <https://www.siliconflow.cn/models>
- Model pricing: each official model detail page linked from the catalog.
