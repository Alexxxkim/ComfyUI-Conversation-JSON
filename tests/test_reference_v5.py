import json
import unittest

from test_conversation import PACKAGE


class ReferenceV5Tests(unittest.TestCase):
    def setUp(self):
        self.converter = PACKAGE.NODE_CLASS_MAPPINGS["DMCanvasConversationJSONV5"]()
        self.hit = PACKAGE.NODE_CLASS_MAPPINGS["DMCanvasMemeHitV5"]()

    def test_full_header_is_not_a_picture_and_matched_text_is_optional(self):
        source = "[3] 用户 · 2026-09-20 20:19:41\n[1] Make him into tung tung tung sahur"
        packed, = self.hit.build("append", "Wooden figure with large eyes.")
        text, order, _, cases, plan = self.converter.convert(source, meme_02=packed)
        self.assertEqual(json.loads(text), {
            "current_request": {"role": "user", "text": "[canvas_image_1] Make him into tung tung tung sahur"},
            "history": [], "meme_refs": [{"image_ref": "canvas_image_2", "visual_core": "Wooden figure with large eyes."}],
        })
        self.assertEqual((json.loads(order), cases), ([1], 1))
        self.assertEqual(json.loads(plan), [{"image_ref": "canvas_image_1", "source_image": 1},
                                           {"image_ref": "canvas_image_2", "reference_from": "meme_02"}])

    def test_two_current_then_library_then_history(self):
        source = "user: [9] original\nai: [6]\nuser: Remix [2][8] combine"
        packed, = self.hit.build("append", "Bent wrist.", "sprinkle")
        text, order, _, _, plan = self.converter.convert(source, region="[locale=en-AU]", style_name="Ink", meme_01=packed)
        payload = json.loads(text)
        self.assertEqual(payload["current_request"], {"role": "user", "prefix": "R2", "text": "[canvas_image_1][canvas_image_2] combine"})
        self.assertEqual(payload["meme_refs"], [{"image_ref": "canvas_image_3", "visual_core": "Bent wrist.", "matched_text": "sprinkle"}])
        self.assertEqual(payload["history"], [{"role": "user", "text": "[canvas_image_5] original"},
                                              {"role": "assistant", "generation_status": "succeeded", "image_ids": ["canvas_image_4"]}])
        self.assertEqual((payload["locale"], payload["style"]["name"]), ("en-AU", "Ink"))
        self.assertEqual(json.loads(order), [2, 8, 6, 9])
        self.assertEqual([row.get("source_image", row.get("reference_from")) for row in json.loads(plan)], [2, 8, "meme_01", 6, 9])

    def test_no_current_photos_and_two_hits(self):
        packed, = self.hit.build("append", "Pose.")
        result = self.converter.convert("user: [3] before\nuser: combine them", meme_01=packed, meme_02=packed)
        payload = json.loads(result[0])
        self.assertEqual(payload["current_request"]["text"], "combine them")
        self.assertEqual([ref["image_ref"] for ref in payload["meme_refs"]], ["canvas_image_1", "canvas_image_2"])
        self.assertEqual(payload["history"][0]["text"], "[canvas_image_3] before")

    def test_append_image_without_description(self):
        source = "user: [4] before\nuser: [1] do it"
        for fields in ({}, {"visual_core": ""}, {"visual_core": " \n "}):
            with self.subTest(fields=fields):
                packed, = self.hit.build("append", **fields)
                self.assertEqual(json.loads(packed), {"mode": "append"})
                text, _, _, _, plan = self.converter.convert(source, meme_01=packed)
                payload = json.loads(text)
                self.assertEqual(payload["meme_refs"], [{"image_ref": "canvas_image_2"}])
                self.assertEqual(payload["current_request"]["text"], "[canvas_image_1] do it")
                self.assertEqual(payload["history"][0]["text"], "[canvas_image_3] before")
                self.assertEqual(json.loads(plan)[1], {"image_ref": "canvas_image_2", "reference_from": "meme_01"})

    def test_append_matched_text_without_description(self):
        packed, = self.hit.build("append", matched_text="  tung tung tung sahur  ")
        text = self.converter.convert("user: make him tung tung tung sahur", meme_02=packed)[0]
        self.assertEqual(json.loads(text)["meme_refs"], [{"image_ref": "canvas_image_1", "matched_text": "tung tung tung sahur"}])

    def test_duplicate_image_and_literal_tags_are_not_rewritten(self):
        packed, = self.hit.build("append", "Pose.")
        source = "user: [3] [1] [canvas_image_2] \\[6]\nuser: [1][1]"
        result = self.converter.convert(source, meme_01=packed)
        payload = json.loads(result[0])
        self.assertEqual(payload["history"][0]["text"], "[canvas_image_3] [canvas_image_1] [canvas_image_2] [6]")
        self.assertEqual(payload["current_request"]["text"], "[canvas_image_1][canvas_image_1]")
        self.assertEqual(len(json.loads(result[4])), 3)

    def test_off_and_unconnected_leave_v4_unchanged(self):
        blank, = self.hit.build("off", "stale", "stale")
        self.assertEqual(blank, "")
        old = PACKAGE.NODE_CLASS_MAPPINGS["DMCanvasConversationJSONV4"]()
        for source in ["", "user: [6] before\nai: [5]\nuser: Remix [3] after"]:
            self.assertEqual(self.converter.convert(source, meme_01=blank, meme_02='{"mode":"off"}'), old.convert(source))
        packed, = self.hit.build("append", "Pose.")
        self.assertIn("Retrieved meme reference:", json.loads(old.convert("user: do it", meme_01=packed)[0])["current_request"]["text"])

    def test_schema_and_invalid_hits(self):
        schema = self.hit.INPUT_TYPES()
        self.assertEqual(schema["required"]["mode"][0], ["off", "append"])
        self.assertEqual(set(schema["optional"]), {"visual_core", "matched_text"})
        for invalid in ["not JSON", {"mode": "reuse", "source_image": 1}, {"mode": "append", "visual_core": 12},
                        {"mode": "append", "visual_core": "test", "source_image": 2}]:
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "meme_01"):
                self.converter.convert("user: do it", meme_01=invalid)
