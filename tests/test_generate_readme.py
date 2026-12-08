import importlib.util
import tempfile
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

spec = importlib.util.spec_from_file_location("generate_readme", Path(__file__).parents[1] / "scripts/generate_readme.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def repo(name, recent=0, archived=False):
    return dict(name=name, url=f"https://github.com/example/{name}", description="Original description",
                isArchived=archived, stargazerCount=0, primaryLanguage=None,
                defaultBranchRef={"target": {"recent": {"totalCount": recent}}})


class ReadmeTests(unittest.TestCase):
    def test_compact_profile_lists_websites_without_github_credentials(self):
        output = StringIO()
        config = """layout = "compact"
login = "example"
name = "Example"
greeting = "Hey, I’m Example!"
intro = "I build software."

[[personal_links]]
label = "Personal site"
url = "https://example.com/"

[[personal_links]]
label = "Writing"
url = "https://example.com/writing"

[[websites]]
label = "Guide"
url = "https://example.com/guide"

[[websites]]
label = "Other site"
url = "https://example.com/other"
"""
        with (
            patch.object(generator, "CONFIG") as config_file,
            patch.dict(generator.os.environ, clear=True),
            patch("sys.argv", ["generate_readme.py", "--preview"]),
            redirect_stdout(output),
        ):
            config_file.read_text.return_value = config
            generator.main()
        result = output.getvalue()
        personal_links = "**[Personal site](https://example.com/) · [Writing](https://example.com/writing)**"
        websites = "[Guide](https://example.com/guide) · [Other site](https://example.com/other)"
        self.assertIn(
            f"# Hey, I’m Example!\n\nI build software.\n\n{personal_links}\n\n**Projects**\\\n{websites}\n\n",
            result,
        )
        self.assertIn("[GitHub repositories](https://github.com/example?tab=repositories)", result)
        self.assertNotIn("```mermaid", result)

    def test_featured_projects_survive_inactivity_and_filter_unavailable(self):
        config = dict(name="Example", bio="Tools", exclude=["hidden"],
                      featured=[dict(name=name, pitch="Useful | tool") for name in ["stable", "archived", "hidden", "missing"]],
                      descriptions={"busy": "Complete pitch"})
        result = generator.render(config, [repo("stable"), repo("busy", 5), repo("archived", archived=True), repo("hidden")])
        self.assertIn("**[stable]", result)
        self.assertIn(r"Useful \| tool", result)
        self.assertIn("Complete pitch", result)
        self.assertNotIn("[archived]", result)
        self.assertNotIn("[hidden]", result)
        self.assertNotIn("[missing]", result)
        self.assertLess(result.index("## Start here"), result.index("## Working on now"))

    def test_check_detects_drift_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            readme = Path(directory) / "README.md"
            readme.write_text("old")
            with patch.object(generator, "README", readme), patch.object(generator, "fetch_repos", return_value=[]), patch.object(generator, "stale_cards", return_value=[]), patch.object(generator, "validate_dependencies"), patch.object(generator, "render", return_value="new"), patch.dict(generator.os.environ, GH_TOKEN="test"), patch("sys.argv", ["generate_readme.py", "--check"]):
                with self.assertRaisesRegex(SystemExit, "out of date"):
                    generator.main()
                self.assertEqual(readme.read_text(), "old")
                readme.write_text("new")
                generator.main()


if __name__ == "__main__":
    unittest.main()
