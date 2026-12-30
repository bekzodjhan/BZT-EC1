"""A task-level ML experiment small enough to be honest in pure Python + numpy.

The exactness tests prove that dot products, matmuls and gradient accumulation are exact *in the
format*. They say nothing about whether the format helps a model learn. This suite trains the same
tiny network with the same seeds and schedule, but rounds the weights through a candidate format
after **every** SGD step — training in the format, not just storing in it — and reports test loss
and accuracy.

The task is a four-cluster Gaussian mixture with heavy overlap (sigma = 0.55), a 2 -> 16 -> 4 MLP,
60 full-batch epochs, 5 seeds. It is deliberately small: enough to rank formats, nowhere near
enough to say anything about transformers. The control is bf16, whose 8-bit significand must show
up — if it did not, the harness would have no power and the "no difference" result would be
meaningless.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import modules  # noqa: F401
from core import get

FORMATS = ("p24", "a21h14", "a21h1u", "z4", "z64", "z128", "fp16", "bf16")
SEEDS = (1, 2, 3, 4, 5)
EPOCHS = 60
LR = 0.15
HIDDEN = 16
CLASSES = 4
TRAIN = 400
TEST = 200
SIGMA = 0.55


@dataclass
class Net:
    w1: object
    b1: object
    w2: object
    b2: object


def clusters(n: int, seed: int = 0, classes: int = CLASSES, sigma: float = SIGMA):
    """Overlapping Gaussian clusters on a square: learnable, but margin-sensitive."""
    import numpy as np

    rng = np.random.default_rng(seed)
    centers = np.array([[1.0, 1.0], [-1.0, 1.0], [-1.0, -1.0], [1.0, -1.0]])[:classes]
    y = rng.integers(0, classes, n)
    x = centers[y] + sigma * rng.standard_normal((n, 2))
    return x, y


def _softmax(z):
    import numpy as np

    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def _bf16(values):
    import numpy as np

    u = np.asarray(values, dtype=np.float32).view(np.uint32).copy()
    u = (u + 0x7FFF + ((u >> 16) & 1)) & 0xFFFF0000
    return u.view(np.float32).astype(np.float64)


def quantize(values, name: str | None):
    """Round every element through a format; `None` is the unquantized reference."""
    if name is None:
        return values
    if name == "fp16":
        import numpy as np

        return np.array([float(np.float16(v)) for v in values.ravel()]).reshape(values.shape)
    if name == "bf16":
        return _bf16(values)
    fmt = get(name)
    flat = [float(fmt.decode(fmt.encode(v))) for v in values.ravel()]
    return __import__("numpy").array(flat).reshape(values.shape)


def train(x, y, seed: int, fmt: str | None = None) -> Net:
    import numpy as np

    rng = np.random.default_rng(1000 + seed)
    net = Net(w1=0.5 * rng.standard_normal((2, HIDDEN)), b1=np.zeros(HIDDEN),
              w2=0.5 * rng.standard_normal((HIDDEN, CLASSES)), b2=np.zeros(CLASSES))
    onehot = np.eye(CLASSES)[y]
    for _ in range(EPOCHS):
        h = np.tanh(x @ net.w1 + net.b1)
        p = _softmax(h @ net.w2 + net.b2)
        d = (p - onehot) / len(x)
        dh = (d @ net.w2.T) * (1 - h ** 2)
        net.w1 = quantize(net.w1 - LR * (x.T @ dh), fmt)
        net.b1 = quantize(net.b1 - LR * dh.sum(axis=0), fmt)
        net.w2 = quantize(net.w2 - LR * (h.T @ d), fmt)
        net.b2 = quantize(net.b2 - LR * d.sum(axis=0), fmt)
    return net


def evaluate(net: Net, x, y) -> tuple[float, float]:
    import numpy as np

    h = np.tanh(x @ net.w1 + net.b1)
    p = _softmax(h @ net.w2 + net.b2)
    loss = float(-np.log(p[np.arange(len(y)), y] + 1e-12).mean())
    acc = float((p.argmax(axis=1) == y).mean())
    return loss, acc


def run(out: Path) -> list[dict]:
    import numpy as np

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    weights: dict[tuple[str, int], Net] = {}
    for name in (None, *FORMATS):
        label = "float64 (reference)" if name is None else name
        for seed in SEEDS:
            x_tr, y_tr = clusters(TRAIN, seed)
            x_te, y_te = clusters(TEST, seed + 100)
            net = train(x_tr, y_tr, seed, name)
            weights[(label, seed)] = net
            loss, acc = evaluate(net, x_te, y_te)
            rows.append({"format": label, "seed": seed, "test_loss": loss,
                         "test_accuracy": acc})
    summary = []
    for name in (None, *FORMATS):
        label = "float64 (reference)" if name is None else name
        losses = [r["test_loss"] for r in rows if r["format"] == label]
        accs = [r["test_accuracy"] for r in rows if r["format"] == label]
        w_abs = []
        for seed in SEEDS:
            got, ref = weights[(label, seed)], weights[("float64 (reference)", seed)]
            w_abs.append(max(float(np.abs(a - b).max()) for a, b in
                             ((got.w1, ref.w1), (got.w2, ref.w2))))
        summary.append({"format": label,
                        "mean_test_loss": float(np.mean(losses)),
                        "std_test_loss": float(np.std(losses)),
                        "mean_test_accuracy": float(np.mean(accs)),
                        "max_weight_abs": float(np.max(w_abs))})
    with (out / "ml_task.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (out / "ml_task_summary.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    return summary
