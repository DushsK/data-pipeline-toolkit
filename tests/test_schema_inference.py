"""Public type inference recommendations and edge cases."""
import unittest
from copy import deepcopy
from datetime import date, datetime

from data_pipeline_toolkit import Column, Schema, cast_types, infer_schema, parse_dates, validate_rows


class SchemaInferenceTests(unittest.TestCase):
    def test_native_types(self):
        self.assertEqual(infer_schema([dict(i=2, f=2.5, b=True, d=date(2026, 1, 2), s='hello')]),
                         dict(i='int', f='float', b='bool', d='date', s='str'))

    def test_string_types_and_cast_workflow(self):
        rows = [dict(i='-2', f='1e2', b=' YES ', d='2026-01-02'),
                dict(i='+3', f='.5', b='false', d='2026-12-28')]
        original = deepcopy(rows)
        types = infer_schema(rows)
        self.assertEqual(types, dict(i='int', f='float', b='bool', d='date'))
        converted = parse_dates(cast_types(rows, {k: v for k, v in types.items() if v != 'date'}), ['d'])
        self.assertEqual(validate_rows(converted, Schema([Column(k, v) for k, v in types.items()])), [])
        self.assertEqual(rows, original)

    def test_missing_and_empty_values(self):
        self.assertEqual(infer_schema(iter([{'a': None, 'b': '', 'c': '   '}, {'a': '2'}, {'d': 4}])),
                         {'a': 'int', 'b': 'str', 'c': 'str', 'd': 'int'})
        self.assertEqual(infer_schema([]), {})
        self.assertEqual(infer_schema([{}]), {})

    def test_numeric_promotion_and_boolean_separation(self):
        self.assertEqual(infer_schema([{'n': 1}, {'n': '2.5'}]), {'n': 'float'})
        self.assertEqual(infer_schema([{'n': '2.5'}, {'n': 1}]), {'n': 'float'})
        self.assertEqual(infer_schema([{'n': True}, {'n': 1}]), {'n': 'str'})
        self.assertEqual(infer_schema([{'n': '0'}, {'n': '1'}]), {'n': 'int'})

    def test_mixed_values_keep_string_fallback(self):
        for values in [(1, 'hello', 2.5), ('hello', 1, 2.5), (True, '2026-01-01')]:
            with self.subTest(values=values):
                self.assertEqual(infer_schema([{'a': v} for v in values]), {'a': 'str'})

    def test_dates_and_invalid_dates(self):
        self.assertEqual(infer_schema([{'d': date(2026, 1, 2)}, {'d': datetime(2026, 1, 3)}]), {'d': 'date'})
        for value in ['2026-02-30', '2026-13-01', '2026-1-2', '20260102', '2026-01-01T12:00:00']:
            with self.subTest(value=value):
                expected = 'int' if value == '20260102' else 'str'
                self.assertEqual(infer_schema([{'d': value}]), {'d': expected})

    def test_nonfinite_and_unsupported_values(self):
        for value in [float('nan'), float('inf'), -float('inf'), 'NaN', 'inf', '1e999', [], {}]:
            with self.subTest(value=value):
                self.assertEqual(infer_schema([{'a': value}]), {'a': 'str'})

    def test_first_seen_column_order(self):
        result = infer_schema([{'b': 1, 'a': None}, {'c': True, 'a': '2'}])
        self.assertEqual(list(result), ['b', 'a', 'c'])
