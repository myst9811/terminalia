import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rice import me


def write(text):
    handle = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False)
    handle.write(text)
    handle.close()
    return handle.name


class LoadTest(unittest.TestCase):
    def test_missing_file_gives_defaults_and_says_so(self):
        profile, problems = me.load("/nonexistent/me.toml")
        self.assertEqual(profile["name"], "")
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["greet"]["mix"], {"warm": 70, "cheeky": 20, "quote": 10})
        self.assertEqual(len(problems), 1)
        self.assertIn("does not exist", problems[0])

    def test_broken_toml_gives_defaults(self):
        profile, problems = me.load(write('name = "Shannen\n'))
        self.assertEqual(profile["name"], "")
        self.assertIn("cannot be read", problems[0])

    def test_values_are_read_and_missing_keys_filled(self):
        profile, problems = me.load(write('name = " Shannen "\n[greet]\nquotes = ["Més que un club."]\n'))
        self.assertEqual(problems, [])
        self.assertEqual(profile["name"], "Shannen")
        self.assertEqual(profile["greet"]["quotes"], ["Més que un club."])
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["football"]["clubs"], [])

    def test_wrong_types_fall_back_and_are_reported(self):
        profile, problems = me.load(write('name = 3\n[greet]\nbreak_minutes = "soon"\nquotes = "one"\n'))
        self.assertEqual(profile["name"], "")
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["greet"]["quotes"], [])
        self.assertEqual(len(problems), 3)

    def test_unknown_keys_are_kept(self):
        profile, problems = me.load(write('[weather]\ncity = "Pune"\n'))
        self.assertEqual(problems, [])
        self.assertEqual(profile["weather"], {"city": "Pune"})

    def test_football_colors_default_to_empty(self):
        self.assertEqual(me.load("/nonexistent/me.toml")[0]["football"]["colors"], {})

    def test_football_colors_are_kept(self):
        profile, problems = me.load(write('[football.colors]\nArsenal = ["ef0107", "ffffff"]\n'))
        self.assertEqual(problems, [])
        self.assertEqual(profile["football"]["colors"], {"Arsenal": ["ef0107", "ffffff"]})


if __name__ == "__main__":
    unittest.main()
