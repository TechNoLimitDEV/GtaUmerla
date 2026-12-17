import unittest
from main import available_update, RELEASES_URL


def release(tag, build=1):
    return dict(tag_name=tag, draft=False, prerelease=True, body=f"<!-- gtau-build:{build} -->",
                assets=[dict(name="GtaUmerla.exe", state="uploaded",
                             browser_download_url=f"{RELEASES_URL}/download/{tag}/GtaUmerla.exe")])


class UpdateTests(unittest.TestCase):
    def check(self, *items):
        return available_update(items and list(items) or [], "0.4.0 BETA", 2)

    def test_current_or_older(self):
        self.assertIsNone(self.check(release("v0.4.0",2),release("v0.3.0",7)))

    def test_rebuilt_release(self):
        self.assertEqual(self.check(release("v0.4.0",3)), ("v0.4.0",3))

    def test_numeric_order(self):
        self.assertEqual(self.check(release("v0.10.0"),release("v0.9.0")), ("v0.10.0",1))

    def test_invalid_candidates(self):
        item = release("v0.5.0")
        self.assertIsNone(self.check(dict(item,draft=True), dict(item,assets=[]),
                                     release("v0.8.0/other"), None))
        item["assets"][0]["state"]="starter"
        self.assertIsNone(self.check(item))
        item["assets"][0].update(state="uploaded",browser_download_url="https://example.com/")
        self.assertIsNone(self.check(item))

    def test_stable_channel(self):
        self.assertIsNone(available_update([release("v0.5.0")],"0.4.0",1))
