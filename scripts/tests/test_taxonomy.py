import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taxonomy import (
    DOMAINS,
    PLATFORMS,
    PLATFORM_INDEX,
    SOURCES,
    SOURCE_BIT,
    classify_repo,
    compute_quality_and_flags,
    days_since,
    normalize_platform,
    score_chemistry_relevance,
)


class TaxonomyTestCase(unittest.TestCase):
    def test_fourteen_domains_defined(self):
        self.assertEqual(len(DOMAINS), 14)

    def test_nmrtist_plotium_zero_topics_accepted(self):
        repo = {
            "full_name": "nmrtist/plotium",
            "description": "Scientific data analysis and figure preparation",
            "topics": [],
            "stars": 3,
            "is_fork": False,
            "is_archived": False,
            "release_tag": "v0.2.0",
            "license": "MIT",
            "readme_snippet": "Import NMR, mass spectrometry, electrophysiology, and XRD data. DOSY and relaxation analysis.",
        }
        signals = {"org", "readme", "readme:DOSY NMR"}
        ok, score, _ = score_chemistry_relevance(repo, signals, chem_orgs={"nmrtist"})
        self.assertTrue(ok)
        self.assertGreaterEqual(score, 50)

        primary, doms, subs, _ = classify_repo(repo, signals)
        self.assertIn(primary, ("spectroscopy-analytical", "viz-plotting"))
        self.assertIn("nmr-spectroscopy", subs)

        _, flags = compute_quality_and_flags(repo, score, pushed_days_ago=4, created_days_ago=200, signals=signals, is_awesome=False)
        self.assertTrue(bool(flags & 4), "nmrtist/plotium should be flagged as a Niche Gem")

    def test_rohankishore_plotium_accepted(self):
        repo = {
            "full_name": "rohankishore/Plotium",
            "description": "Python Library to plot Chemical Periodic Trends",
            "topics": ["chemistry", "cheminformatics", "chemistry-plotter", "plotting"],
            "stars": 7,
            "is_fork": False,
            "is_archived": False,
            "release_tag": "1.0.0",
            "license": "MIT",
        }
        signals = {"topic", "readme"}
        ok, score, _ = score_chemistry_relevance(repo, signals)
        self.assertTrue(ok)
        primary, doms, subs, _ = classify_repo(repo, signals)
        self.assertIn(primary, ("viz-plotting", "education-curated"))

    def test_traps_rejected(self):
        traps = [
            {
                "full_name": "home-assistant/frontend",
                "description": "Frontend for Home Assistant",
                "topics": ["polymer", "webcomponents", "home-assistant"],
                "stars": 4000,
                "is_fork": False,
            },
            {
                "full_name": "pallets/flask",
                "description": "The Python micro framework for building web applications.",
                "topics": ["python", "flask", "web"],
                "stars": 68000,
                "is_fork": False,
            },
            {
                "full_name": "someone/multicoin-address-validator",
                "description": "Validate cryptocurrency and NMR Numeraire wallet addresses",
                "topics": ["nmr", "cryptocurrency", "wallet"],
                "stars": 120,
                "is_fork": False,
            },
            {
                "full_name": "someone/gnome-battery-widget",
                "description": "Show laptop battery percentage in status bar",
                "topics": ["battery", "gnome-shell"],
                "stars": 45,
                "is_fork": False,
            },
            {
                "full_name": "someone/audio-dft-visualizer",
                "description": "Real-time audio spectrum analyzer using discrete fourier transform",
                "topics": ["dft", "audio"],
                "stars": 80,
                "is_fork": False,
            },
        ]
        for repo in traps:
            ok, _, reason = score_chemistry_relevance(repo, {"topic"})
            self.assertFalse(ok, f"Trap {repo['full_name']} should be rejected, got reason={reason}")

    def test_v2_platforms_and_sources_contract(self):
        expected_platforms = [
            "github", "gitlab", "huggingface", "zenodo", "cran-bioc", "conda-pypi",
            "biotools-rsd", "spectro-dir", "journals", "sourceforge", "julia-matlab",
            "maven", "academic-web",
        ]
        self.assertEqual([p["id"] for p in PLATFORMS], expected_platforms)
        self.assertEqual(PLATFORM_INDEX["github"], 0)
        self.assertEqual(PLATFORM_INDEX["academic-web"], 12)
        self.assertEqual(normalize_platform("codeberg"), "gitlab")

        expected_sources = [
            "topic", "readme", "org", "awesome", "joss", "crates", "npm", "seed",
            "gitlab", "sourceforge", "conda", "cran", "bioconductor", "julia", "matlab", "maven",
            "zenodo", "figshare", "huggingface", "biotools", "rsd", "aiida", "msutils", "nmrbox",
            "galaxy", "openalex", "academic",
        ]
        self.assertEqual(SOURCES, expected_sources)
        self.assertEqual(len(SOURCES), 27)
        self.assertLess(SOURCE_BIT["academic"], 1 << 31)

    def test_non_github_positive_records_and_scoring(self):
        cases = [
            (
                {
                    "full_name": "gitlab:ase/ase",
                    "platform": "gitlab",
                    "description": "Atomic Simulation Environment for computational chemistry and DFT workflows",
                    "topics": ["computational-chemistry", "dft"],
                    "stars": 180,
                    "license": "LGPL-2.1",
                    "release_tag": "3.23.0",
                },
                {"gitlab"},
                "quantum-chemistry",
                False,
            ),
            (
                {
                    "full_name": "CRAN:ChemoSpec",
                    "platform": "cran-bioc",
                    "description": "Exploratory chemometrics for spectroscopy (NMR, IR, Raman)",
                    "topics": ["chemometrics", "nmr"],
                    "stars": 0,
                    "downloads": 0,
                    "license": "GPL-3",
                    "release_tag": "6.1.10",
                },
                {"cran"},
                "spectroscopy-analytical",
                False,
            ),
            (
                {
                    "full_name": "Bioc:xcms",
                    "platform": "cran-bioc",
                    "description": "LC/MS and GC/MS mass spectrometry data analysis for metabolomics",
                    "topics": ["mass-spectrometry", "metabolomics"],
                    "stars": 0,
                    "downloads": 0,
                    "license": "GPL-2",
                    "release_tag": "4.2.0",
                },
                {"bioconductor"},
                "spectroscopy-analytical",
                False,
            ),
            (
                {
                    "full_name": "hf:model/DeepChem/ChemBERTa-77M-MLM",
                    "platform": "huggingface",
                    "description": "Pretrained SMILES chemical language model for molecular property prediction",
                    "topics": ["smiles", "cheminformatics"],
                    "stars": 85,
                    "downloads": 120000,
                    "license": "MIT",
                },
                {"huggingface"},
                "ml-ai-chemistry",
                False,
            ),
            (
                {
                    "full_name": "OpenAlex:Multiwfn-Wavefunction-Analyzer",
                    "platform": "journals",
                    "description": "Multiwfn: A multifunctional wavefunction analyzer for quantum chemistry",
                    "topics": ["quantum-chemistry"],
                    "stars": 15000,
                    "is_peer_reviewed": True,
                },
                {"openalex"},
                "quantum-chemistry",
                True,
            ),
        ]
        for repo, sigs, expected_dom, expect_peer_reviewed in cases:
            ok, score, reason = score_chemistry_relevance(repo, sigs)
            self.assertTrue(ok, f"Expected {repo['full_name']} accepted, got {reason} (score={score})")
            primary, doms, _, _ = classify_repo(repo, sigs)
            self.assertIn(expected_dom, [primary] + doms, f"{repo['full_name']} classified as {primary}/{doms}")
            quality, flags = compute_quality_and_flags(
                repo, score, pushed_days_ago=30, created_days_ago=400, signals=sigs, is_awesome=False
            )
            self.assertGreaterEqual(quality, 35.0, f"{repo['full_name']} quality too low: {quality}")
            self.assertLessEqual(quality, 100.0)
            self.assertTrue(bool(flags & 32), f"{repo['full_name']} must have isNonGithub bit 5 set")
            self.assertEqual(bool(flags & 8), expect_peer_reviewed)

    def test_non_github_traps_rejected(self):
        non_gh_traps = [
            (
                {
                    "full_name": "gitlab:ansible/molecule",
                    "platform": "gitlab",
                    "description": "Molecule aids in the development and testing of Ansible roles",
                    "topics": ["ansible-role"],
                    "stars": 500,
                },
                {"gitlab"},
            ),
            (
                {
                    "full_name": "hf:model/org/generic-chat-7b",
                    "platform": "huggingface",
                    "description": "General purpose conversational assistant trained on web text",
                    "topics": ["llm", "chat"],
                    "stars": 400,
                    "downloads": 50000,
                },
                {"huggingface"},
            ),
            (
                {
                    "full_name": "conda:flask",
                    "platform": "conda-pypi",
                    "description": "Flask is a micro web framework for Python applications",
                    "topics": ["flask", "web"],
                    "downloads": 5000000,
                },
                {"conda"},
            ),
            (
                {
                    "full_name": "maven:org.springframework:spring-boot-starter",
                    "platform": "maven",
                    "description": "Core starter for Spring Boot web applications",
                    "topics": ["spring-boot"],
                },
                {"maven"},
            ),
            (
                {
                    "full_name": "hf:dataset/web3/numeraire-nmr-prices",
                    "platform": "huggingface",
                    "description": "Historical cryptocurrency prices for NMR Numeraire ERC20 token",
                    "topics": ["nmr", "cryptocurrency"],
                    "stars": 15,
                },
                {"huggingface"},
            ),
            (
                {
                    "full_name": "sf:audio-dft-visualizer",
                    "platform": "sourceforge",
                    "description": "Audio spectrum analyzer and music visualizer using discrete fourier transform",
                    "topics": ["dft", "audio"],
                    "stars": 30,
                },
                {"sourceforge"},
            ),
        ]
        for repo, sigs in non_gh_traps:
            ok, score, reason = score_chemistry_relevance(repo, sigs)
            self.assertFalse(ok, f"Non-GitHub trap {repo['full_name']} should be rejected (score={score}, reason={reason})")

    def test_days_since_date_only(self):
        d = days_since("2026-11-20")
        self.assertGreaterEqual(d, 0)
        self.assertLess(d, 100)

    def test_trap_word_boundaries_no_false_defi_hit(self):
        repo = {
            "full_name": "jcheminf/ADMETlab",
            "platform": "journals",
            "description": "Web platform with well-defined ADMET endpoints and molecular descriptors",
            "topics": ["admet", "cheminformatics"],
            "stars": 120,
            "is_peer_reviewed": True,
        }
        ok, score, reason = score_chemistry_relevance(repo, {"openalex"})
        self.assertTrue(ok, f"Should not false-trigger trap:defi on 'well-defined': reason={reason}, score={score}")

    def test_quality_bounds_and_archive_penalty(self):
        repo = {
            "full_name": "org/active-tool",
            "platform": "github",
            "description": "Density functional theory toolkit for molecular calculations",
            "stars": 1000,
            "license": "MIT",
            "release_tag": "v1.2.0",
            "is_archived": False,
        }
        q_active, f_active = compute_quality_and_flags(
            repo, relevance_score=60, pushed_days_ago=0, created_days_ago=500, signals={"topic"}, is_awesome=False
        )
        repo_arch = {**repo, "is_archived": True}
        q_arch, f_arch = compute_quality_and_flags(
            repo_arch, relevance_score=60, pushed_days_ago=0, created_days_ago=500, signals={"topic"}, is_awesome=False
        )
        self.assertGreaterEqual(q_active, 1.0)
        self.assertLessEqual(q_active, 100.0)
        self.assertAlmostEqual(q_active - q_arch, 18.0, places=1)
        self.assertFalse(bool(f_active & 1))
        self.assertTrue(bool(f_arch & 1))

    def test_extract_github_slug_and_license_normalization(self):
        from merge_all_platforms import extract_github_slug, normalize_license

        self.assertEqual(extract_github_slug("https://github.com/pyscf/pyscf.git"), "pyscf/pyscf")
        self.assertEqual(extract_github_slug("https://www.github.com/RDKit/rdkit/releases"), "rdkit/rdkit")
        self.assertIsNone(extract_github_slug("https://github.com/topics/chemistry"))
        self.assertEqual(normalize_license("NOASSERTION"), "")
        self.assertEqual(normalize_license("MIT"), "MIT")


if __name__ == "__main__":
    unittest.main()
