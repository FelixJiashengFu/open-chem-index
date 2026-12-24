"""Rules of scripts/catalog_consolidate.py: what is folded, what is dropped, and what must be left alone."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from catalog_consolidate import (  # noqa: E402
    ALIASES_PATH,
    collapse_maven_modules,
    collapse_model_families,
    consolidate_catalog,
    drop_unofficial_copies,
    fold_aliases,
    fold_packages,
    is_download_bait,
    load_aliases,
    noise_reason,
    npm_claim_is_unrelated,
    tool_key,
)
from taxonomy import SOURCE_BIT, broad_subcategories  # noqa: E402


def rec(name, platform="github", desc="", stars=0, src="topic", **extra):
    base = {
        "full_name": name, "platform": platform, "desc": desc, "stars": stars, "forks": 0, "topics": [],
        "src_mask": SOURCE_BIT[src], "flags": 0, "quality": 10.0, "homepage": "", "install_cmd": "",
        "url": f"https://github.com/{name}" if platform == "github" else f"https://registry.example/{platform}/{tool_key(name)}",
        "created_date": "2020-01-01",
    }
    base.update(extra)
    return base


def names(records):
    return [r["full_name"] for r in records]


class PackageFolding(unittest.TestCase):
    def test_registry_listing_moves_onto_the_repository_card(self):
        home = rec("rdkit/rdkit", desc="Cheminformatics and machine-learning toolkit", stars=3000, src="seed")
        listing = rec("conda-forge:rdkit", "conda-pypi", "Open-source cheminformatics", src="conda",
                      install_cmd="conda install -c conda-forge rdkit", flags=8)
        kept, folded = fold_packages([home, listing])
        self.assertEqual((names(kept), folded), (["rdkit/rdkit"], 1))
        self.assertEqual(kept[0]["packages"][0][:2], ["conda-forge", "rdkit"])
        self.assertEqual(kept[0]["install_cmd"], "conda install -c conda-forge rdkit")
        self.assertTrue(kept[0]["src_mask"] & SOURCE_BIT["conda"])
        self.assertTrue(kept[0]["flags"] & 8, "peer-review flag must survive")

    def test_equal_name_alone_is_not_evidence(self):
        a = rec("somebody/orca", desc="Whale acoustics recorder", stars=400)
        b = rec("conda-forge:orca", "conda-pypi", "Workflow task manager", src="conda")
        self.assertEqual(fold_packages([a, b])[1], 0)

    def test_listing_that_points_at_another_repository_is_not_folded(self):
        orca = rec("academic:ORCA", "academic-web", "Ab initio, DFT and semiempirical quantum chemistry package", topics=["quantum-chemistry"],
                   homepage="https://www.faccts.de/orca/")
        task = rec("conda-forge:orca", "conda-pypi", "Python library for task orchestration", src="conda",
                   topics=["chemistry", "quantum-chemistry", "conda-forge"], homepage="http://github.com/udst/orca")
        self.assertEqual(fold_packages([orca, task])[1], 0)

    def test_crawler_topics_are_not_identity(self):
        home = rec("someone/tracer", desc="quantum transport solver", stars=300)
        moved = rec("PyPI:nglview", "conda-pypi", "Jupyter widget to view molecular structures and trajectories", src="conda",
                    homepage="https://github.com/arose/nglview")
        viewer = rec("nglviewer/nglview", desc="Jupyter widget to interactively view molecular structures and trajectories", stars=900)
        self.assertEqual(fold_packages([viewer, moved])[1], 1, "a renamed upstream repository still folds")
        other = rec("PyPI:nglview", "conda-pypi", "Jupyter widget to view molecular structures and trajectories", src="conda",
                    homepage="https://github.com/someone/unrelated-viewer")
        self.assertEqual(fold_packages([dict(viewer), other])[1], 0, "a listing pointing at an unrelated repository stays apart")
        listing = rec("conda-forge:tracer", "conda-pypi", "Lightweight tracing helpers", src="conda", topics=["quantum-chemistry"])
        self.assertEqual(fold_packages([home, listing])[1], 0)

    def test_two_comparable_projects_with_one_name_stay_apart(self):
        ms = rec("sirius-ms/sirius", desc="fragmentation spectra annotation", stars=120)
        dft = rec("electronic-structure/SIRIUS", desc="fragmentation planewave spectra", stars=130)
        listing = rec("biotools/SIRIUS", "biotools-rsd", "fragmentation spectra annotation", src="biotools")
        kept, folded = fold_packages([ms, dft, listing])
        if folded:  # allowed only when the evidence singles out the mass-spectrometry tool
            self.assertIn("packages", ms)
        self.assertNotIn("packages", dft)

    def test_binding_is_not_the_library_it_wraps(self):
        self.assertNotEqual(tool_key("Julia:ASE.jl"), tool_key("gitlab:ase/ase"))

    def test_curated_alias(self):
        home, listing = rec("a/tool-ng", stars=50), rec("biotools/Tool", "biotools-rsd", src="biotools")
        kept, n = fold_aliases([home, listing], {"biotools/tool": "a/tool-ng"})
        self.assertEqual((names(kept), n), (["a/tool-ng"], 1))

    def test_maven_modules_become_one_listing(self):
        mods = [rec(f"maven:org.openscience.cdk:cdk-{m}", "maven", src="maven") for m in ("core", "io", "smiles")]
        kept, n = collapse_maven_modules(mods)
        self.assertEqual((len(kept), n), (1, 2))


class Copies(unittest.TestCase):
    DESC = "OpenMolcas is a quantum chemistry software package"

    def test_forks_repeating_the_description_are_dropped(self):
        home = rec("Molcas/OpenMolcas", "gitlab", self.DESC, stars=60, src="seed")
        forks = [rec(f"user{i}/openmolcas", "gitlab", self.DESC) for i in range(3)]
        kept, dropped = drop_unofficial_copies([home, *forks])
        self.assertEqual((names(kept), len(dropped)), (["Molcas/OpenMolcas"], 3))

    def test_seed_is_never_dropped(self):
        a, b = rec("big/tool", desc=self.DESC, stars=900), rec("small/tool", desc=self.DESC, src="seed")
        self.assertEqual(len(drop_unofficial_copies([a, b])[0]), 2)

    def test_model_family_keeps_the_best_known_member(self):
        fam = [rec(f"hf:model/lab/chembert-step-{i}00", "huggingface", "x", stars=i, src="huggingface") for i in range(1, 6)]
        kept, n = collapse_model_families(fam)
        self.assertEqual((names(kept), n), (["hf:model/lab/chembert-step-500"], 4))
        self.assertIn("+4 related uploads", kept[0]["desc"])


class Noise(unittest.TestCase):
    def test_homonyms(self):
        cases = {
            "homonym:xps_laptop": rec("u/dell-xps-13", desc="Arch Linux on the Dell XPS 13"),
            "homonym:orca_software": rec("u/orca-slicer-profiles", desc="Filament profiles for Orca"),
            "homonym:topspin_game": rec("u/topspin-2k25", desc="TopSpin 2K25 trainer"),
            "homonym:ab_initio_etl": rec("u/abinitio-to-pyspark", desc="Data migration from Ab Initio"),
            "homonym:ansible_molecule": rec("u/molecule-role", desc="Ansible role tested with molecule"),
        }
        for reason, record in cases.items():
            self.assertEqual(noise_reason(record), reason)

    def test_chemistry_context_protects_the_same_keyword(self):
        for record in (
            rec("u/orca-parser", desc="Parse ORCA quantum chemistry output files on Linux"),
            rec("u/xps-fit", desc="XPS peak fitting notebook"),
            rec("faccts/opi", desc="ORCA Python interface for computational chemistry agents"),
        ):
            self.assertEqual(noise_reason(record), "", record["full_name"])

    def test_fake_installer(self):
        bait = rec("x/gaussian-16", stars=190, topics=["gaussian-demo", "gaussian-pc", "portable"], created_date="2026-02-01")
        self.assertTrue(is_download_bait(bait))
        self.assertFalse(is_download_bait({**bait, "forks": 12}))
        self.assertFalse(is_download_bait({**bait, "topics": ["chemistry"]}))

    def test_seed_overrides_every_noise_rule(self):
        self.assertEqual(noise_reason(rec("u/orca-slicer", desc="slicer", src="seed")), "")

    def test_hugging_face_account_names(self):
        hit = rec("hf:model/ramananth1/llama-8b", "huggingface", "Model for raman \u2014 tags: text-generation", src="huggingface")
        real = rec("hf:dataset/lab/raman-spectra", "huggingface", "Dataset for raman \u2014 tags: raman", src="huggingface")
        self.assertEqual(noise_reason(hit), "hf_account_name_match")
        self.assertEqual(noise_reason(real), "")


class InstallClaims(unittest.TestCase):
    def test_unrelated_npm_package_is_not_an_install_command(self):
        self.assertTrue(npm_claim_is_unrelated("rdkit/rdkit", "npm install debugdebug"))
        self.assertTrue(npm_claim_is_unrelated("x/chemometrics-agent-skill", "npm install dsh-research-ml-modeling"))

    def test_related_or_owner_scoped_packages_stay(self):
        for full_name, cmd in (
            ("epam/Indigo", "npm install indigo-ketcher"),
            ("chemistry/chemical-libraries", "npm install @chemistry/molecule"),
            ("zbc0315/dsh-synomega", "npm install @tom2012/dsh-synomega"),
            ("Membrizard/ml_conformer_generator", "npm install mlconfgen"),
            ("rdkit/rdkit", "pip install rdkit"),
        ):
            self.assertFalse(npm_claim_is_unrelated(full_name, cmd), cmd)


class WholePass(unittest.TestCase):
    def test_second_run_changes_nothing(self):
        data = [
            rec("rdkit/rdkit", desc="Cheminformatics toolkit", stars=3000, src="seed"),
            rec("conda-forge:rdkit", "conda-pypi", "cheminformatics", src="conda"),
            rec("u/dell-xps", desc="Dell XPS hackintosh"),
        ]
        once, stats = consolidate_catalog(data)
        self.assertEqual(stats["noise"], {"homonym:xps_laptop": 1})
        before = json.dumps(once, sort_keys=True)
        twice, again = consolidate_catalog(once)
        self.assertEqual(json.dumps(twice, sort_keys=True), before)
        self.assertEqual((again["noise"], again["packages_folded"]), ({}, 0))


class AliasTable(unittest.TestCase):
    def test_table_is_flat_and_has_no_self_reference(self):
        aliases = load_aliases()
        self.assertTrue(ALIASES_PATH.exists() and len(aliases) >= 50)
        for listing, target in aliases.items():
            self.assertNotEqual(listing, target)
            self.assertNotIn(target, aliases, f"{listing} -> {target} is a chain")


class BroadVocabulary(unittest.TestCase):
    def test_hyphenated_topics_count(self):
        found = broad_subcategories("", "", ["quantum-espresso", "first-principles"])
        self.assertIn("dft-electronic", found)

    def test_unrelated_text_gets_nothing(self):
        self.assertEqual(broad_subcategories("u/recipes", "Weekend cooking", ["food"]), [])


if __name__ == "__main__":
    unittest.main()
