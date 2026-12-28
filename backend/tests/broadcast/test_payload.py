import unittest

from app.broadcast.payload import draft_from_api_message, outbound_payload


class BroadcastPayloadTests(unittest.TestCase):
    def test_text_with_entities_no_parse_mode(self) -> None:
        draft = {
            "text": "Привет мир",
            "entities": [{"type": "bold", "offset": 0, "length": 6}],
            "media": None,
        }
        method, payload = outbound_payload(draft)
        self.assertEqual(method, "sendMessage")
        self.assertEqual(payload["text"], "Привет мир")
        self.assertEqual(payload["entities"][0]["type"], "bold")
        self.assertNotIn("parse_mode", payload)

    def test_photo_caption_entities(self) -> None:
        draft = {
            "text": "Подпись",
            "caption": "Подпись",
            "caption_entities": [{"type": "text_link", "offset": 0, "length": 6, "url": "https://example.com"}],
            "media": {"kind": "photo", "file_id": "ph1"},
        }
        method, payload = outbound_payload(draft)
        self.assertEqual(method, "sendPhoto")
        self.assertEqual(payload["photo"], "ph1")
        self.assertEqual(payload["caption"], "Подпись")
        self.assertIn("caption_entities", payload)
        self.assertNotIn("parse_mode", payload)

    def test_draft_from_api_message(self) -> None:
        draft = draft_from_api_message({
            "text": "Анонс",
            "entities": [{"type": "bold", "offset": 0, "length": 5}],
            "photo": [{"file_id": "small"}, {"file_id": "large"}],
            "caption": "Анонс",
        })
        assert draft is not None
        self.assertEqual(draft["media"]["file_id"], "large")
        self.assertEqual(draft["media"]["kind"], "photo")


if __name__ == "__main__":
    unittest.main()