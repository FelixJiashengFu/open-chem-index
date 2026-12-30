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

    def test_mega_orgs_and_zero_evidence_leaks_rejected(self):
        leaks = [
            ({"full_name": "sindresorhus/awesome", "description": "Awesome lists about all kinds of interesting topics", "topics": ["lists", "awesome"], "stars": 300000}, {"awesome"}),
            ({"full_name": "vinta/awesome-python", "description": "A curated list of awesome Python frameworks", "topics": ["python", "awesome"], "stars": 200000}, {"awesome"}),
            ({"full_name": "ollama/ollama", "description": "Get up and running with Llama, DeepSeek, Qwen", "topics": ["llm", "go"], "stars": 180000}, {"awesome", "readme"}),
            ({"full_name": "karpathy/nn-zero-to-hero", "description": "Neural Networks: Zero to Hero", "topics": ["neural-networks"], "stars": 26000}, {"readme"}),
            ({"full_name": "gorhill/uBlock", "description": "uBlock Origin - An efficient blocker for Chromium and Firefox", "topics": ["adblock"], "stars": 70000}, {"awesome"}),
            ({"full_name": "facebookresearch/detectron2", "description": "Detectron2 is a platform for object detection and segmentation", "topics": ["object-detection"], "stars": 35000}, {"org", "readme"}),
            ({"full_name": "bytedance/xgplayer", "description": "A HTML5 video player with a parser that saves traffic", "topics": ["video", "html5"], "stars": 9300}, {"org"}),
            ({"full_name": "google-deepmind/alphacode", "description": "Competitive programming code generation benchmark", "topics": ["code-generation"], "stars": 2500}, {"org"}),
            ({"full_name": "someone/cpp-atomic-queue", "description": "Lock-free atomic ring buffer in C++20", "topics": ["cpp", "concurrency"], "stars": 800}, {"readme"}),
            ({"full_name": "someone/awesome-random", "description": "Curated list of web dev bookmarks", "topics": ["awesome"], "stars": 100}, {"awesome"}),
        ]
        for repo, sigs in leaks:
            ok, score, reason = score_chemistry_relevance(repo, sigs, chem_orgs={"bytedance", "facebookresearch", "google-deepmind", "nmrtist"})
            self.assertFalse(ok, f"Leak {repo['full_name']} should be rejected, got score={score}, reason={reason}")

    def test_pure_chem_org_with_sparse_desc_accepted(self):
        repo = {
            "full_name": "nmrtist/nmr-helper",
            "description": "Helper utility for relaxation tables and contour levels",
            "topics": [],
            "stars": 5,
            "is_fork": False,
        }
        ok, score, _ = score_chemistry_relevance(repo, {"org"}, chem_orgs={"nmrtist"})
        self.assertTrue(ok)
        self.assertGreaterEqual(score, 50)

    def test_word_boundary_no_substring_misclassification(self):
        # 'other'/'there'/'thermo'/'hero' must NOT hit 'her' -> fuelcell-electrocatalysis
        r1 = {"full_name": "org/thermo-helper", "description": "There are other phase equilibria tools here", "topics": ["thermodynamics"]}
        _, _, subs1, _ = classify_repo(r1, {"topic"})
        self.assertNotIn("fuelcell-electrocatalysis", subs1)

        # 'database'/'based'/'phase' must NOT hit 'ase' -> qc-parsers-workflows
        r2 = {"full_name": "org/smiles-database", "description": "Database based on phase properties", "topics": ["smiles"]}
        _, _, subs2, _ = classify_repo(r2, {"topic"})
        self.assertNotIn("qc-parsers-workflows", subs2)

        # 'pharmaceutical' must NOT hit 'mace' -> mlip-potentials
        r3 = {"full_name": "org/pharmaceutical-qsar", "description": "Pharmaceutical QSAR solubility modeling", "topics": ["qsar"]}
        _, _, subs3, _ = classify_repo(r3, {"topic"})
        self.assertNotIn("mlip-potentials", subs3)

        # 'specific' must NOT hit 'cif' -> crystal-cif
        r4 = {"full_name": "org/raman-specific", "description": "Specific baseline correction for Raman spectra", "topics": ["raman"]}
        _, _, subs4, _ = classify_repo(r4, {"topic"})
        self.assertNotIn("crystal-cif", subs4)

        # 'windows'/'dose' must NOT hit 'dos' -> solidstate-calphad
        r5 = {"full_name": "org/dose-response-qsar", "description": "Windows GUI for dose response IC50 toxicity curves", "topics": ["qsar"]}
        _, _, subs5, _ = classify_repo(r5, {"topic"})
        self.assertNotIn("solidstate-calphad", subs5)

        # Exact 'ase' topic or repo slug SHOULD still hit qc-parsers-workflows
        r6 = {"full_name": "ase/ase", "description": "Atomic Simulation Environment", "topics": ["ase"]}
        _, _, subs6, _ = classify_repo(r6, {"gitlab"})
        self.assertIn("qc-parsers-workflows", subs6)

    def test_thin_subcategories_classification(self):
        c1 = {"full_name": "ur-whitelab/chemcrow-public", "description": "Chemistry LLM agent integrating synthesis and cheminformatics tools", "topics": ["chemcrow", "llm4chem"]}
        p1, _, s1, _ = classify_repo(c1, {"topic"})
        self.assertEqual(p1, "ml-ai-chemistry")
        self.assertIn("chem-llm-agents", s1)

        c2 = {"full_name": "emdgroup/baybe", "description": "Bayesian optimization for self-driving labs and chemical reaction optimization", "topics": ["bayesian-optimization", "self-driving-labs"]}
        p2, _, s2, _ = classify_repo(c2, {"topic"})
        self.assertEqual(p2, "lab-automation-eln")
        self.assertIn("self-driving-labs", s2)

        c3 = {"full_name": "RadonPy/RadonPy", "description": "Automated polymer informatics and BigSMILES force field simulation", "topics": ["polymer-informatics", "bigsmiles"]}
        p3, _, s3, _ = classify_repo(c3, {"topic"})
        self.assertIn("polymers-softmatter", s3)
        self.assertEqual(p3, "materials-crystallography")

    def test_source_aliases_v2_extensions(self):
        from taxonomy import normalize_source
        self.assertEqual(normalize_source("pypi"), "conda")
        self.assertEqual(normalize_source("debichem"), "conda")
        self.assertEqual(normalize_source("spack"), "conda")
        self.assertEqual(normalize_source("juliahub"), "julia")

    def test_homonym_traps_rejected_while_genuine_chem_accepted(self):
        homonyms = [
            ({"full_name": "OrcaSlicer/OrcaSlicer", "description": "G-code generator for 3D printers", "topics": ["orca", "3d-printer"], "stars": 16000}, {"topic"}),
            ({"full_name": "pymupdf/PyMuPDF", "description": "Layout-aware PDF document engine", "topics": ["xps", "pdf-documents"], "stars": 11000}, {"topic"}),
            ({"full_name": "WebODM/OpenSplat", "description": "3D gaussian splatting for drones", "topics": ["gaussian", "splatting", "radiance-field"], "stars": 2000}, {"topic"}),
            ({"full_name": "Dirkster99/AvalonDock", "description": "WPF document docking library", "topics": ["wpf", "docking"], "stars": 1700}, {"readme"}),
            ({"full_name": "MingLunHan/CIF-PyTorch", "description": "Continuous Integrate-and-Fire for speech recognition", "topics": ["cif", "speech-recognition"], "stars": 200}, {"topic"}),
            ({"full_name": "caiomborges/Python-XTB-API", "description": "Python API for the XTB global trading platform", "topics": ["xtb", "forex"], "stars": 120}, {"topic"}),
            ({"full_name": "mikeclayton/Kingsland.MofParser", "description": "C# library for Managed Object Format (MOF) files", "topics": ["mof"], "stars": 50}, {"topic"}),
            ({"full_name": "someone/unlisted-orca-slicer", "description": "Open 3D printing slicer profile for ORCA", "topics": ["orca", "3d-printing"], "stars": 90}, {"topic"}),
            ({"full_name": "someone/unlisted-xps-pdf", "description": "XPS viewer and PDF document reader", "topics": ["xps", "pdf-documents"], "stars": 50}, {"topic"}),
        ]
        for repo, sigs in homonyms:
            ok, score, reason = score_chemistry_relevance(repo, sigs)
            self.assertFalse(ok, f"Homonym trap {repo['full_name']} should be rejected (score={score}, reason={reason})")

        genuine = [
            ({"full_name": "faccts/opi", "description": "ORCA Python Interface for quantum chemistry calculations", "topics": ["orca", "quantum-chemistry"], "stars": 200}, {"topic"}),
            ({"full_name": "org/xps-analyzer", "description": "X-ray photoelectron spectroscopy XPS peak fitting for catalysis", "topics": ["xps", "spectroscopy", "catalysis"], "stars": 40}, {"topic"}),
            ({"full_name": "org/cif-reader", "description": "Crystallographic Information File CIF parser for unit cell symmetry", "topics": ["cif", "crystallography"], "stars": 30}, {"topic"}),
            ({"full_name": "org/mof-adsorbent", "description": "Metal-organic framework MOF porosity and adsorption isotherm tool", "topics": ["mof", "metal-organic-frameworks"], "stars": 45}, {"topic"}),
            ({"full_name": "org/xtb-driver", "description": "Tight-binding GFN2-xTB quantum chemistry wrapper", "topics": ["xtb", "quantum-chemistry"], "stars": 35}, {"topic"}),
        ]
        for repo, sigs in genuine:
            ok, score, reason = score_chemistry_relevance(repo, sigs)
            self.assertTrue(ok, f"Genuine chem {repo['full_name']} rejected: score={score}, reason={reason}")

    def test_font_xps_rietveld_cif_xtb_homonyms_and_clean_org_precedence(self):
        rejected = [
            ({"full_name": "RandomMaerks/Overused-Grotesk", "description": "A variable sans serif typeface inspired by the classic neo-grotesk Swiss design", "topics": ["font", "typeface", "typography", "sans"], "stars": 849}, {"topic"}),
            ({"full_name": "teamdfir/sift", "description": "SIFT forensic workstation toolkit", "topics": ["forensics", "sift", "sans", "memory-forensics"], "stars": 557}, {"topic"}),
            ({"full_name": "johnzero7/XNALaraMesh", "description": "Blender addon Import/Export XPS Models, Poses", "topics": ["xps", "blender", "addon", "xnalara"], "stars": 600}, {"topic", "readme"}),
            ({"full_name": "rietveld-codereview/rietveld", "description": "Code Review, hosted on Google App Engine", "topics": [], "stars": 588}, {"readme"}),
            ({"full_name": "peterszombati/xapi-node", "description": "xStation5 Trading API for NodeJS/JS", "topics": ["xtb", "trading"], "stars": 65}, {"topic"}),
            ({"full_name": "adobe/aem-core-cif-components", "description": "Adobe Experience Manager Core CIF Components", "topics": ["cif", "adobe"], "stars": 110}, {"topic"}),
        ]
        for repo, sigs in rejected:
            ok, score, reason = score_chemistry_relevance(repo, sigs)
            self.assertFalse(ok, f"Expected trap {repo['full_name']} to be rejected, got ok={ok}, score={score}, reason={reason}")

        ok, score, reason = score_chemistry_relevance(
            {
                "full_name": "materialsproject/custodian",
                "description": "A simple, robust and flexible just-in-time job management framework",
                "topics": [],
                "stars": 192,
            },
            {"awesome", "org", "readme"},
            chem_orgs={"materialsproject"},
        )
        self.assertTrue(ok, f"Expected pure chem org repo custodian to pass even with awesome signal, got score={score}, reason={reason}")


class _ForbiddenSubcategoryPatterns:
    def items(self):
        raise AssertionError("classify_repo must use the inverted index, not SUBCATEGORY_PATTERNS")

    def __iter__(self):
        raise AssertionError("classify_repo must use the inverted index, not SUBCATEGORY_PATTERNS")

    def __getitem__(self, key):
        raise AssertionError("classify_repo must use the inverted index, not SUBCATEGORY_PATTERNS")


class InvertedIndexParityAndRegressionTests(unittest.TestCase):
    @staticmethod
    def _reference_score_subcategories(taxonomy_mod, topic_set, full_name, desc, query_hints, readme):
        sub_scores = {}
        for sub_id, pat_list in taxonomy_mod.SUBCATEGORY_PATTERNS.items():
            pts = 0
            for kw, pat in pat_list:
                if kw in topic_set:
                    pts += 5
                elif pat.search(full_name):
                    pts += 4
                elif pat.search(desc) or pat.search(query_hints):
                    pts += 3
                elif pat.search(readme):
                    pts += 2
            if pts > 0:
                sub_scores[sub_id] = pts
        return sub_scores

    def test_inverted_index_parity_with_reference_loop_on_catalog_and_edge_cases(self):
        import json
        import taxonomy as taxonomy_mod

        repos_path = Path(__file__).resolve().parents[2] / "public" / "data" / "repos.json"
        with repos_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        fields = payload["fields"]
        idx = {name: i for i, name in enumerate(fields)}
        topics_vocab = payload.get("topicsVocab")
        rows = payload["rows"][:500]
        self.assertGreaterEqual(len(rows), 500)

        cases = [
            (
                {
                    "full_name": row[idx["fullName"]],
                    "description": row[idx["desc"]],
                    "topics": (
                        [topics_vocab[t] for t in (row[idx["topics"]] or []) if isinstance(t, int) and 0 <= t < len(topics_vocab)]
                        if isinstance(topics_vocab, list)
                        else (row[idx["topics"]] or [])
                    ),
                    "url": row[idx["url"]],
                    "readme_snippet": "",
                },
                set(),
            )
            for row in rows
        ]
        # Edge cases: trailing punctuation (dftb+, zeo++), boundary rejections, #sat, Chinese text, readme/query_hints
        cases.extend([
            (
                {"full_name": "org/dftb+-zeo++", "description": "Tight-binding dftb+ and zeo++ porous analysis (not dftb+2) #sat 数学建模",
                 "topics": ["dftb+", "cheminformatics"], "readme_snippet": "molecular dynamics with gromacs"},
                {"topic:quantum-chemistry"},
            ),
            (
                {"full_name": "ase/ase", "description": "Atomic Simulation Environment",
                 "topics": ["ase"], "readme_snippet": "density functional theory calculations"},
                {"readme:dft"},
            ),
        ])

        for repo, signals in cases:
            full_name = (repo.get("full_name") or "").lower()
            desc = (repo.get("description") or "").lower()
            topic_set = {t.lower() for t in (repo.get("topics") or [])}
            readme = (repo.get("readme_snippet") or "").lower()
            query_hints = " ".join(s for s in signals if ":" in s).lower()

            got = taxonomy_mod._score_subcategories(topic_set, full_name, desc, query_hints, readme)
            want = self._reference_score_subcategories(taxonomy_mod, topic_set, full_name, desc, query_hints, readme)
            self.assertEqual(got, want, f"Subcategory score mismatch for {repo['full_name']}")

    def test_classify_repo_uses_inverted_index_not_linear_patterns_loop(self):
        from unittest import mock
        import taxonomy as taxonomy_mod

        self.assertTrue(taxonomy_mod._SUBCATEGORY_TOKEN_INDEX)
        self.assertTrue(taxonomy_mod._TOPIC_TO_ENTRIES)
        self.assertEqual(set(taxonomy_mod.SUBCATEGORY_PATTERNS.keys()), set(taxonomy_mod.SUBCATEGORY_RULES.keys()))

        with mock.patch.object(taxonomy_mod, "SUBCATEGORY_PATTERNS", _ForbiddenSubcategoryPatterns()):
            primary, doms, subs, _ = classify_repo(
                {
                    "full_name": "rdkit/rdkit",
                    "description": "Cheminformatics and machine learning software with dftb+ support",
                    "topics": ["cheminformatics"],
                    "readme_snippet": "Open-source molecular toolkit",
                },
                {"topic:cheminformatics"},
            )
        self.assertTrue(primary)
        self.assertTrue(doms)
        self.assertTrue(subs)


if __name__ == "__main__":
    unittest.main()
