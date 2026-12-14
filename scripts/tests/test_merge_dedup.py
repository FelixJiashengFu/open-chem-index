import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import merge_all_platforms as map_mod  # noqa: E402
import taxonomy  # noqa: E402


class MergeDedupTests(unittest.TestCase):
    def test_reclassify_purges_leaks_and_deduplicates_across_doi_homepage_slug(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data_dir = root / "data"
            state_dir = data_dir / "state"
            public_dir = root / "public" / "data"
            cache_dir = root / ".cache"
            for d in (data_dir, state_dir, public_dir, cache_dir):
                d.mkdir(parents=True, exist_ok=True)

            # Minimal sources_config, seeds, non_github_seeds
            (data_dir / "sources_config.json").write_text(
                json.dumps({"chem_orgs": ["nmrtist", "pyscf"]}),
                encoding="utf-8",
            )
            (data_dir / "seeds.json").write_text(
                json.dumps([
                    {
                        "repo": "pyscf/pyscf",
                        "domains": ["quantum-chemistry"],
                        "subcategories": ["wavefunction-abinitio"],
                        "note": "Python module for quantum chemistry",
                    }
                ]),
                encoding="utf-8",
            )
            (data_dir / "non_github_seeds.json").write_text(
                json.dumps([
                    {
                        "id": "academic:multiwfn",
                        "full_name": "academic:Multiwfn",
                        "platform": "academic-web",
                        "source": "academic",
                        "url": "http://sobereva.com/multiwfn/",
                        "github_url": "",
                        "description": "Multifunctional wavefunction analyzer for quantum chemistry.",
                        "language": "Fortran",
                        "license": "",
                        "topics": ["multiwfn", "wavefunction"],
                        "domains": ["quantum-chemistry"],
                        "subcategories": ["wavefunction-abinitio"],
                    }
                ]),
                encoding="utf-8",
            )

            # Seed an initial catalog containing 2 valid chem repos + 4 injected non-chem leaks
            langs = [{"name": "Python", "count": 4}, {"name": "Go", "count": 1}, {"name": "C++", "count": 1}]
            lics = [
                {"name": "Unspecified", "count": 1},
                {"name": "Apache-2.0", "count": 3},
                {"name": "MIT", "count": 1},
                {"name": "mit", "count": 1},
            ]
            qc_idx = taxonomy.DOMAIN_INDEX["quantum-chemistry"]
            sub_idx = taxonomy.SUBCATEGORY_INDEX["wavefunction-abinitio"]
            topic_mask = taxonomy.SOURCE_BIT["topic"]
            awesome_mask = taxonomy.SOURCE_BIT["awesome"]

            def mk_row(slug: str, desc: str, stars: int, lang_idx: int, lic_idx: int, mask: int, topics: list[str], hp: str = ""):
                return [
                    slug, desc, stars, 10, lang_idx, lic_idx, 5, "2024-01-01", 0,
                    qc_idx, 1 << qc_idx, [sub_idx], mask, topics, hp, "v1.0", 0, 75.0, 0, "", "",
                ]

            rows = [
                mk_row("pyscf/pyscf", "Python module for quantum chemistry", 2000, 0, 1, topic_mask, ["quantum-chemistry"]),
                mk_row("nmrtist/plotium", "NMR plotting suite", 20, 0, 3, taxonomy.SOURCE_BIT["org"], []),
                mk_row("sindresorhus/awesome", "Awesome lists about all kinds of interesting topics", 350000, 0, 0, awesome_mask, ["lists"]),
                mk_row("ollama/ollama", "Get up and running with Llama, DeepSeek, Qwen", 180000, 1, 2, awesome_mask, ["llm"]),
                mk_row("OrcaSlicer/OrcaSlicer", "G-code generator for 3D printers", 16000, 2, 1, topic_mask, ["3d-printer", "orca"]),
                mk_row("pymupdf/PyMuPDF", "Layout-aware document PDF engine", 11000, 0, 1, topic_mask, ["xps", "pdf-documents"]),
            ]
            (public_dir / "meta.json").write_text(
                json.dumps(
                    {
                        "v": 2,
                        "platforms": taxonomy.PLATFORMS,
                        "domains": taxonomy.DOMAINS,
                        "languages": langs,
                        "licenses": lics,
                        "sources": taxonomy.SOURCES,
                    }
                ),
                encoding="utf-8",
            )
            (public_dir / "repos.json").write_text(json.dumps({"v": 2, "fields": map_mod.V2_FIELDS, "rows": rows}), encoding="utf-8")

            # Add external connectors + install_cmd enrichment + cross-platform DOI & homepage duplicates
            (cache_dir / "ext_pkg_installs.json").write_text(
                json.dumps({"pyscf/pyscf": "pip install pyscf"}),
                encoding="utf-8",
            )
            (cache_dir / "ext_ecosystems.json").write_text(
                json.dumps([
                    {
                        "id": "pypi:pyteomics",
                        "full_name": "PyPI:pyteomics",
                        "platform": "conda-pypi",
                        "source": "pypi",
                        "url": "https://pypi.org/project/pyteomics/",
                        "github_url": "",
                        "description": "Python proteomics mass spectrometry mzML parser and peptide calculator.",
                        "language": "python",
                        "license": "apache 2.0",
                        "topics": ["mass-spectrometry", "proteomics"],
                        "homepage": "https://pyteomics.readthedocs.io",
                        "install_cmd": "pip install pyteomics",
                        "is_peer_reviewed": True,
                    },
                    {
                        "id": "pypi:pyscf",
                        "full_name": "PyPI:pyscf",
                        "platform": "conda-pypi",
                        "source": "pypi",
                        "url": "https://pypi.org/project/pyscf/",
                        "github_url": "https://github.com/pyscf/pyscf",
                        "description": "PySCF quantum chemistry",
                        "install_cmd": "pip install pyscf",
                        "topics": ["quantum-chemistry"],
                    },
                ]),
                encoding="utf-8",
            )
            # Duplicate tool across Zenodo DOI + Academic Homepage
            (cache_dir / "ext_forges_pkgs.json").write_text(
                json.dumps([
                    {
                        "id": "gitlab:custom/moletool",
                        "full_name": "gitlab:custom/moletool",
                        "platform": "gitlab",
                        "source": "gitlab",
                        "url": "https://gitlab.com/custom/moletool",
                        "description": "Density functional molecular orbital calculator with DOI 10.1021/acs.jcim.9b00001",
                        "language": "FORTRAN",
                        "license": "BSD-3-Clause",
                        "homepage": "https://moletool-chem.org/docs",
                        "topics": ["dft", "quantum-chemistry"],
                    }
                ]),
                encoding="utf-8",
            )
            (cache_dir / "ext_science_ai.json").write_text(
                json.dumps([
                    {
                        "id": "zenodo:999999",
                        "full_name": "zenodo:moletool-archive",
                        "platform": "zenodo",
                        "source": "zenodo",
                        "url": "https://doi.org/10.1021/acs.jcim.9b00001",
                        "description": "Archived artifact for MoleTool DFT orbital calculator",
                        "topics": ["dft"],
                        "homepage": "http://invalid space url",
                        "license": "CC-BY",
                    }
                ]),
                encoding="utf-8",
            )

            with (
                mock.patch.object(map_mod, "DATA_DIR", data_dir),
                mock.patch.object(map_mod, "STATE_DIR", state_dir),
                mock.patch.object(map_mod, "PUBLIC_DATA_DIR", public_dir),
                mock.patch.object(map_mod, "CACHE_DIR", cache_dir),
            ):
                map_mod.merge_all_platforms(mode="weekly", reclassify=True)

            out_meta = json.loads((public_dir / "meta.json").read_text(encoding="utf-8"))
            out_repos = json.loads((public_dir / "repos.json").read_text(encoding="utf-8"))
            qreport = json.loads((state_dir / "quality_report.json").read_text(encoding="utf-8"))

            names = {r[0] for r in out_repos["rows"]}
            self.assertIn("pyscf/pyscf", names)
            self.assertIn("nmrtist/plotium", names)
            self.assertIn("academic:Multiwfn", names)
            self.assertIn("PyPI:pyteomics", names)

            # All 4 injected leaks purged!
            for leak in ("sindresorhus/awesome", "ollama/ollama", "OrcaSlicer/OrcaSlicer", "pymupdf/PyMuPDF"):
                self.assertNotIn(leak, names)

            # DOI dedup merged gitlab:custom/moletool and zenodo:moletool-archive into 1 row with both sources
            mole_rows = [r for r in out_repos["rows"] if "moletool" in r[0].lower()]
            self.assertEqual(len(mole_rows), 1)
            src_mask = int(mole_rows[0][12])
            self.assertTrue(bool(src_mask & taxonomy.SOURCE_BIT["gitlab"]))
            self.assertTrue(bool(src_mask & taxonomy.SOURCE_BIT["zenodo"]))

            # Canonical license & language checks + pyscf enriched with pypi install_cmd
            lic_names = [x["name"] for x in out_meta["licenses"]]
            self.assertEqual(len(lic_names), len({x.lower() for x in lic_names}), f"Duplicate license case: {lic_names}")
            lang_names = [x["name"] for x in out_meta["languages"]]
            self.assertNotIn("FORTRAN", lang_names)
            self.assertIn("Fortran", lang_names)

            pyscf_row = next(r for r in out_repos["rows"] if r[0] == "pyscf/pyscf")
            self.assertEqual(pyscf_row[20], "pip install pyscf")

            self.assertEqual(qreport["github_purged_count"], 4)
            self.assertEqual(qreport["hygiene"]["malformed_homepage_count"], 0)


if __name__ == "__main__":
    unittest.main()
