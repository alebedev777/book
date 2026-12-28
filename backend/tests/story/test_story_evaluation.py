from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import Mock

from app.story import StoryQualityError
from scripts.evaluate_stories import generate_for_length


class LengthEvaluationTests(unittest.TestCase):
    def test_rejection_does_not_purchase_a_shorter_book(self):
        rejected = StoryQualityError({"reason": "padding"})
        generate = Mock(side_effect=rejected)
        with TemporaryDirectory() as tmp:
            with self.assertRaises(StoryQualityError):
                generate_for_length({"page_count": 10}, Path(tmp), {}, generate)
            self.assertEqual(json.loads((Path(tmp) / "rejected-10.json").read_text()), rejected.audit)
        generate.assert_called_once_with(page_count=10, verbose=True)

    def test_network_failure_is_not_a_quality_rejection(self):
        generate = Mock(side_effect=TimeoutError)
        with TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):
                generate_for_length({"page_count": 10}, Path(tmp), {}, generate)
            self.assertEqual(list(Path(tmp).iterdir()), [])
        generate.assert_called_once()
