import csv
import hashlib
import logging
from pathlib import Path

from ai_client import AIClient
from policy_engine import PolicyEngine
from models import Category, Decision, ClaimResult


BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "documents"
CLAIMS_FILE = BASE_DIR / "claims.csv"
RESULTS_FILE = BASE_DIR / "results.csv"
POLICY_FILE = BASE_DIR / "expense_policy.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def load_claims():
    with CLAIMS_FILE.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        return list(csv.DictReader(file))


def calculate_hash(pdf_path):
    return hashlib.sha256(
        pdf_path.read_bytes()
    ).hexdigest()


def normalize(value):
    return "".join(
        char for char in (value or "").casefold()
        if char.isalnum()
    )


def document_identity(analysis):
    vendor = normalize(analysis.vendor)
    number = normalize(analysis.document_number)

    if vendor and number:
        return vendor, number

    return None


def save_result(writer, result):
    writer.writerow({
        "id": result.id,
        "category": result.category.value,
        "amount_eur": f"{result.amount_eur:.2f}",
        "decision": result.decision.value,
        "reasoning": result.reasoning
    })


def main():
    claims = load_claims()
    ai_client = AIClient()
    policy_engine = PolicyEngine(POLICY_FILE)

    seen_hashes = set()
    seen_documents = set()
    analysis_cache = {}

    logger.info("Loaded %s claims.", len(claims))

    with RESULTS_FILE.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "category",
                "amount_eur",
                "decision",
                "reasoning"
            ]
        )

        writer.writeheader()

        for index, claim in enumerate(claims, start=1):

            logger.info(
                "Processing claim %s/%s | ID: %s",
                index,
                len(claims),
                claim["id"]
            )

            try:
                pdf_path = DOCUMENTS_DIR / claim["document"]

                if not pdf_path.is_file():
                    raise FileNotFoundError(
                        "PDF document is missing."
                    )

                file_hash = calculate_hash(pdf_path)

                is_duplicate = file_hash in seen_hashes
                seen_hashes.add(file_hash)

                cache_key = (
                    file_hash,
                    claim["description"]
                )

                if cache_key in analysis_cache:
                    analysis = analysis_cache[cache_key]
                else:
                    analysis = ai_client.analyze(
                        pdf_path,
                        claim["description"]
                    )
                    analysis_cache[cache_key] = analysis

                identity = document_identity(analysis)

                if identity is not None:
                    if identity in seen_documents:
                        is_duplicate = True

                    seen_documents.add(identity)

                category = policy_engine.determine_category(
                    analysis
                )

                decision, reasoning = policy_engine.evaluate(
                    analysis=analysis,
                    claimed_amount=claim["amount_eur"],
                    is_duplicate=is_duplicate
                )

                result = ClaimResult(
                    id=claim["id"],
                    category=category,
                    amount_eur=analysis.amount_eur,
                    decision=decision,
                    reasoning=reasoning
                )

            except Exception as error:
                logger.error(
                    "Claim %s failed: %s",
                    claim["id"],
                    type(error).__name__
                )

                result = ClaimResult(
                    id=claim["id"],
                    category=Category.OTHER,
                    amount_eur=float(claim["amount_eur"]),
                    decision=Decision.MANUAL_REVIEW,
                    reasoning=(
                        "Automatic document processing failed. "
                        "Amount is taken from the claim and is unverified. "
                        "Reviewer should check the original document."
                    )
                )

            save_result(writer, result)
            file.flush()

            logger.info(
                "Claim %s: %s | %s | %.2f EUR",
                result.id,
                result.decision.value,
                result.category.value,
                result.amount_eur
            )

    logger.info("Processing completed.")
    logger.info("Results saved to %s", RESULTS_FILE)


if __name__ == "__main__":
    main()