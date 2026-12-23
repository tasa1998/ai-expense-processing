import unittest
from pathlib import Path

from models import Category, Decision, DocumentAnalysis, LineItem
from policy_engine import PolicyEngine


class TestPolicyEngine(unittest.TestCase):

    def setUp(self):
        policy_path = (
            Path(__file__).resolve().parents[1]
            / "expense_policy.json"
        )
        self.engine = PolicyEngine(policy_path)

    def create_analysis(
        self,
        category=Category.MEAL,
        amount=25,
        **overrides
    ):
        data = {
            "vendor": "Test Vendor",
            "document_number": "INV-001",
            "amount_eur": amount,
            "line_items": [
                LineItem(
                    description="Test item",
                    category=category,
                    amount_eur=amount
                )
            ],
            "contains_alcohol": False,
            "is_personal_expense": False,
            "has_business_purpose": True,
            "is_client_meal": False,
            "client_name": None,
            "transport_type": None,
            "nights": None,
            "is_credit_note": False,
            "is_uncertain": False,
            "explanation": "Test document"
        }

        data.update(overrides)

        return DocumentAnalysis(**data)

    def assert_decision(
        self,
        analysis,
        expected,
        claimed_amount=None,
        is_duplicate=False
    ):
        if claimed_amount is None:
            claimed_amount = analysis.amount_eur

        decision, reasoning = self.engine.evaluate(
            analysis,
            claimed_amount,
            is_duplicate
        )

        self.assertEqual(decision, expected)
        self.assertTrue(reasoning.strip())

    def test_meal_boundary_values(self):
        cases = [
            (29.99, Decision.APPROVED),
            (30.00, Decision.APPROVED),
            (30.01, Decision.REJECTED)
        ]

        for amount, expected in cases:
            with self.subTest(amount=amount):
                analysis = self.create_analysis(amount=amount)
                self.assert_decision(analysis, expected)

    def test_client_meal_boundary_values(self):
        cases = [
            (79.99, Decision.APPROVED),
            (80.00, Decision.APPROVED),
            (80.01, Decision.REJECTED)
        ]

        for amount, expected in cases:
            with self.subTest(amount=amount):
                analysis = self.create_analysis(
                    amount=amount,
                    is_client_meal=True,
                    client_name="Beta Ltd"
                )
                self.assert_decision(analysis, expected)

    def test_client_name_missing(self):
        analysis = self.create_analysis(
            amount=60,
            is_client_meal=True,
            client_name=None
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )

    def test_equipment_software_services_boundaries(self):
        categories = [
            Category.EQUIPMENT,
            Category.SOFTWARE,
            Category.SERVICES
        ]

        cases = [
            (199.99, Decision.APPROVED),
            (200.00, Decision.APPROVED),
            (200.01, Decision.MANUAL_REVIEW)
        ]

        for category in categories:
            for amount, expected in cases:
                with self.subTest(
                    category=category,
                    amount=amount
                ):
                    analysis = self.create_analysis(
                        category=category,
                        amount=amount
                    )
                    self.assert_decision(analysis, expected)

    def test_accommodation_boundary_values(self):
        cases = [
            (239.98, Decision.APPROVED),
            (240.00, Decision.APPROVED),
            (240.02, Decision.REJECTED)
        ]

        for amount, expected in cases:
            with self.subTest(amount=amount):
                analysis = self.create_analysis(
                    category=Category.ACCOMMODATION,
                    amount=amount,
                    nights=2
                )
                self.assert_decision(analysis, expected)

    def test_accommodation_missing_nights(self):
        analysis = self.create_analysis(
            category=Category.ACCOMMODATION,
            amount=110
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )

    def test_public_transport(self):
        analysis = self.create_analysis(
            category=Category.TRANSPORT,
            amount=300,
            transport_type="public_transport"
        )

        self.assert_decision(analysis, Decision.APPROVED)

    def test_business_taxi(self):
        analysis = self.create_analysis(
            category=Category.TRANSPORT,
            transport_type="taxi"
        )

        self.assert_decision(analysis, Decision.APPROVED)

    def test_personal_taxi(self):
        analysis = self.create_analysis(
            category=Category.TRANSPORT,
            transport_type="taxi",
            is_personal_expense=True,
            has_business_purpose=False
        )

        self.assert_decision(analysis, Decision.REJECTED)

    def test_alcohol(self):
        analysis = self.create_analysis(
            amount=10,
            contains_alcohol=True
        )

        self.assert_decision(analysis, Decision.REJECTED)

    def test_personal_expense(self):
        analysis = self.create_analysis(
            is_personal_expense=True
        )

        self.assert_decision(analysis, Decision.REJECTED)

    def test_missing_business_purpose(self):
        analysis = self.create_analysis(
            has_business_purpose=False
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )

    def test_amount_mismatch(self):
        analysis = self.create_analysis(amount=25)

        self.assert_decision(
            analysis,
            Decision.MANUAL_REVIEW,
            claimed_amount=30
        )

    def test_duplicate_document(self):
        analysis = self.create_analysis()

        self.assert_decision(
            analysis,
            Decision.MANUAL_REVIEW,
            is_duplicate=True
        )

    def test_credit_note(self):
        analysis = self.create_analysis(
            category=Category.EQUIPMENT,
            amount=-20,
            is_credit_note=True
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )

    def test_uncertain_document(self):
        analysis = self.create_analysis(
            is_uncertain=True
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )

    def test_mixed_category_document(self):
        analysis = self.create_analysis(
            amount=180,
            line_items=[
                LineItem(
                    description="Keyboard",
                    category=Category.EQUIPMENT,
                    amount_eur=60
                ),
                LineItem(
                    description="Mouse",
                    category=Category.EQUIPMENT,
                    amount_eur=40
                ),
                LineItem(
                    description="Software license",
                    category=Category.SOFTWARE,
                    amount_eur=80
                )
            ]
        )

        category = self.engine.determine_category(analysis)

        self.assertEqual(category, Category.EQUIPMENT)

    def test_other_category(self):
        analysis = self.create_analysis(
            category=Category.OTHER
        )

        self.assert_decision(
            analysis, Decision.MANUAL_REVIEW
        )


if __name__ == "__main__":
    unittest.main()