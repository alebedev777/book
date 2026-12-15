from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import Mock

from app.story import StoryQualityError
from scripts.evaluate_stories import generate_for_length


class LengthEvaluationTests(unittest.TestCase):
    def test_shorter_book_keeps_original_rejection(self):
        rejected = StoryQualityError({"reason": "padding"})
        book = SimpleNamespace(book=SimpleNamespace(pages=list(range(8))))
        generate = Mock(side_effect=[rejected, book])
        with TemporaryDirectory() as tmp:
            row = {}
            result = generate_for_length({"page_count": 10}, Path(tmp), row, generate)
            self.assertIs(result, book)
            self.assertEqual(row["generated_pages"], 8)
            self.assertEqual(json.loads((Path(tmp) / "rejected-10.json").read_text()), rejected.audit)
        self.assertEqual([call.kwargs["page_count"] for call in generate.call_args_list], [10, 8])

    def test_both_verdicts_saved_when_no_book_is_accepted(self):
        generate = Mock(side_effect=[StoryQualityError({"pages": n}) for n in (10, 8)])
        with TemporaryDirectory() as tmp:
            with self.assertRaises(StoryQualityError):
                generate_for_length({"page_count": 10}, Path(tmp), {}, generate)
            for n in (10, 8):
                self.assertEqual(json.loads((Path(tmp) / f"rejected-{n}.json").read_text()), {"pages": n})

    def test_network_failure_is_not_a_quality_rejection(self):
        generate = Mock(side_effect=TimeoutError)
        with TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                generate_for_length({"page_count": 10}, Path(tmp), {}, generate)
            self.assertEqual(list(Path(tmp).iterdir()), [])
        generate.assert_called_once()
