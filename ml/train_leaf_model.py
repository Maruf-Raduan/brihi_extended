# %% [markdown]
# # Brihi rice leaf model
# Colab: **Runtime > Change runtime type > T4 GPU**, then **Runtime > Run all**.
# At the end it downloads `leaf_model.onnx` and `leaf_model.json`.
#
# Data (both CC BY 4.0, Mendeley Data): `hx6f852hw4` v2 (original images only) and Dhan-Shomadhan `znsxdctwtt` v1.

# %%
import importlib.util
import subprocess
import sys

missing = [p for p in ("onnx", "onnxruntime") if importlib.util.find_spec(p) is None]
if missing:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)

# %%
import io
import json
import os
import random
import shutil
import time
import urllib.request
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

LIMIT = int(os.environ.get("LIMIT", "0"))  # images per class per source, 0 = all (only used for a quick trial)
EPOCHS = int(os.environ.get("EPOCHS", "20"))
SIZE, SEED = 224, 7
CLASSES = ["bacterial_blight", "blast", "brown_spot", "healthy", "other", "sheath_blight", "tungro"]
# folder names as the datasets spell them, typos included
FOLDERS = {
    "Bacterial Leaf Blight": "bacterial_blight", "Leaf Blast": "blast", "Rice Blast": "blast",
    "Brown Spot": "brown_spot", "Browon Spot": "brown_spot", "Healthy Rice Leaf": "healthy",
    "Sheath Blight": "sheath_blight", "Shath Blight": "sheath_blight",
    "Rice Tungro": "tungro", "Rice Turgro": "tungro",
    # other problems: the app answers "cannot tell" for them
    "Leaf scald": "other", "Leaf Scaled": "other", "Narrow Brown Leaf Spot": "other", "Rice Hispa": "other",
}
DATA = Path("leaf_data")
API = "https://data.mendeley.com/public-api/datasets"
random.seed(SEED)
torch.manual_seed(SEED)


def request(url):
    # Mendeley refuses Python's default user agent
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"}), timeout=300)


def fetch(url):
    for attempt in range(4):
        try:
            with request(url) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def save_small(raw, target):
    """Originals are several megabytes; a 320 px copy is enough and makes every epoch much faster."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    img.thumbnail((320, 320))
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, quality=92)


def limited(names):
    return names[:LIMIT] if LIMIT else names


# %%
def get_zip_dataset():
    folders = json.loads(fetch(f"{API}/hx6f852hw4/folders/2"))
    original = next(f for f in folders if f["name"] == "Original")
    item = json.loads(fetch(f"{API}/hx6f852hw4/files?folder_id={original['id']}&version=2"))[0]
    archive = DATA / "original.zip"
    DATA.mkdir(exist_ok=True)
    if not archive.exists():
        print(f"downloading {item['size'] / 1e9:.1f} GB ...")
        with request(item["content_details"]["download_url"]) as r, open(archive.with_suffix(".part"), "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        archive.with_suffix(".part").rename(archive)
    with zipfile.ZipFile(archive) as z:
        by_folder = {}
        for name in z.namelist():
            if not name.endswith("/"):
                by_folder.setdefault(name.split("/")[-2], []).append(name)
        for folder, names in by_folder.items():
            label = FOLDERS[folder]  # a new folder name must be mapped on purpose
            for i, name in enumerate(limited(names)):
                target = DATA / "images" / label / f"a_{folder.replace(' ', '_')}_{i}.jpg"
                if not target.exists():
                    save_small(z.read(name), target)


def get_dhan_shomadhan():
    folders = json.loads(fetch(f"{API}/znsxdctwtt/folders/1"))
    jobs = []
    for n, folder in enumerate(folders):
        label = FOLDERS.get(folder["name"].strip())
        if not label:
            continue  # the parent folders
        files = json.loads(fetch(f"{API}/znsxdctwtt/files?folder_id={folder['id']}&version=1"))
        for f in limited(sorted(files, key=lambda f: f["filename"])):
            jobs.append((f["content_details"]["download_url"], DATA / "images" / label / f"d_{n}_{f['filename']}.jpg"))

    def one(job):
        url, target = job
        if not target.exists():
            save_small(fetch(url), target)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, jobs))


get_zip_dataset()
get_dhan_shomadhan()

# %%
items = [(p, CLASSES.index(d.name)) for d in sorted((DATA / "images").iterdir()) for p in sorted(d.glob("*.jpg"))]
print({CLASSES[k]: v for k, v in sorted(Counter(label for _, label in items).items())})

split = {"train": [], "val": [], "test": []}
for label in range(len(CLASSES)):  # the same 70/15/15 share of every class
    group = [it for it in items if it[1] == label]
    random.shuffle(group)
    a, b = int(len(group) * 0.7), int(len(group) * 0.85)
    split["train"] += group[:a]
    split["val"] += group[a:b]
    split["test"] += group[b:]

NORM = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
# the backend repeats `plain` with Pillow: change both together
plain = transforms.Compose([transforms.Resize((SIZE, SIZE)), transforms.ToTensor(), NORM])
augment = transforms.Compose([
    transforms.RandomResizedCrop(SIZE, scale=(0.6, 1.0)),
    transforms.RandomHorizontalFlip(), transforms.RandomVerticalFlip(), transforms.RandomRotation(25),
    transforms.ColorJitter(0.3, 0.3, 0.2, 0.03),
    transforms.ToTensor(), NORM,
])


class Leaves(Dataset):
    def __init__(self, rows, tf):
        self.rows, self.tf = rows, tf

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        path, label = self.rows[i]
        return self.tf(Image.open(path).convert("RGB")), label


def loader(name, tf, shuffle=False):
    return DataLoader(Leaves(split[name], tf), batch_size=32, shuffle=shuffle, num_workers=2)


# %%
device = "cuda" if torch.cuda.is_available() else "cpu"
print("device:", device)
model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(CLASSES))
model.to(device)

counts = Counter(label for _, label in split["train"])
weights = torch.tensor([len(split["train"]) / (len(CLASSES) * max(counts[i], 1)) for i in range(len(CLASSES))],
                       dtype=torch.float32, device=device)
loss_fn = nn.CrossEntropyLoss(weight=weights, label_smoothing=0.05)
optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=0.01)
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, EPOCHS)


@torch.no_grad()
def probabilities(name):
    model.eval()
    probs, truth = [], []
    for x, y in loader(name, plain):
        probs.append(model(x.to(device)).softmax(1).cpu())
        truth.append(y)
    return torch.cat(probs).numpy(), torch.cat(truth).numpy()


best, train_loader = -1.0, loader("train", augment, shuffle=True)
for epoch in range(EPOCHS):
    model.train()
    for x, y in train_loader:
        optimizer.zero_grad()
        loss_fn(model(x.to(device)), y.to(device)).backward()
        optimizer.step()
    scheduler.step()
    p, y = probabilities("val")
    accuracy = float((p.argmax(1) == y).mean())
    print(f"epoch {epoch + 1}/{EPOCHS}  val accuracy {accuracy:.3f}")
    if accuracy > best:
        best = accuracy
        torch.save(model.state_dict(), DATA / "best.pt")

# %%
# the test images are looked at only now
model.load_state_dict(torch.load(DATA / "best.pt", map_location=device))
p, y = probabilities("test")
guess = p.argmax(1)
matrix = [[int(((y == i) & (guess == j)).sum()) for j in range(len(CLASSES))] for i in range(len(CLASSES))]
report = {
    "test_images": int(len(y)),
    "test_accuracy": round(float((guess == y).mean()), 4),
    "per_class": {
        name: {"recall": round(matrix[i][i] / max(sum(matrix[i]), 1), 3),
               "precision": round(matrix[i][i] / max(sum(row[i] for row in matrix), 1), 3),
               "test_images": sum(matrix[i])}
        for i, name in enumerate(CLASSES)},
    "confusion_matrix": matrix,
    "when_sure": {
        str(t): {"share_answered": round(float((p.max(1) >= t).mean()), 3),
                 "accuracy": round(float((guess == y)[p.max(1) >= t].mean()), 3) if (p.max(1) >= t).any() else None}
        for t in (0.6, 0.85)},
}
print(json.dumps(report, indent=2))

# %%
model.cpu().eval()
torch.onnx.export(model, torch.zeros(1, 3, SIZE, SIZE), "leaf_model.onnx", input_names=["image"],
                  output_names=["logits"], opset_version=17, dynamo=False)
Path("leaf_model.json").write_text(json.dumps({"classes": CLASSES, "size": SIZE, "report": report}, indent=2))

import onnxruntime  # noqa: E402

sample = plain(Image.open(split["test"][0][0]).convert("RGB")).unsqueeze(0)
with torch.no_grad():
    expected = model(sample).numpy()
got = onnxruntime.InferenceSession("leaf_model.onnx", providers=["CPUExecutionProvider"]).run(None, {"image": sample.numpy()})[0]
assert np.allclose(expected, got, atol=1e-3), "the exported model does not match"
print("exported leaf_model.onnx", round(Path("leaf_model.onnx").stat().st_size / 1e6, 1), "MB")

try:
    from google.colab import files
    files.download("leaf_model.onnx")
    files.download("leaf_model.json")
except ImportError:
    pass
