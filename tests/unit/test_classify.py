import pytest

from reqwatch.classify import classify_family, classify_level


@pytest.mark.parametrize(
    ("title", "level"),
    [
        ("Software Engineer, Intern", "INTERN"),
        ("Internal Audit Specialist", "MID"),
        ("Internship, Finance", "INTERN"),
        ("Data Analyst, New Grad", "NEW_GRAD"),
        ("Product Manager: New Grad Accelerator", "NEW_GRAD"),
        ("Fraud Operations Associate", "NEW_GRAD"),
        ("Senior Associate, Finance", "SENIOR"),
        ("Associate Director, Strategy", "SENIOR"),
        ("Associate Manager, Events", "MID"),
        ("Staff Accountant", "MID"),
        ("Staff Data Scientist", "SENIOR"),
        ("Data Analyst", "MID"),
        ("Product Manager", "MID"),
        ("Manager, Finance", "SENIOR"),
    ],
)
def test_level(title, level):
    assert classify_level(title) == level


@pytest.mark.parametrize(
    ("title", "family"),
    [
        ("Finance and Strategy Data Analyst", "DATA_ANALYTICS"),
        ("Data Engineer, Product", "DATA_ANALYTICS"),
        ("Data Center Technician", "OTHER"),
        ("Software Engineer, Data Platform", "OTHER"),
        ("Account Executive, Product Sales (Data)", "OTHER"),
        ("Strategic Finance Lead, Product & Engineering", "FINANCE"),
        ("Senior Value Engineer — Financial Services", "OTHER"),
        ("Sales Strategy Analyst", "STRATEGY_OPS"),
        ("2027 - Finance Intern, San Francisco", "FINANCE"),
        ("Product Designer", "OTHER"),
        ("Product Manager, Payments", "PRODUCT"),
        ("Analytics Associate", "DATA_ANALYTICS"),
    ],
)
def test_family(title, family):
    assert classify_family(title) == family
