"""Every profile under profiles/ is a valid, self-consistent Hermes distribution."""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "profiles"
PROFILES = sorted(p for p in ROOT.iterdir() if p.is_dir())
FORBIDDEN = {".env", "auth.json", "state.db", "memories", "sessions", "logs", "workspace"}


def manifest(profile):
    """Tiny reader for the fields we use (no PyYAML in CI)."""
    text = (profile / "distribution.yaml").read_text()
    name = re.search(r"^name:\s*(\S+)", text, re.M).group(1)
    owned, in_owned = [], False
    for line in text.splitlines():
        if re.match(r"^distribution_owned:", line):
            in_owned = True
            continue
        if in_owned:
            m = re.match(r"^\s+-\s+(\S+)", line)
            if m:
                owned.append(m.group(1))
            elif line.strip() and not line.startswith(" "):
                in_owned = False
    return name, owned


class Distributions(unittest.TestCase):
    def test_there_is_at_least_one_profile(self):
        self.assertTrue(PROFILES)

    def test_each_profile(self):
        for p in PROFILES:
            with self.subTest(profile=p.name):
                name, owned = manifest(p)
                self.assertEqual(name, p.name)
                self.assertTrue(owned, "declare distribution_owned explicitly")
                for rel in owned:
                    self.assertTrue((p / rel).exists(), f"owned path missing: {rel}")
                for f in p.rglob("*"):
                    self.assertNotIn(f.relative_to(p).parts[0], FORBIDDEN)
                self.assertTrue((p / "SOUL.md").is_file())

    def test_cron_jobs_reference_shipped_scripts_and_skills(self):
        for p in PROFILES:
            jobs_file = p / "cron" / "jobs.json"
            if not jobs_file.exists():
                continue
            _, owned = manifest(p)
            ids = set()
            for job in json.loads(jobs_file.read_text())["jobs"]:
                with self.subTest(profile=p.name, job=job.get("name")):
                    for key in ("id", "name", "schedule", "prompt"):
                        self.assertTrue(job.get(key), f"job needs {key}")
                    self.assertNotIn(job["id"], ids)
                    ids.add(job["id"])
                    if job.get("script"):
                        self.assertIn(f"scripts/{job['script']}", owned)
                    for skill in job.get("skills", []):
                        self.assertTrue((p / "skills" / skill / "SKILL.md").is_file(), skill)
                    self.assertNotIn("enabled", job, "shipped jobs arrive paused; don't force them on")


if __name__ == "__main__":
    unittest.main()
