"""Tests for JSON-defined transformation pipelines."""

import json
import tempfile
import unittest
from pathlib import Path

from data_pipeline_toolkit import load_pipeline_config


class TestPipelineConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "pipeline.json"

    def load(self, config):
        self.path.write_text(json.dumps(config), encoding="utf-8")
        return load_pipeline_config(self.path)

    def test_runs_steps_in_order(self):
        pipeline = self.load({"name": "orders", "steps": [
            {"op": "trim"},
            {"op": "cast_types", "casts": {"id": "int", "amount": "float"}},
            {"op": "dedupe", "key_columns": ["id"], "keep": "last"},
            {"op": "rename_columns", "mapping": {"id": "order_id"}},
        ]})
        rows = [{"id": " 1 ", "amount": " 5.5 ", "name": " A "},
                {"id": "01", "amount": " 6.5 ", "name": " B "}]
        result = pipeline.run(rows)
        self.assertEqual(pipeline.name, "orders")
        self.assertEqual(result.rows, [{"order_id": 1, "amount": 6.5, "name": "B"}])
        self.assertEqual([s.name for s in result.steps],
                         ["trim", "cast_types", "dedupe", "rename_columns"])
        self.assertTrue(result.succeeded)
        self.assertEqual(rows[0]["id"], " 1 ")
        self.assertEqual(pipeline.run(rows).rows, result.rows)

    def test_defaults_and_optional_cast_error_mode(self):
        pipeline = self.load({"steps": [
            {"op": "cast_types", "casts": {"id": "int"}, "on_error": "null"},
            {"op": "dedupe"},
        ]})
        self.assertEqual(pipeline.name, "pipeline")
        self.assertEqual(pipeline.run([{"id": "bad"}, {"id": "bad"}]).rows,
                         [{"id": None}])

    def test_empty_steps(self):
        pipeline = self.load({"steps": []})
        self.assertEqual(pipeline.run([{"x": " a "}]).rows, [{"x": " a "}])

    def test_unknown_op_rejected_at_load(self):
        with self.assertRaisesRegex(ValueError, "step 2.*unknown operation.*filter_rows"):
            self.load({"steps": [{"op": "trim"}, {"op": "filter_rows"}]})

    def test_invalid_configs(self):
        cases = [
            ([], "config must be an object"),
            ({}, "steps must be a list"),
            ({"steps": [], "name": 3}, "name must be a non-empty string"),
            ({"steps": [], "extra": 1}, "unknown config field"),
            ({"steps": ["trim"]}, "step 1.*object"),
            ({"steps": [{}]}, "step 1.*op must be a string"),
            ({"steps": [{"op": "trim", "columns": ["x"]}]}, "step 1.*unexpected"),
            ({"steps": [{"op": "cast_types"}]}, "step 1.*casts"),
            ({"steps": [{"op": "cast_types", "casts": {"x": "date"}}]}, "step 1.*casts"),
            ({"steps": [{"op": "cast_types", "casts": {}, "on_error": "skip"}]}, "step 1.*on_error"),
            ({"steps": [{"op": "dedupe", "key_columns": "id"}]}, "step 1.*key_columns"),
            ({"steps": [{"op": "dedupe", "keep": "all"}]}, "step 1.*keep"),
            ({"steps": [{"op": "rename_columns", "mapping": {"x": 1}}]}, "step 1.*mapping"),
        ]
        for config, message in cases:
            with self.subTest(config=config), self.assertRaisesRegex(ValueError, message):
                self.load(config)

    def test_bad_json(self):
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            load_pipeline_config(self.path)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_pipeline_config(self.path)
