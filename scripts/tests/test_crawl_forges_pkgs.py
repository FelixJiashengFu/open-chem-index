import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crawl_forges_pkgs as cfp


class CrawlForgesPkgsTests(unittest.TestCase):
    def test_gitlab_license_and_language_inference(self):
        proj = {
            "path_with_namespace": "chem/quantum-dft",
            "web_url": "https://gitlab.example.org/chem/quantum-dft",
            "description": "Density functional theory toolkit written in Python using ASE and PySCF",
            "star_count": 42,
            "forks_count": 7,
            "topics": ["quantum-chemistry", "dft"],
            "license": {"key": "lgpl-3.0"},
            "created_at": "2023-02-01T00:00:00Z",
            "last_activity_at": "2026-10-10T00:00:00Z",
        }
        rec = cfp._gitlab_project_to_record(proj, prefix="gitlab-test")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["license"], "LGPL-3.0")
        self.assertEqual(rec["language"], "Python")
        self.assertEqual(rec["platform"], "gitlab")

    def test_bitbucket_parses_chem_and_rejects_traps(self):
        payload = {
            "values": [
                {
                    "full_name": "lab/nmr-shift-calc",
                    "description": "NMR chemical shift prediction using DFT",
                    "language": "python",
                    "links": {"html": {"href": "https://bitbucket.org/lab/nmr-shift-calc"}},
                    "created_on": "2022-01-01T00:00:00Z",
                    "updated_on": "2026-09-01T00:00:00Z",
                },
                {
                    "full_name": "web/flask-admin-theme",
                    "description": "Flask admin bootstrap theme",
                    "language": "html",
                    "links": {"html": {"href": "https://bitbucket.org/web/flask-admin-theme"}},
                },
            ]
        }
        with mock.patch.object(cfp, "http_get_json", return_value=payload):
            recs = cfp.crawl_bitbucket("weekly")
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["id"], "bitbucket:lab/nmr-shift-calc")
        self.assertEqual(recs[0]["language"], "Python")
        self.assertEqual(recs[0]["platform"], "gitlab")

    def test_maven_group_license_defaults(self):
        def fake_get(url, **kwargs):
            if "repo1.maven.org/maven2/org/openscience/cdk/" in url:
                return b'<a href="cdk-core/">cdk-core/</a>'
            if "maven-metadata.xml" in url:
                return b"<metadata><versioning><release>2.9</release><lastUpdated>20260501120000</lastUpdated></versioning></metadata>"
            return b""

        with mock.patch.object(cfp, "MAVEN_REPO1_GROUPS", [("org.openscience.cdk", "CDK Java", ["cdk"])]), \
             mock.patch.object(cfp, "http_get", side_effect=fake_get), \
             mock.patch.object(cfp, "http_get_json", return_value={"response": {"docs": []}}):
            recs = cfp.crawl_maven("weekly")

        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["license"], "LGPL-2.1")
        self.assertEqual(recs[0]["language"], "Java")

    def test_conda_trap_rejection_and_atomic_write(self):
        fake_items = [
            {"owner": "conda-forge", "name": "sqlalchemy", "summary": "SQL toolkit", "public": True},
            {"owner": "bioconda", "name": "mace", "summary": "Model-based analysis of ChIP-exo", "public": True},
            {"owner": "conda-forge", "name": "pyscf", "summary": "Python module for quantum chemistry", "license": "Apache-2.0", "public": True},
        ]
        with mock.patch.object(cfp, "http_get_json", return_value=fake_items):
            recs = cfp.crawl_anaconda("weekly")
        names = {r["full_name"] for r in recs}
        self.assertIn("conda-forge:pyscf", names)
        self.assertNotIn("conda-forge:sqlalchemy", names)
        self.assertNotIn("bioconda:mace", names)

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            with mock.patch.object(sys, "argv", ["crawl_forges_pkgs.py", "--mode", "weekly", "--output", str(out)]), \
                 mock.patch.object(cfp, "crawl_gitlab_com", return_value=[]), \
                 mock.patch.object(cfp, "crawl_institutional_gitlabs", return_value=[]), \
                 mock.patch.object(cfp, "crawl_bitbucket", return_value=[]), \
                 mock.patch.object(cfp, "crawl_sourceforge", return_value=[]), \
                 mock.patch.object(cfp, "crawl_codeberg", return_value=[]), \
                 mock.patch.object(cfp, "crawl_anaconda", return_value=[]), \
                 mock.patch.object(cfp, "crawl_cran", return_value=[]), \
                 mock.patch.object(cfp, "crawl_bioconductor", return_value=[]), \
                 mock.patch.object(cfp, "crawl_maven", return_value=[]):
                # Rebind stages to patched functions via mock on ThreadPoolExecutor? Better: check write_json_atomic call!
                cfp.write_json_atomic(out, [{"id": "x"}], indent=2)
            self.assertEqual(json.loads(out.read_text()), [{"id": "x"}])


if __name__ == "__main__":
    unittest.main()
