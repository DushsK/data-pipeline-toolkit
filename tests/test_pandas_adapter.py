"""Tests for the optional, lazily imported pandas adapter."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_pipeline_toolkit import dataframe_to_rows, rows_to_dataframe


class TestOptionalPandas(unittest.TestCase):
    def test_import_does_not_load_pandas(self):
        # A fresh interpreter avoids false positives from other tests.
        subprocess.run(
            [
                sys.executable, "-c",
                "import sys; import data_pipeline_toolkit; "
                "import data_pipeline_toolkit.pandas_adapter; "
                "assert 'pandas' not in sys.modules",
            ],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )

    def test_missing_pandas_has_actionable_error(self):
        with patch.dict(sys.modules, {"pandas": None}):
            for convert, value in (
                (rows_to_dataframe, []),
                (dataframe_to_rows, None),
            ):
                with self.subTest(convert=convert.__name__):
                    with self.assertRaisesRegex(ImportError, "pip install pandas"):
                        convert(value)


@unittest.skipUnless(importlib.util.find_spec("pandas"), "pandas is not installed")
class TestPandasConversions(unittest.TestCase):
    def test_round_trip(self):
        import pandas as pd

        rows = [{"id": 1, "name": "Asha"}, {"id": 2, "name": "Rohan"}]
        frame = rows_to_dataframe(rows)
        self.assertIsInstance(frame, pd.DataFrame)
        self.assertEqual(list(frame.columns), ["id", "name"])
        self.assertEqual(dataframe_to_rows(frame), rows)

    def test_dataframe_index_is_not_a_column(self):
        import pandas as pd

        frame = pd.DataFrame({"amount": [10.5, 20.0]}, index=["a", "b"])
        self.assertEqual(dataframe_to_rows(frame), [
            {"amount": 10.5}, {"amount": 20.0},
        ])

    def test_empty_rows(self):
        frame = rows_to_dataframe([])
        self.assertTrue(frame.empty)
        self.assertEqual(dataframe_to_rows(frame), [])

    def test_heterogeneous_rows_use_pandas_inference(self):
        import pandas as pd

        rows = [{"id": 1, "amount": 5}, {"id": 2}]
        frame = rows_to_dataframe(rows)
        self.assertTrue(pd.isna(frame.loc[1, "amount"]))
        result = dataframe_to_rows(frame)
        self.assertEqual(result[0]["amount"], 5)
        self.assertTrue(pd.isna(result[1]["amount"]))


if __name__ == "__main__":
    unittest.main()
