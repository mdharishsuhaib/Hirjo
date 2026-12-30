import unittest

from recruitshield.source_verification import (
    apply_source_verification,
    extract_claims,
    verify_offer_sources,
)


OFFER = """Subject: Offer of Employment – Junior Software Developer

Dear Candidate,

We are pleased to offer you the position of Junior Software Developer at Infosys.

Position: Junior Software Developer
Work Location: Bengaluru

Please confirm through the official recruitment channel.

Regards,
Human Resources
Infosys
"""


class SourceVerificationTests(unittest.TestCase):
    def test_tavily_is_skipped_without_an_api_key(self):
        from recruitshield import source_verification

        original = source_verification._tavily_api_key
        source_verification._tavily_api_key = lambda: ""
        try:
            self.assertEqual(source_verification._search_tavily("Infosys official website"), [])
        finally:
            source_verification._tavily_api_key = original

    def test_extracts_employer_and_role_from_offer(self):
        claims = extract_claims(OFFER)
        self.assertEqual(claims["employer"], "Infosys")
        self.assertIn("Junior Software Developer", claims["role"])

    def test_missing_public_details_stay_unverified(self):
        checks = verify_offer_sources(
            "Please attend the interview on Monday.",
            search=lambda _query: [],
            fetch=lambda _url: "",
        )
        self.assertFalse(checks["employer"]["verified"])
        self.assertFalse(checks["recruiter"]["verified"])
        self.assertFalse(checks["opportunity"]["verified"])
        self.assertEqual(checks["employer"]["status"], "Unverified")
        self.assertFalse(checks["links_in_message_opened"])

    def test_employer_verification_does_not_verify_recruiter_or_vacancy(self):
        def search(query):
            if "Infosys" in query and "careers" not in query:
                return [{
                    "title": "Infosys",
                    "url": "https://en.wikipedia.org/wiki/Infosys",
                    "snippet": "Infosys is an Indian multinational information technology company.",
                    "source": "wikipedia",
                }, {
                    "title": "Infosys official website",
                    "url": "https://www.infosys.com/",
                    "snippet": "Infosys",
                    "source": "duckduckgo",
                }]
            return []

        def fetch(url):
            if "infosys.com" in url:
                return "Welcome to Infosys. Official company website."
            return ""

        checks = verify_offer_sources(OFFER, search=search, fetch=fetch)
        self.assertTrue(checks["employer"]["verified"])
        self.assertFalse(checks["recruiter"]["verified"])
        self.assertFalse(checks["opportunity"]["verified"])

    def test_vacancy_can_verify_without_verifying_recruiter(self):
        def search(query):
            if "careers" in query:
                return [{
                    "title": "Junior Software Developer careers at Infosys",
                    "url": "https://www.infosys.com/careers/junior-software-developer",
                    "snippet": "Junior Software Developer",
                    "source": "duckduckgo",
                }]
            return [{
                "title": "Infosys official website",
                "url": "https://www.infosys.com/",
                "snippet": "Infosys",
                "source": "duckduckgo",
            }]

        def fetch(url):
            if "careers" in url:
                return "Infosys careers: Junior Software Developer opening in Bengaluru."
            if "infosys.com" in url:
                return "Welcome to Infosys."
            return ""

        checks = verify_offer_sources(OFFER, search=search, fetch=fetch)
        self.assertTrue(checks["employer"]["verified"])
        self.assertTrue(checks["opportunity"]["verified"])
        self.assertFalse(checks["recruiter"]["verified"])

    def test_recruiter_can_verify_without_verifying_vacancy(self):
        offer = OFFER + "\nContact: careers@infosys.com\n"

        def search(query):
            return [{
                "title": "Infosys official website",
                "url": "https://www.infosys.com/",
                "snippet": "Infosys",
                "source": "duckduckgo",
            }]

        def fetch(url):
            if "infosys.com" in url:
                return "Welcome to Infosys. Contact careers@infosys.com for hiring."
            return ""

        checks = verify_offer_sources(offer, search=search, fetch=fetch)
        self.assertTrue(checks["employer"]["verified"])
        self.assertTrue(checks["recruiter"]["verified"])
        self.assertFalse(checks["opportunity"]["verified"])

    def test_message_links_are_not_used_as_verification_targets(self):
        opened = []

        def fetch(url):
            opened.append(url)
            return ""

        text = OFFER + "\nApply at https://evil-careers.example/login"
        verify_offer_sources(text, search=lambda _query: [], fetch=fetch)
        self.assertFalse(any("evil-careers.example" in url for url in opened))

    def test_apply_updates_report_without_changing_risk(self):
        report = {
            "risk": "Insufficient Evidence",
            "investigation": {
                "employer_verified": False,
                "recruiter_verified": False,
                "opportunity_verified": False,
            },
        }
        updated = apply_source_verification(
            "Please attend the interview on Monday.",
            report,
            search=lambda _query: [],
            fetch=lambda _url: "",
        )
        self.assertEqual(updated["risk"], "Insufficient Evidence")
        self.assertFalse(updated["investigation"]["employer_verified"])
        self.assertEqual(updated["investigation"]["three_questions"][0]["status"], "Unverified")
        self.assertFalse(updated["investigation"]["source_verification"]["links_in_message_opened"])


if __name__ == "__main__":
    unittest.main()
