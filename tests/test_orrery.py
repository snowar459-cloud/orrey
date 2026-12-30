import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import orrery


class OrreryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "demo"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test User")
        for index, message in enumerate(
            ["first commit", "add thing", "fix thing", "ship it"]
        ):
            (self.repo / f"file{index}.txt").write_text(f"content {index}\n")
            self.git("add", ".")
            self.git(
                "commit",
                "-m",
                message,
                date=f"2024-01-0{index + 1}T00:00:00Z",
            )

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args, date=None):
        env = os.environ.copy()
        if date:
            env["GIT_AUTHOR_DATE"] = date
            env["GIT_COMMITTER_DATE"] = date
        subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            capture_output=True,
            env=env,
        )

    def test_build_data_reads_commits_and_refs(self):
        data = orrery.build_data(self.repo, "Demo", 100)
        self.assertEqual(len(data["commits"]), 4)
        self.assertEqual(data["commits"][0]["subject"], "first commit")
        self.assertEqual(data["commits"][-1]["subject"], "ship it")
        self.assertEqual(len(data["refs"]), 1)
        self.assertEqual(data["refs"][0]["name"], "main")
        for commit in data["commits"]:
            self.assertTrue(commit["color"].startswith("hsl("))
            self.assertEqual(len(commit["hash"]), 40)

    def test_build_sample(self):
        data = orrery.build_sample()
        self.assertGreater(len(data["commits"]), 100)
        self.assertGreaterEqual(len(data["refs"]), 3)
        self.assertTrue({ref["name"] for ref in data["refs"]} >= {"main", "v1.0.0"})

    def test_render_is_self_contained(self):
        data = orrery.build_sample()
        page = orrery.render_html(data)
        self.assertIn("<canvas", page)
        self.assertIn(data["commits"][0]["subject"], page)
        self.assertNotIn("__DATA__", page)
        self.assertNotIn("__TITLE__", page)

    def test_non_git_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            result = orrery.main([temp, "-o", str(Path(temp) / "out.html")])
            self.assertEqual(result, 1)

    def test_branch_merge_and_tag_refs(self):
        self.git("checkout", "-b", "feature", date="2024-02-01T00:00:00Z")
        (self.repo / "feature.txt").write_text("feature\n")
        self.git("add", ".")
        self.git("commit", "-m", "feature work", date="2024-02-02T00:00:00Z")
        self.git("checkout", "main", date="2024-03-01T00:00:00Z")
        (self.repo / "main.txt").write_text("main\n")
        self.git("add", ".")
        self.git("commit", "-m", "main work", date="2024-03-02T00:00:00Z")
        self.git("merge", "feature", "-m", "merge feature", date="2024-03-03T00:00:00Z")
        self.git("tag", "v1.0.0", date="2024-03-04T00:00:00Z")

        data = orrery.build_data(self.repo, "Demo", 100)
        self.assertEqual(len(data["commits"]), 7)
        names = {ref["name"] for ref in data["refs"]}
        self.assertTrue({"main", "feature", "v1.0.0"} <= names)
        merge = next(commit for commit in data["commits"] if commit["subject"] == "merge feature")
        self.assertEqual(len(merge["parents"]), 2)


if __name__ == "__main__":
    unittest.main()