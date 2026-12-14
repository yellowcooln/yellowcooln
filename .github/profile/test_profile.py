"""Offline checks for the public stats generator (python3 -m unittest discover .github/profile)."""

import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET


class ProfileTests(unittest.TestCase):
    def test_responsive_strip(self):
        import render

        stats = {"stars": 133, "forks": 31, "releases": 71, "projects": 6}
        history = {
            "from": "2025-12-14",
            "through": "2026-12-12",
            "levels": [0, 1, 2, 3, 4, 0, 1] * 52,
        }
        for mobile, width in ((False, "846"), (True, "366")):
            data = render.draw(stats, history, mobile=mobile)
            self.assertEqual(data, render.draw(stats, history, mobile=mobile))
            # Only parse XML produced locally by our own renderer.
            root = ET.fromstring(data)
            self.assertEqual(root.get("width"), width)
            self.assertIn("133 stars, 31 forks, 71 releases, 6 projects", root[0].text or "")
            background = root.find('.//{*}g[@id="contributions"]')
            assert background is not None
            self.assertEqual(len(background), 364)
            self.assertEqual(
                [p.get("fill") for p in root.findall('.//{*}g[@id="yellowcooln"]/{*}path')],
                ["#FFCA18", "#FFFFFF"],
            )
            self.assertNotIn(b"href=", data)
            self.assertNotIn(b"<script", data)
        with self.assertRaises(ValueError):
            render.draw(dict(stats, projects=0), history)
        with self.assertRaises(ValueError):
            render.draw(stats, dict(history, levels=[0]))

    def test_profile_uses_both_images(self):
        body = (Path(__file__).resolve().parents[2] / "README.md").read_text()
        for filename in ("yellowcooln-activity.svg", "yellowcooln-activity-small.svg"):
            self.assertIn(filename, body)
        self.assertNotIn("github-metrics.svg", body)

    def test_public_projects_only_and_paginated_releases(self):
        import update

        project = {
            "id": 1122081245,
            "full_name": "yellowcooln/meshcore-mqtt-live-map",
            "name": "meshcore-mqtt-live-map",
            "fork": False,
            "private": False,
            "archived": False,
            "stargazers_count": 92,
            "forks_count": 22,
        }
        repos = [
            project,
            dict(project, id=1, private=True),
            dict(project, id=2, archived=True),
            dict(project, id=3, fork=True),
            dict(project, id=4, name="yellowcooln"),
            dict(project, id=5, full_name="other/project"),
        ]
        release = {
            "id": 465200439,
            "published_at": "2026-12-01T18:12:38Z",
            "prerelease": False,
            "draft": False,
        }

        def response(url):
            if "/users/" in url:
                return json.dumps(repos).encode(), ""
            if "page=2" in url:
                return json.dumps([release, dict(release, id=6)]).encode(), ""
            return json.dumps(
                [release, dict(release, id=7, draft=True), dict(release, id=8, prerelease=True)]
            ).encode(), f'<{url}&page=2>; rel="next"'

        with patch.object(update, "get", side_effect=response):
            self.assertEqual(
                update.totals(), {"stars": 92, "forks": 22, "releases": 2, "projects": 1}
            )
        with patch.object(update, "get", return_value=(b"[]", "")), self.assertRaises(ValueError):
            update.totals()

    def test_calendar_requires_whole_weeks(self):
        import update

        start = date(2025, 12, 14)

        def cells(days):
            return "".join(
                f'<td data-date="{start + timedelta(days=n)}" data-level="{n % 5}"></td>'
                for n in range(days)
            ).encode()

        with patch.object(update, "get", return_value=(cells(366), "")):
            for today in [date(2026, 12, 13), date(2026, 12, 14), date(2026, 12, 19)]:
                calendar = update.calendar(today)
                self.assertEqual(calendar["through"], "2026-12-12")
                self.assertEqual(calendar["levels"], [n % 5 for n in range(364)])
        with (
            patch.object(update, "get", return_value=(cells(362), "")),
            self.assertRaises(ValueError),
        ):
            update.calendar(date(2026, 12, 14))

    def test_failed_refresh_preserves_both_images(self):
        import update

        with TemporaryDirectory() as temp:
            root = Path(temp)
            for n in update.OUTPUTS:
                (root / n).write_bytes(b"previous")
            with (
                patch.object(update, "get", side_effect=OSError("offline")),
                self.assertRaises(OSError),
            ):
                update.refresh(root)
            self.assertEqual([p.read_bytes() for p in root.iterdir()], [b"previous", b"previous"])
