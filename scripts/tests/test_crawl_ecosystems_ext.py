import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crawl_ecosystems_ext as eco


class CrawlEcosystemsExtTests(unittest.TestCase):
    def test_pypi_chemistry_parses_and_rejects_traps(self):
        def fake_fetch(url, **kwargs):
            if "pypi.org/pypi/rdkit/json" in url:
                return {
                    "info": {
                        "name": "rdkit",
                        "summary": "A collection of cheminformatics and machine-learning software",
                        "license_expression": "BSD-3-Clause",
                        "version": "2025.9.1",
                        "keywords": "cheminformatics,smiles",
                        "home_page": "https://www.rdkit.org",
                        "project_urls": {"Source": "https://github.com/rdkit/rdkit"},
                    },
                    "releases": {"2025.9.1": [{"upload_time_iso_8601": "2026-11-01T12:00:00Z"}]},
                }
            if "ecosyste.ms/api/v1/registries/pypi.org/packages" in url and "q=chemistry" in url:
                return [
                    {"name": "sqlalchemy", "description": "Database Toolkit and ORM", "keywords_array": ["sql"]},
                    {
                        "name": "mace-torch",
                        "description": "Higher order equivariant message passing interatomic potentials",
                        "keywords_array": ["mlip", "chemistry"],
                        "repository_url": "https://github.com/ACEsuit/mace",
                        "normalized_licenses": ["MIT"],
                        "latest_release_number": "0.3.10",
                        "latest_release_published_at": "2026-10-15T00:00:00Z",
                    },
                ]
            return []

        with mock.patch.object(eco, "CURATED_PYPI_PACKAGES", ["rdkit"]), \
             mock.patch.object(eco, "PYPI_SEARCH_QUERIES", ["chemistry"]), \
             mock.patch.object(eco, "http_fetch_json", side_effect=fake_fetch):
            recs = eco.crawl_pypi_chemistry("weekly")

        ids = {r["id"] for r in recs}
        self.assertIn("pypi:rdkit", ids)
        self.assertIn("pypi:mace-torch", ids)
        self.assertNotIn("pypi:sqlalchemy", ids)
        rdkit = next(r for r in recs if r["id"] == "pypi:rdkit")
        self.assertEqual(rdkit["platform"], "conda-pypi")
        self.assertEqual(rdkit["source"], "conda")
        self.assertEqual(rdkit["license"], "BSD-3-Clause")
        self.assertEqual(rdkit["language"], "Python")
        self.assertEqual(rdkit["github_url"], "https://github.com/rdkit/rdkit")
        self.assertEqual(rdkit["install_cmd"], "pip install rdkit")

    def test_julia_and_matlab_connectors(self):
        def fake_fetch(url, **kwargs):
            if "juliahub.com/packages" in url:
                return [
                    {
                        "name": "Clapeyron.jl",
                        "description": "Thermodynamic equation of state library in Julia",
                        "repository_url": "https://github.com/ClapeyronThermo/Clapeyron.jl",
                        "normalized_licenses": ["MIT"],
                        "latest_release_number": "0.6.10",
                        "repo_metadata": {"stargazers_count": 210},
                    },
                    {
                        "name": "WebServer.jl",
                        "description": "Fast HTTP web server",
                        "repository_url": "https://github.com/org/WebServer.jl",
                    },
                ]
            if "api.github.com/search/repositories" in url and "MATLAB" in url:
                return {
                    "items": [
                        {
                            "full_name": "stoll/EasySpin",
                            "html_url": "https://github.com/stoll/EasySpin",
                            "description": "EPR spectroscopy simulation toolbox in MATLAB",
                            "stargazers_count": 90,
                            "forks_count": 20,
                            "topics": ["epr", "spectroscopy"],
                            "license": {"spdx_id": "MIT"},
                            "created_at": "2018-01-01T00:00:00Z",
                            "pushed_at": "2026-10-01T00:00:00Z",
                        }
                    ]
                }
            if "api.github.com/search/repositories" in url:
                return {"items": []}
            return []

        with mock.patch.object(eco, "JULIA_QUERIES", ["thermodynamics"]), \
             mock.patch.object(eco, "http_fetch_json", side_effect=fake_fetch):
            j_recs = eco.crawl_julia_registry("weekly")
            m_recs = eco.crawl_matlab_chemistry("weekly")

        self.assertEqual(len(j_recs), 1)
        self.assertEqual(j_recs[0]["full_name"], "Julia:Clapeyron.jl")
        self.assertEqual(j_recs[0]["language"], "Julia")
        self.assertEqual(j_recs[0]["platform"], "julia-matlab")
        self.assertEqual(len(m_recs), 1)
        self.assertEqual(m_recs[0]["platform"], "julia-matlab")
        self.assertEqual(m_recs[0]["source"], "matlab")

    def test_debichem_and_spack_connectors(self):
        def fake_fetch(url, **kwargs):
            if "salsa.debian.org" in url:
                return [
                    {
                        "path": "avogadro2",
                        "path_with_namespace": "debichem-team/avogadro2",
                        "web_url": "https://salsa.debian.org/debichem-team/avogadro2",
                        "description": "Molecular editor and visualization tool https://github.com/OpenChemistry/avogadrolibs",
                        "star_count": 5,
                        "topics": ["chemistry"],
                        "last_activity_at": "2026-09-12T00:00:00Z",
                    }
                ]
            if "packages.spack.io" in url:
                return {
                    "cp2k": {
                        "description": "Quantum chemistry and solid state physics software package",
                        "homepage": "https://www.cp2k.org",
                        "license": "GPL-2.0-or-later",
                        "versions": [{"name": "2025.1"}],
                    },
                    "nginx": {
                        "description": "HTTP and reverse proxy server",
                        "homepage": "https://nginx.org",
                    },
                }
            return []

        with mock.patch.object(eco, "http_fetch_json", side_effect=fake_fetch):
            d_recs = eco.crawl_debichem("weekly")
            s_recs = eco.crawl_spack_chemistry("weekly")

        self.assertEqual(len(d_recs), 1)
        self.assertEqual(d_recs[0]["install_cmd"], "sudo apt install avogadro2")
        self.assertEqual(d_recs[0]["github_url"], "https://github.com/openchemistry/avogadrolibs")
        self.assertEqual(len(s_recs), 1)
        self.assertEqual(s_recs[0]["id"], "spack:cp2k")
        self.assertEqual(s_recs[0]["license"], "GPL-2.0")
        self.assertEqual(s_recs[0]["install_cmd"], "spack install cp2k")

    def test_cli_writes_atomic_output(self):
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "eco.json"
            mock_fn = mock.MagicMock(return_value=[{
                "id": "debichem:xtb",
                "full_name": "DebiChem:xtb",
                "platform": "conda-pypi",
                "source": "conda",
                "url": "https://salsa.debian.org/debichem-team/xtb",
                "github_url": "",
                "description": "Semiempirical extended tight-binding quantum chemistry",
                "stars": 1,
                "forks": 0,
                "downloads": 0,
                "language": "Fortran",
                "license": "LGPL-3.0",
                "topics": ["debichem"],
                "homepage": "https://salsa.debian.org/debichem-team/xtb",
                "release_tag": "",
                "created_at": "",
                "pushed_at": "2026-10-01",
                "install_cmd": "sudo apt install xtb",
                "is_peer_reviewed": False,
            }])
            with mock.patch.object(eco, "CONNECTORS", [("debichem", mock_fn)]), \
                 mock.patch.object(sys, "argv", ["crawl_ecosystems_ext.py", "--sources", "debichem", "--output", str(out_path)]):
                rc = eco.main()
            self.assertEqual(rc, 0)
            saved = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["id"], "debichem:xtb")


if __name__ == "__main__":
    unittest.main()
