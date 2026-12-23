"""Воспроизводимые эксперименты по мерам близости.

Модуль не использует scikit-learn: меры, k-NN, три варианта k-means,
скорректированный индекс Рэнда и macro-F1 реализованы здесь явно.
Данные лежат рядом, в каталоге data.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parent / "data"
SEED = 34
FOLDS = 5
K_NEIGHBORS = 5
KMEANS_RESTARTS = 20
ZERO_COSINE_DISTANCE = 1.0
BENCHMARK_NS = (1000, 4000, 16000)
BENCHMARK_DIM = 32
BENCHMARK_CLUSTERS = 8
BENCHMARK_REPEATS = 5

NORM_LABELS = {
    "none": "Без нормировки",
    "l2": "L₂-нормировка строк",
    "zscore": "Стандартизация (z)",
}
NORM_ORDER = ["none", "l2", "zscore"]
METRIC_LABELS = {
    "l1": "L₁",
    "l2": "L₂",
    "linf": "L∞",
    "cosine": "1 − cos",
    "jaccard": "Жаккар",
    "hamming": "Хэмминг",
}
ALGORITHM_LABELS = {
    "l2": "k-means (L₂)",
    "l1": "k-медиан (L₁)",
    "cosine": "Сферический k-means",
}
TEXT_METRICS = {"l2", "cosine", "jaccard", "hamming"}
NUMERIC_METRICS = {"l1", "l2", "linf", "cosine"}
CLUSTER_METRICS = {"l2", "l1", "cosine"}


def _read_csv(name: str):
    with (DATA_DIR / name).open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _numeric_columns(rows, metadata):
    names = [name for name in metadata if name not in {"id", "label", "source"}]
    return names, np.asarray([[float(row[name]) for name in names] for row in rows], dtype=float)


def _labels(rows):
    raw = [row["label"] for row in rows]
    classes = sorted(set(raw), key=lambda value: (len(value), value))
    index = {value: i for i, value in enumerate(classes)}
    return np.asarray([index[value] for value in raw], dtype=int), classes


@lru_cache(maxsize=1)
def _load_datasets():
    datasets = {}

    iris_rows = _read_csv("iris.csv")
    iris_names, iris_x = _numeric_columns(iris_rows, iris_rows[0])
    iris_y, iris_classes = _labels(iris_rows)
    datasets["iris"] = {
        "key": "iris", "kind": "vector", "label": "Ирисы Фишера",
        "short": "Iris", "description": "150 наблюдений, 4 числовых признака, 3 вида.",
        "n": len(iris_rows), "dim": len(iris_names), "feature_names": iris_names,
        "classes": len(iris_classes), "class_names": iris_classes,
        "X": iris_x, "y": iris_y, "representation": "Исходные измерения",
    }

    wine_rows = _read_csv("wine.csv")
    wine_names, wine_x = _numeric_columns(wine_rows, wine_rows[0])
    wine_y, wine_classes = _labels(wine_rows)
    datasets["wine"] = {
        "key": "wine", "kind": "vector", "label": "Векторы химического анализа",
        "short": "Wine", "description": "178 вин, 13 числовых признаков, 3 сорта.",
        "n": len(wine_rows), "dim": len(wine_names), "feature_names": wine_names,
        "classes": len(wine_classes), "class_names": wine_classes,
        "X": wine_x, "y": wine_y, "representation": "Исходные измерения",
    }

    text_rows = _read_csv("texts.csv")
    text_y, text_classes = _labels(text_rows)
    datasets["texts"] = {
        "key": "texts", "kind": "text", "label": "Тексты SMS",
        "short": "Тексты", "description": "298 коротких SMS, 2 класса: обычные и спам.",
        "n": len(text_rows), "dim": 0, "feature_names": [], "classes": len(text_classes),
        "class_names": ["обычное сообщение", "спам"],
        "texts": [row["text"] for row in text_rows], "y": text_y,
        "representation": "TF-IDF (слова) и бинарное присутствие слов",
    }
    return datasets


def dataset_metadata():
    result = []
    for ds in _load_datasets().values():
        result.append({key: ds[key] for key in
                       ("key", "kind", "label", "short", "description", "n", "dim",
                        "classes", "class_names", "representation")})
    return result


# --------------------------------------------------------------------- мера
def _pairwise_distances(a, b, metric):
    """Матрица расстояний между строками a и b для векторных мер."""
    if metric == "l1":
        return np.abs(a[:, None, :] - b[None, :, :]).sum(axis=2)
    if metric == "l2":
        sq = (a * a).sum(axis=1)[:, None] + (b * b).sum(axis=1)[None, :] - 2 * a @ b.T
        return np.sqrt(np.maximum(sq, 0.0))
    if metric == "linf":
        return np.abs(a[:, None, :] - b[None, :, :]).max(axis=2)
    if metric == "cosine":
        an = np.linalg.norm(a, axis=1)
        bn = np.linalg.norm(b, axis=1)
        denom = an[:, None] * bn[None, :]
        dot = a @ b.T
        safe = np.divide(dot, denom, out=np.full_like(dot, -1.0), where=denom > 0)
        # Для нулевого вектора направление не определено. В пакетном k-NN
        # используется фиксированный штраф 1.0 — значение, соответствующее
        # ортогональности. Это не максимум: при отрицательном косинусе
        # расстояние 1 - cos может достигать 2. В интерфейсе пары величина
        # для нулевого вектора остаётся неопределённой.
        return np.where(denom > 0, 1.0 - np.clip(safe, -1.0, 1.0), ZERO_COSINE_DISTANCE)
    raise ValueError(metric)


def _distance_matrix(a, b, metric):
    if metric == "l1":
        return np.abs(a[:, None, :] - b[None, :, :]).sum(axis=2)
    if metric == "l2":
        return _pairwise_distances(a, b, "l2")
    if metric == "linf":
        return np.abs(a[:, None, :] - b[None, :, :]).max(axis=2)
    if metric == "cosine":
        return _pairwise_distances(a, b, "cosine")
    raise ValueError(metric)


# ------------------------------------------------------------------ масштаб
def _fit_normalizer(x):
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    return mean, np.where(std > 0, std, 1.0)


def _apply_normalization(x, norm, stats=None):
    if norm == "none":
        return x
    if norm == "l2":
        length = np.linalg.norm(x, axis=1)
        return np.divide(x, length[:, None], out=np.zeros_like(x), where=length[:, None] > 0)
    if norm == "zscore":
        mean, std = stats if stats is not None else _fit_normalizer(x)
        return (x - mean) / std
    raise ValueError(norm)


def _fit_transform(train, test, norm):
    stats = None
    if norm == "zscore":
        stats = _fit_normalizer(train)
    return _apply_normalization(train, norm, stats), _apply_normalization(test, norm, stats)


# ------------------------------------------------------------------ метрики
def macro_f1(y_true, y_pred):
    classes = sorted(set(y_true.tolist()) | set(y_pred.tolist()))
    scores = []
    for label in classes:
        tp = int(sum((a == label and b == label) for a, b in zip(y_true, y_pred)))
        fp = int(sum((a != label and b == label) for a, b in zip(y_true, y_pred)))
        fn = int(sum((a == label and b != label) for a, b in zip(y_true, y_pred)))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return float(sum(scores) / len(scores)) if scores else 0.0


def adjusted_rand_score(true_labels, predicted):
    true_labels = np.asarray(true_labels)
    predicted = np.asarray(predicted)
    n = len(true_labels)
    if n < 2:
        return 1.0
    true_values, true_inverse = np.unique(true_labels, return_inverse=True)
    pred_values, pred_inverse = np.unique(predicted, return_inverse=True)
    table = np.zeros((len(true_values), len(pred_values)), dtype=np.int64)
    for i, j in zip(true_inverse, pred_inverse):
        table[i, j] += 1
    comb = lambda v: v * (v - 1) // 2
    sum_comb = int(sum(comb(v) for v in table.ravel()))
    a = int(sum(comb(v) for v in table.sum(axis=1)))
    b = int(sum(comb(v) for v in table.sum(axis=0)))
    total = comb(n)
    expected = a * b / total if total else 0.0
    maximum = (a + b) / 2 if total else 0.0
    if maximum == expected:
        return 1.0 if sum_comb == expected else 0.0
    return float((sum_comb - expected) / (maximum - expected))


# ---------------------------------------------------------------------- k-NN
def _tokenize(text):
    return re.findall(r"[a-z]+", text.lower())


def _text_fold(train_docs, test_docs):
    """Словарь и IDF строятся только на обучающей части разбиения."""
    train_tokens = [_tokenize(doc) for doc in train_docs]
    vocab = sorted({token for doc in train_tokens for token in doc if len(token) > 1})
    index = {token: i for i, token in enumerate(vocab)}
    df = np.zeros(len(vocab), dtype=float)
    for tokens in train_tokens:
        for token in {t for t in tokens if t in index}:
            df[index[token]] += 1
    idf = np.log((1.0 + len(train_tokens)) / (1.0 + df)) + 1.0
    idf = np.where(df > 0, idf, 0.0)

    def matrix(docs, binary=False):
        result = np.zeros((len(docs), len(vocab)), dtype=float)
        for i, doc in enumerate(docs):
            counts = {}
            for token in _tokenize(doc):
                j = index.get(token)
                if j is not None:
                    counts[j] = counts.get(j, 0) + 1
            for j, count in counts.items():
                result[i, j] = 1.0 if binary else float(count)
        if not binary:
            result *= idf[None, :]
        return result

    return matrix(train_docs), matrix(test_docs), matrix(train_docs, True), matrix(test_docs, True)


def _knn_predict(train, train_y, test, distance, classes, k):
    distances = distance(test, train)
    predicted = np.empty(len(test), dtype=int)
    for row, values in enumerate(distances):
        order = np.argsort(values, kind="stable")[:k]
        votes = np.bincount(train_y[order], minlength=classes)
        predicted[row] = int(np.argmax(votes))
    return predicted


def _binary_distances(metric):
    def calculate(test, train):
        intersection = test @ train.T
        test_sizes = test.sum(axis=1)[:, None]
        train_sizes = train.sum(axis=1)[None, :]
        if metric == "jaccard":
            union = test_sizes + train_sizes - intersection
            # Для двух пустых векторов расстояние равно 0: множества единиц
            # совпадают. Если пуст только один вектор, union > 0 и distance = 1.
            similarity = np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0)
            return np.where(union > 0, 1.0 - similarity, 0.0)
        if metric == "hamming":
            return test_sizes + train_sizes - 2 * intersection
        raise ValueError(metric)
    return calculate


def _stratified_folds(y, folds=FOLDS, seed=SEED):
    rng = np.random.default_rng(seed)
    fold_ids = np.empty(len(y), dtype=int)
    for label in sorted(set(y.tolist())):
        positions = rng.permutation(np.flatnonzero(y == label))
        for order, position in enumerate(positions):
            fold_ids[position] = order % folds
    return fold_ids


def evaluate_knn():
    datasets = _load_datasets()
    rows = []
    for key, ds in datasets.items():
        if key == "texts":
            wanted = [
                ("l2", "tfidf", "none"), ("l2", "tfidf", "l2"), ("l2", "tfidf", "zscore"),
                ("cosine", "tfidf", "none"), ("cosine", "tfidf", "l2"), ("cosine", "tfidf", "zscore"),
                ("jaccard", "binary", "none"), ("hamming", "binary", "none"),
            ]
        else:
            wanted = [(metric, "numeric", norm) for norm in NORM_ORDER
                      for metric in ("l1", "l2", "linf", "cosine")]
        for metric, representation, norm in wanted:
            predictions, truths = [], []
            fold = _stratified_folds(ds["y"])
            for number in range(FOLDS):
                test_mask = fold == number
                train_mask = ~test_mask
                truths.append(ds["y"][test_mask])
                if key == "texts":
                    x_train, x_test, b_train, b_test = _text_fold(
                        [ds["texts"][i] for i in np.flatnonzero(train_mask)],
                        [ds["texts"][i] for i in np.flatnonzero(test_mask)],
                    )
                    if representation == "binary":
                        distance = _binary_distances(metric)
                        prediction = _knn_predict(
                            b_train.astype(float), ds["y"][train_mask],
                            b_test.astype(float), distance, ds["classes"], K_NEIGHBORS)
                    else:
                        x_train, x_test = _fit_transform(x_train, x_test, norm)
                        distance = lambda a, b, m=metric: _distance_matrix(a, b, m)
                        prediction = _knn_predict(
                            x_train, ds["y"][train_mask], x_test, distance,
                            ds["classes"], K_NEIGHBORS)
                else:
                    x_train, x_test = _fit_transform(ds["X"][train_mask], ds["X"][test_mask], norm)
                    distance = lambda a, b, m=metric: _distance_matrix(a, b, m)
                    prediction = _knn_predict(
                        x_train, ds["y"][train_mask], x_test, distance,
                        ds["classes"], K_NEIGHBORS)
                predictions.append(prediction)
            predicted = np.concatenate(predictions)
            true = np.concatenate(truths)
            rows.append({
                "dataset": key, "metric": metric, "metric_label": METRIC_LABELS[metric],
                "representation": representation, "norm": norm, "norm_label": NORM_LABELS[norm],
                "accuracy": float(np.mean(predicted == true)),
                "macro_f1": macro_f1(true, predicted),
            })
    return rows


# ------------------------------------------------------------------- k-means
def _kmeans_objective(x, labels, centers, metric):
    if metric == "l2":
        return float(sum((x[i] - centers[labels[i]]) @ (x[i] - centers[labels[i]])
                         for i in range(len(x))))
    if metric == "l1":
        return float(sum(np.abs(x[i] - centers[labels[i]]).sum() for i in range(len(x))))
    if metric == "cosine":
        return float(len(x) - sum(
            np.dot(x[i], centers[labels[i]]) for i in range(len(x))))
    raise ValueError(metric)


def _kmeans_once(x, k, metric, rng):
    n = len(x)
    if metric == "cosine":
        length = np.linalg.norm(x, axis=1)
        x = np.divide(x, length[:, None], out=np.zeros_like(x), where=length[:, None] > 0)
    centers = []
    # Инициализация, обобщённая k-means++ для выбранной меры.
    centers.append(x[rng.integers(n)].copy())
    while len(centers) < k:
        current = np.vstack(centers)
        if metric == "l2":
            distance = ((x[:, None, :] - current[None, :, :]) ** 2).sum(axis=2).min(axis=1)
        elif metric == "l1":
            distance = np.abs(x[:, None, :] - current[None, :, :]).sum(axis=2).min(axis=1)
        else:
            distance = (1.0 - x @ current.T).min(axis=1)
        distance = np.maximum(distance, 0.0)
        total = distance.sum()
        if not np.isfinite(total) or total <= 0:
            centers.append(x[rng.integers(n)].copy())
        else:
            centers.append(x[rng.choice(n, p=distance / total)].copy())
    centers = np.vstack(centers)
    labels = np.full(n, -1, dtype=int)
    for _ in range(100):
        if metric == "l1":
            distances = np.abs(x[:, None, :] - centers[None, :, :]).sum(axis=2)
        elif metric == "l2":
            distances = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        else:
            distances = 1.0 - x @ centers.T
        fresh = distances.argmin(axis=1)
        if np.array_equal(fresh, labels):
            break
        labels = fresh
        for cluster in range(k):
            members = x[labels == cluster]
            if len(members) == 0:
                # Освобождённый кластер получает наиболее удалённый объект.
                farthest = np.argmax(distances[np.arange(n), labels])
                labels[farthest] = cluster
                members = x[labels == cluster]
            if metric == "l1":
                centers[cluster] = np.median(members, axis=0)
            else:
                center = members.mean(axis=0)
                if metric == "cosine":
                    length = np.linalg.norm(center)
                    center = center / length if length > 0 else members[0]
                centers[cluster] = center
    return labels, _kmeans_objective(x, labels, centers, metric)


def _kmeans(x, k, metric, restarts=KMEANS_RESTARTS):
    rng = np.random.default_rng(SEED)
    best_labels, best_value = None, math.inf
    for _ in range(restarts):
        labels, value = _kmeans_once(x, k, metric, rng)
        if value < best_value:
            best_labels, best_value = labels, value
    return best_labels, best_value


def evaluate_kmeans():
    datasets = _load_datasets()
    rows = []
    for key, ds in datasets.items():
        for norm in NORM_ORDER:
            if key == "texts":
                x, _, _, _ = _text_fold(ds["texts"], [])
                x = _apply_normalization(x, norm)
            else:
                x = _apply_normalization(ds["X"], norm)
            for metric in ("l2", "l1", "cosine"):
                labels, objective = _kmeans(x, ds["classes"], metric)
                rows.append({
                    "dataset": key, "algorithm": metric,
                    "algorithm_label": ALGORITHM_LABELS[metric],
                    "norm": norm, "norm_label": NORM_LABELS[norm],
                    "ari": adjusted_rand_score(ds["y"], labels),
                    "objective": objective,
                    "sizes": sorted(np.bincount(labels, minlength=ds["classes"]).tolist()),
                })
    return rows


# ------------------------------------------------------------------ отчёт
@lru_cache(maxsize=1)
def build_report():
    datasets = dataset_metadata()
    return {
        "protocol": {
            "folds": FOLDS, "seed": SEED, "k": K_NEIGHBORS,
            "restarts": KMEANS_RESTARTS, "folds_note": "стратифицированная 5-кратная проверка",
        },
        "datasets": datasets,
        "knn": evaluate_knn(),
        "kmeans": evaluate_kmeans(),
    }


@lru_cache(maxsize=1)
def benchmark():
    """Замер k-NN и k-средних на синтетических векторах разного размера."""
    rows = []
    for n in BENCHMARK_NS:
        rng = np.random.default_rng(SEED)
        x = rng.normal(size=(n, BENCHMARK_DIM))
        labels = rng.integers(0, BENCHMARK_CLUSTERS, size=n)
        query = x[:1]
        distance = lambda a, b: _distance_matrix(a, b, "l2")
        _knn_predict(x, labels, query, distance, BENCHMARK_CLUSTERS, K_NEIGHBORS)
        times = []
        for _ in range(BENCHMARK_REPEATS):
            started = time.perf_counter()
            _knn_predict(x, labels, query, distance, BENCHMARK_CLUSTERS, K_NEIGHBORS)
            times.append((time.perf_counter() - started) * 1000.0)
        started = time.perf_counter()
        cluster_labels, _ = _kmeans(x, BENCHMARK_CLUSTERS, "l2")
        cluster_seconds = time.perf_counter() - started
        rows.append({
            "n": n,
            "dim": BENCHMARK_DIM,
            "k": K_NEIGHBORS,
            "clusters": BENCHMARK_CLUSTERS,
            "restarts": KMEANS_RESTARTS,
            "knn_ms": float(np.median(times)),
            "kmeans_s": float(cluster_seconds),
            "sizes": sorted(np.bincount(cluster_labels, minlength=BENCHMARK_CLUSTERS).tolist()),
        })
    return rows


def benchmark_summary(rows):
    return "\n".join(
        f"n={row['n']:5d} d={row['dim']} kNN={row['knn_ms']:.3f} мс, "
        f"k-means({row['restarts']} рестартов)={row['kmeans_s']:.2f} с"
        for row in rows
    )


def summary(report):
    lines = ["k-NN, точность:"]
    for row in report["knn"]:
        lines.append(
            f"  {row['dataset']:5s} {row['metric_label']:9s} {row['norm_label']:22s} "
            f"{row['accuracy'] * 100:6.2f} %  F1={row['macro_f1']:.3f}  ({row['representation']})")
    lines.append("k-means, ARI:")
    for row in report["kmeans"]:
        lines.append(
            f"  {row['dataset']:5s} {row['algorithm_label']:24s} {row['norm_label']:22s} "
            f"ARI={row['ari']:.3f}")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Эксперименты по мерам близости")
    parser.add_argument("--json", help="Сохранить отчёт в JSON")
    parser.add_argument("--benchmark", action="store_true",
                        help="Замерить k-NN и k-means на синтетических наборах n = 1 000, 4 000, 16 000")
    args = parser.parse_args()
    if args.benchmark:
        rows = benchmark()
        if args.json:
            Path(args.json).write_text(json.dumps({"benchmark": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(benchmark_summary(rows))
    else:
        report = build_report()
        if args.json:
            Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(summary(report))
