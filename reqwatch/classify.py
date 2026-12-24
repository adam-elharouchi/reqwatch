"""Title -> (family, level). Implements docs/classify.md; change both together."""

import re

DATA, STRATEGY, FINANCE = "DATA_ANALYTICS", "STRATEGY_OPS", "FINANCE"
PRODUCT, OTHER = "PRODUCT", "OTHER"
INTERN, NEW_GRAD, MID, SENIOR = "INTERN", "NEW_GRAD", "MID", "SENIOR"

FAMILIES = (DATA, STRATEGY, FINANCE, PRODUCT, OTHER)
LEVELS = (INTERN, NEW_GRAD, MID, SENIOR)


def _words(*patterns: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{'|'.join(patterns)})\b", re.IGNORECASE)


_LEVEL_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (INTERN, _words(r"interns?", r"internships?", r"co-?ops?")),
    (
        NEW_GRAD,
        _words(
            r"new grad(?:uate)?s?",
            r"graduates?",
            r"university grads?",
            r"campus",
            r"early[- ]career",
            r"entry[- ]level",
            r"junior",
            r"jr",
            r"rotational",
        ),
    ),
    (
        SENIOR,
        _words(
            r"senior",
            r"sr",
            r"staff(?! accountant)",
            r"principal",
            r"lead(?! gen)",
            r"leader",
            r"head",
            r"director",
            r"vp",
            r"vice president",
            r"chief",
            r"iii",
            r"iv",
            r"group product manager",
            r"engineering manager",
        ),
    ),
    (SENIOR, re.compile(r"^\s*manager\b", re.IGNORECASE)),
    (NEW_GRAD, _words(r"associate(?! (?:manager|general counsel))")),
)

_FAMILY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        DATA,
        _words(
            r"data (?:analysts?|scientists?|engineers?|strategists?|science|analytics|governance)",
            r"analytics engineers?",
            r"applied scientists?",
            r"business intelligence",
            r"bi",
            r"decision scien(?:ce|tists?)",
            r"product analysts?",
        ),
    ),
    (PRODUCT, _words(r"product (?:managers?|management|owner|lead|director)", r"head of product")),
    (
        OTHER,
        _words(
            r"engineers?",
            r"engineering",
            r"developers?",
            r"technicians?",
            r"architects?",
            r"designers?",
            r"counsel",
            r"recruit(?:er|ers|ing|ment)",
            r"account (?:executives?|managers?|directors?)",
            r"sales(?! (?:strategy|operations|ops))",
            r"customer success",
            r"marketing",
            r"solutions",
            r"deployment strategists?",
            r"(?:people|it|legal|security|network|reliability) operations",
        ),
    ),
    (
        FINANCE,
        _words(
            r"finance",
            r"financial(?! services)",
            r"fp&a",
            r"account(?:ing|ants?)",
            r"treasury",
            r"tax",
            r"audit(?:ors?)?",
            r"controller",
            r"credit analysts?",
            r"collections",
            r"investments?",
            r"macro analysts?",
        ),
    ),
    (
        STRATEGY,
        _words(
            r"strategy",
            r"strategists?",
            r"strategic",
            r"operations",
            r"ops",
            r"bizops",
            r"chief of staff",
            r"(?:risk|fraud|kyc) analysts?",
        ),
    ),
    (DATA, _words(r"analytics", r"business analysts?")),
)

_LEADING_YEAR = re.compile(r"^\s*(?:20\d\d)\s*[-–—:]?\s*")
_NAME_END = re.compile(r"\s*(?:[,(\[:]|\s[-–—]\s)")


def _first(rules: tuple[tuple[str, re.Pattern[str]], ...], text: str) -> str | None:
    return next((label for label, pattern in rules if pattern.search(text)), None)


def classify_level(title: str) -> str:
    return _first(_LEVEL_RULES, title) or MID


def classify_family(title: str) -> str:
    title = _LEADING_YEAR.sub("", title)
    job_name = _NAME_END.split(title, maxsplit=1)[0]
    return _first(_FAMILY_RULES, job_name) or _first(_FAMILY_RULES, title) or OTHER


def classify(title: str) -> tuple[str, str]:
    return classify_family(title), classify_level(title)
