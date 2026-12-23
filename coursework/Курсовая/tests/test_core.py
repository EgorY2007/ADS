"""Модульные тесты вычислительного ядра и экспериментального модуля."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app
import experiments


class TestMeasures(unittest.TestCase):
    def test_euclidean_manhattan_chebyshev(self):
        a, b = [0, 0], [3, 4]
        self.assertAlmostEqual(app.measure("manhattan", a, b)["value"], 7.0)
        self.assertAlmostEqual(app.measure("euclidean", a, b)["value"], 5.0)
        self.assertAlmostEqual(app.measure("chebyshev", a, b)["value"], 4.0)

    def test_cosine_example_and_zero_vector(self):
        result = app.pair({"metric": "cosine", "kind": "vector", "norm": "none",
                           "a": "3 1", "b": "1 3"})
        self.assertAlmostEqual(result["value"], 0.6)
        self.assertAlmostEqual(result["geometry"]["degrees"], 53.13010235415598, places=6)
        zero = app.pair({"metric": "cosine", "kind": "vector", "norm": "none",
                         "a": "0 0", "b": "1 0"})
        self.assertIsNone(zero["value"])

    def test_jaccard_sets(self):
        self.assertAlmostEqual(
            app.measure("jaccard", {"a", "b"}, {"b", "c"})["value"], 1.0 / 3.0)

    def test_jaccard_empty_binary_vectors(self):
        distance = experiments._binary_distances("jaccard")(
            np.zeros((1, 3)), np.zeros((1, 3)))[0, 0]
        self.assertEqual(distance, 0.0)
        one_empty = experiments._binary_distances("jaccard")(
            np.zeros((1, 3)), np.array([[1.0, 0.0, 0.0]]))[0, 0]
        self.assertEqual(one_empty, 1.0)

    def test_invalid_csv_import_is_bad_request(self):
        client = app.app.test_client()
        response = client.post("/api/import", json={"csv": "bad", "kind": "vector"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_levenshtein_and_hamming(self):
        self.assertEqual(app.measure("levenshtein", "кот", "кит")["value"], 1.0)
        self.assertEqual(app.measure("hamming", "10110", "10011")["value"], 2.0)

    def test_csv_import_and_collection(self):
        text = "id,x,y\nA,1,1\nB,4,5\nC,-2,1\n"
        self.assertEqual(len(app.import_csv(text, "vector")), 3)
        result = app.collection({"metric": "euclidean", "kind": "vector", "norm": "none",
                                 "csv": text, "query": 0})
        self.assertEqual(result["matrix"][0][1], result["matrix"][1][0])
        self.assertEqual([row["label"] for row in result["neighbors"]], ["C", "B"])

    def test_normalization_and_batch_zero_convention(self):
        self.assertAlmostEqual(app.normalize([3, 4], "l2")[0], 0.6)
        self.assertAlmostEqual(app.normalize([3, 4], "l2")[1], 0.8)
        distance = experiments._pairwise_distances(
            np.array([[0.0, 0.0]]), np.array([[1.0, 0.0]]), "cosine")[0, 0]
        self.assertEqual(distance, 1.0)


class TestExperiments(unittest.TestCase):
    def test_nearest_neighbor_prediction(self):
        train = np.array([[0.0], [1.0], [2.0]])
        labels = np.array([0, 0, 1])
        predicted = experiments._knn_predict(
            train, labels, np.array([[0.1]]),
            lambda a, b: experiments._distance_matrix(a, b, "l2"), 2, 1)
        self.assertEqual(int(predicted[0]), 0)

    def test_clustering_ari_and_macro_f1(self):
        x = np.array([[0.0, 0.0], [0.1, 0.1], [5.0, 5.0], [5.1, 5.1]])
        labels, _ = experiments._kmeans(x, 2, "l2", restarts=3)
        self.assertEqual(experiments.adjusted_rand_score([0, 0, 1, 1], labels), 1.0)
        self.assertAlmostEqual(
            experiments.macro_f1(np.array([0, 1, 1]), np.array([0, 1, 0])), 2.0 / 3.0)

    def test_dataset_metadata(self):
        meta = {row["key"]: row for row in experiments.dataset_metadata()}
        self.assertEqual((meta["iris"]["n"], meta["iris"]["classes"]), (150, 3))
        self.assertEqual((meta["wine"]["n"], meta["wine"]["dim"]), (178, 13))
        self.assertEqual((meta["texts"]["n"], meta["texts"]["classes"]), (298, 2))


if __name__ == "__main__":
    unittest.main()
