"""Company names and page addresses for the website."""
import pandas as pd
import pytest

from pipeline.export_site import _weekly, clean_name, same_name, slugify, unique_slugs


@pytest.mark.parametrize("raw, want", [
    ("Tata Technologies Limited", "Tata Technologies"),
    ("SILVER TOUCH TECHNOLOGIES LTD.", "Silver Touch Technologies"),
    ("Tranway Technologies Limited (BSE Start-Up)", "Tranway Technologies"),
    ("G. K. P. PRINTING & PACKAGING LIMITED", "G. K. P. Printing & Packaging"),
    ("TBO TEK LIMITED", "TBO Tek"),
    ("Jyoti Cnc Automation Limited", "Jyoti CNC Automation"),
    ("NEOPOLITAN PIZZA AND FOODS LIMITED (Formerly Known as Neopolitan Pizza Limited)", "Neopolitan Pizza and Foods"),
    ("BANK OF INDIA LIMITED", "Bank of India"),
    ("M AND B Switchgears Limited", "M and B Switchgears"),
    ("Surevin BPO Services Limied", "Surevin BPO Services"),
    ("SIS LIMITED", "SIS"),
])
def test_clean_name(raw, want):
    assert clean_name(raw) == want


def test_slugs():
    assert slugify("Dr. Lal PathLabs") == "dr-lal-pathlabs"
    assert slugify("Domino's & Co") == "dominos-and-co"
    d = pd.DataFrame({"name": ["Acme", "Acme", "Other"], "listed": ["2012-01-05", "2021-03-04", "2021-03-04"]})
    assert unique_slugs(d) == ["acme-2012", "acme-2021", "other"]


def test_rename_or_the_same_name():
    assert same_name("Gandhar Oil Refinery (India) Limited", "Gandhar Oil Refinery Limited")
    assert same_name("Nirman Agri Gentics Limited", "Nirman Agri Genetics Limited")
    assert not same_name("Zomato Limited", "Eternal Limited")
    assert not same_name("Bajaj Corp Limited", "Bajaj Consumer Care Limited")


def test_weekly_path_keeps_the_first_and_last_day():
    days = pd.bdate_range("2024-01-03", "2024-01-23")  # Wednesday to Tuesday
    path = pd.DataFrame({"date": days, "value": range(110, 110 + len(days)), "nifty500": 100.0})
    w = _weekly(path, days[0])
    assert w["d"] == [-1, 0, 2, 9, 16, 20]
    assert w["v"][:3] == [100, 110, 112] and w["v"][-1] == 124
