import base64
from collections import OrderedDict
import io
import json
import unittest
from unittest.mock import MagicMock, patch

from PIL import Image

from ai_workbench_hero import SIZE, MARKER, generate_workbench_hero


class WorkbenchHeroTests(unittest.TestCase):
    def test_reviewed_scene_is_bounded_and_returned_only_on_positive_match(self):
        image = io.BytesIO()
        Image.new("RGB", (960, 540), "#56667a").save(image, "JPEG")
        jpeg = image.getvalue()
        response = MagicMock()
        response.__enter__.return_value = response
        response.iter_content.return_value = [json.dumps({"candidates": [
            {"content": {"parts": [{"inlineData": {
                "data": base64.b64encode(jpeg).decode("ascii")}}]}}]
        }).encode()]
        with patch.dict("os.environ", {"GEMINI_API_KEY": "fixture", "STUDIO_AI_WORKBENCH": "true"}), \
             patch("ai_workbench_hero.requests.post", return_value=response) as post, \
             patch("ai_workbench_hero._SCENE_CACHE", OrderedDict()), \
             patch("ai_concepts._gemini_json", side_effect=[{"matches": True}, {"matches": False}]):
            hero = generate_workbench_hero({"title": "3pc ratchet set"}, jpeg, jpeg)
            self.assertTrue(hero.startswith(MARKER))
            with Image.open(io.BytesIO(hero[len(MARKER):])) as result:
                self.assertEqual(result.size, SIZE)
            self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["responseModalities"],
                             ["IMAGE"])
            self.assertEqual(hero, generate_workbench_hero({"title": "3pc ratchet set"}, jpeg, jpeg))
            post.assert_called_once()
            reasons=[]
            self.assertIsNone(generate_workbench_hero({"title": "3pc ratchet set", "part": "different"}, jpeg, jpeg,
                                                      on_failure=reasons.append))
            self.assertIn("could not confirm",reasons[0])


    def test_provider_failure_surfaces_status_without_response_body(self):
        import requests
        image=io.BytesIO()
        Image.new("RGB",(960,540)).save(image,"JPEG")
        response=MagicMock()
        response.__enter__.return_value=response
        error=requests.Response()
        error.status_code=429
        response.raise_for_status.side_effect=requests.HTTPError("secret",response=error)
        reasons=[]
        with patch.dict("os.environ", {"GEMINI_API_KEY": "fixture", "STUDIO_AI_WORKBENCH": "true"}), \
             patch("ai_workbench_hero.requests.post", return_value=response):
            self.assertIsNone(generate_workbench_hero({"part":"9195"},image.getvalue(),image.getvalue(),
                                                      on_failure=reasons.append))
        self.assertEqual(reasons,["The image provider rejected generation (HTTP 429)."])

    def test_saved_scenes_are_available_for_their_exact_parts_without_the_provider(self):
        with patch.dict("os.environ", {"STUDIO_AI_WORKBENCH": "true", "GEMINI_API_KEY": ""}), \
             patch("ai_workbench_hero.requests.post") as post:
            scenes = {}
            for part in (9395, "9502"):
                with self.subTest(part=part):
                    scene = generate_workbench_hero({"part": part}, b"", b"")
                    self.assertTrue(scene.startswith(MARKER))
                    with Image.open(io.BytesIO(scene[len(MARKER):])) as result:
                        self.assertEqual(result.size, SIZE)
                    scenes[part] = scene
            self.assertNotEqual(scenes[9395], scenes["9502"])
            self.assertIsNone(generate_workbench_hero({"part": "9501"}, b"", b""))
            post.assert_not_called()

    def test_disabled_feature_makes_no_provider_calls(self):
        with patch.dict("os.environ", {"STUDIO_AI_WORKBENCH": "false"}), \
             patch("ai_workbench_hero.requests.post") as post:
            self.assertIsNone(generate_workbench_hero({}, b"", b""))
        post.assert_not_called()
