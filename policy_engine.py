import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from models import Category, Decision, DocumentAnalysis


class PolicyEngine:

    def __init__(self, policy_path="expense_policy.json"):
        self.policy = json.loads(
            Path(policy_path).read_text(encoding="utf-8")
        )

    @staticmethod
    def money(value):
        return Decimal(str(value)).quantize(Decimal("0.01"))

    def determine_category(
        self, analysis: DocumentAnalysis
    ) -> Category:

        totals = defaultdict(Decimal)

        for item in analysis.line_items:
            totals[item.category] += abs(
                self.money(item.amount_eur)
            )

        if not totals:
            return Category.OTHER

        return max(totals, key=totals.get)

    def evaluate(
        self,
        analysis: DocumentAnalysis,
        claimed_amount,
        is_duplicate=False
    ) -> tuple[Decision, str]:

        category = self.determine_category(analysis)
        amount = self.money(analysis.amount_eur)
        claimed = self.money(claimed_amount)
        policy = self.policy

        # Duplicate document
        if is_duplicate:
            return (
                Decision(policy["duplicate_decision"]),
                "Duplicate document detected. "
                "Reviewer should check previous submissions."
            )

        # Credit note
        if analysis.is_credit_note or amount < 0:
            return (
                Decision(policy["credit_note_decision"]),
                "Credit note detected. "
                "Reviewer should verify the refund."
            )

        # Alcohol
        if (
            analysis.contains_alcohol is True
            and not policy["alcohol_allowed"]
        ):
            return (
                Decision.REJECTED,
                "The document contains alcohol, "
                "which is not reimbursable."
            )

        # Personal expenses
        if (
            analysis.is_personal_expense is True
            and not policy["personal_expenses_allowed"]
        ):
            return (
                Decision.REJECTED,
                "Personal expenses are not reimbursable."
            )

        # Amount mismatch
        if policy["amount_must_match"] and amount != claimed:
            return (
                Decision.MANUAL_REVIEW,
                f"Claimed amount is {claimed} EUR, "
                f"but the document total is {amount} EUR. "
                "Reviewer should verify the discrepancy."
            )

        # Uncertain extraction
        if analysis.is_uncertain or not analysis.line_items:
            return (
                Decision.MANUAL_REVIEW,
                f"{analysis.explanation} "
                "Reviewer should verify the identified issue."
            )

        # Unknown personal expense status
        if analysis.is_personal_expense is None:
            return (
                Decision.MANUAL_REVIEW,
                "Reviewer should verify whether "
                "the expense is personal."
            )

        # Unknown alcohol status for meals
        if (
            category == Category.MEAL
            and analysis.contains_alcohol is None
        ):
            return (
                Decision.MANUAL_REVIEW,
                "Reviewer should verify whether "
                "the receipt contains alcohol."
            )

        # Business purpose
        if (
            policy["business_purpose_required"]
            and analysis.has_business_purpose is not True
        ):
            return (
                Decision.MANUAL_REVIEW,
                "Business purpose is unclear. "
                "Reviewer should request clarification."
            )

        # Meal
        if category == Category.MEAL:

            limit = self.money(policy["meal_limit"])

            if analysis.is_client_meal:
                if analysis.client_name and analysis.client_name.strip():
                    limit = self.money(
                        policy["client_meal_limit"]
                    )
                elif amount > limit:
                    if amount > self.money(policy["client_meal_limit"]):
                        return (
                            Decision.REJECTED,
                            "Meal exceeds the maximum client meal limit."
                        )

                    return (
                        Decision.MANUAL_REVIEW,
                        "Client name is missing. "
                        "Reviewer should verify the client's identity."
                    )

            if amount <= limit:
                return (
                    Decision.APPROVED,
                    f"Meal amount of {amount} EUR "
                    f"is within the {limit} EUR limit."
                )

            return (
                Decision.REJECTED,
                f"Meal amount of {amount} EUR "
                f"exceeds the {limit} EUR limit."
            )

        # Transport
        if category == Category.TRANSPORT:

            if (
                analysis.transport_type == "public_transport"
                and policy["public_transport_approved"]
            ):
                return (
                    Decision.APPROVED,
                    "Public transport with a clear business purpose."
                )

            if analysis.transport_type == "taxi":
                return (
                    Decision.APPROVED,
                    "Taxi expense has a clear business purpose."
                )

            return (
                Decision.MANUAL_REVIEW,
                "Reviewer should verify the transport type "
                "and reimbursement eligibility."
            )

        # Accommodation
        if category == Category.ACCOMMODATION:

            if not analysis.nights or analysis.nights <= 0:
                return (
                    Decision.MANUAL_REVIEW,
                    "Number of nights is missing. "
                    "Reviewer should verify the hotel stay."
                )

            accommodation_total = sum(
                self.money(item.amount_eur)
                for item in analysis.line_items
                if item.category == Category.ACCOMMODATION
            )

            nightly_rate = accommodation_total / analysis.nights
            limit = self.money(
                policy["accommodation_limit_per_night"]
            )

            if nightly_rate <= limit:
                return (
                    Decision.APPROVED,
                    f"Accommodation costs {nightly_rate:.2f} EUR "
                    f"per night, within the {limit} EUR limit."
                )

            return (
                Decision.REJECTED,
                f"Accommodation costs {nightly_rate:.2f} EUR "
                f"per night, exceeding the {limit} EUR limit."
            )

        # Equipment, software and services
        if category in (
            Category.EQUIPMENT,
            Category.SOFTWARE,
            Category.SERVICES
        ):

            limit = self.money(
                policy[f"{category.value}_limit"]
            )

            if amount <= limit:
                return (
                    Decision.APPROVED,
                    f"{category.value.capitalize()} expense "
                    f"is within the {limit} EUR limit."
                )

            return (
                Decision.MANUAL_REVIEW,
                f"{category.value.capitalize()} expense "
                f"exceeds {limit} EUR. "
                "Reviewer should authorize the expense."
            )

        # Other
        return (
            Decision.MANUAL_REVIEW,
            "No specific policy covers this category. "
            "Reviewer should verify reimbursement eligibility."
        )