import io
import json
import sys
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crawl_science_ai as csa


class _FakeResponse(io.BytesIO):
    headers: dict[str, str] = {}


class CrawlScienceAiTests(unittest.TestCase):
    def test_openalex_extracts_license_lang_and_rejects_non_software(self):
        def fake_fetch(url, **kwargs):
            if "1549-9596" in url or "0003-2700" in url:
                return {
                    "results": [
                        {
                            "id": "https://openalex.org/W1001",
                            "doi": "https://doi.org/10.1021/acs.jcim.4c00001",
                            "title": "MolPrep: A Python package for molecular standardization",
                            "publication_year": 2025,
                            "publication_date": "2025-05-01",
                            "cited_by_count": 22,
                            "primary_location": {"landing_page_url": "https://github.com/org/molprep", "license": "cc-by"},
                            "keywords": [{"display_name": "cheminformatics"}],
                            "concepts": [],
                            "abstract_inverted_index": {
                                "MolPrep": [0], "is": [1], "an": [2], "open-source": [3], "Python": [4],
                                "package": [5], "for": [6], "SMILES": [7], "chemistry.": [8],
                            },
                        },
                        {
                            "id": "https://openalex.org/W1002",
                            "doi": "https://doi.org/10.1021/acs.jcim.4c00002",
                            "title": "Clinical chemistry assay of liver enzymes in mice",
                            "publication_year": 2025,
                            "publication_date": "2025-05-02",
                            "cited_by_count": 10,
                            "primary_location": {},
                            "keywords": [],
                            "concepts": [],
                            "abstract_inverted_index": {"Wet": [0], "lab": [1], "chemistry": [2], "experiment": [3], "on": [4], "mice.": [5]},
                        },
                    ]
                }
            return {"results": []}

        with mock.patch.object(csa, "http_get_json", side_effect=fake_fetch):
            recs = csa.crawl_openalex("weekly")

        self.assertGreaterEqual(len(recs), 1)
        w1 = next(r for r in recs if r["id"] == "openalex:W1001")
        self.assertEqual(w1["language"], "Python")
        self.assertEqual(w1["license"], "CC-BY-4.0")
        self.assertEqual(w1["github_url"], "https://github.com/org/molprep")
        self.assertEqual(w1["install_cmd"], "DOI: 10.1021/acs.jcim.4c00001")
        self.assertFalse(any(r["id"] == "openalex:W1002" for r in recs))

    def test_openalex_sends_api_key_in_authorization_header(self):
        secret = "INERT_TEST_KEY+1/="
        captured = []

        def fake_urlopen(req, **kwargs):
            captured.append(req)
            return _FakeResponse(json.dumps({"results": []}).encode("utf-8"))

        with mock.patch.dict("os.environ", {"OPENALEX_API_KEY": secret}), mock.patch.object(
            csa, "safe_urlopen", side_effect=fake_urlopen
        ):
            csa.crawl_openalex("weekly")

        self.assertGreaterEqual(len(captured), 1)
        for req in captured:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
            self.assertNotIn("api_key", qs)
            self.assertNotIn(secret, req.full_url)
            self.assertNotIn(urllib.parse.quote(secret), req.full_url)
            self.assertEqual(req.get_header("Authorization"), f"Bearer {secret}")

    def test_openalex_omits_authorization_header_when_api_key_unset(self):
        captured = []

        def fake_urlopen(req, **kwargs):
            captured.append(req)
            return _FakeResponse(json.dumps({"results": []}).encode("utf-8"))

        with mock.patch.dict("os.environ", {"OPENALEX_API_KEY": ""}), mock.patch.object(
            csa, "safe_urlopen", side_effect=fake_urlopen
        ):
            csa.crawl_openalex("weekly")

        self.assertGreaterEqual(len(captured), 1)
        for req in captured:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
            self.assertNotIn("api_key", qs)
            self.assertIsNone(req.get_header("Authorization"))

    def test_huggingface_filters_non_chem_lora_and_accepts_mlip(self):
        good = {
            "id": "fairchem/UMA-MLIP-1.0",
            "likes": 45,
            "downloads": 5000,
            "tags": ["mlip", "interatomic-potentials", "license:mit"],
            "pipeline_tag": "",
        }
        bad_lora = {
            "id": "user/anime-crystal-images-for-lora",
            "likes": 80,
            "downloads": 12000,
            "tags": ["text-to-image", "lora", "stable-diffusion"],
            "pipeline_tag": "text-to-image",
        }
        self.assertTrue(csa._is_valid_hf_entry("model", good, "fairchem"))
        self.assertFalse(csa._is_valid_hf_entry("model", bad_lora, "crystal"))

    def test_zenodo_record_creation_and_language_inference(self):
        rec = csa.make_record(
            rec_id="zenodo:999",
            full_name="zenodo/NMRPeakPick",
            platform="zenodo",
            source="zenodo",
            url="https://zenodo.org/records/999",
            description="An open-source Python package for NMR peak picking and DOSY spectroscopy.",
            license_str="cc-by-4.0",
            topics=["nmr", "spectroscopy"],
            homepage="http:/example.org/nmr",
        )
        self.assertEqual(rec["language"], "Python")
        self.assertEqual(rec["license"], "CC-BY-4.0")
        self.assertEqual(rec["homepage"], "http://example.org/nmr")


if __name__ == "__main__":
    unittest.main()
