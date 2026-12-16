"""Tests for src/schema_check.py using a small made-up season (no download needed)."""

import itertools

import pytest

from download_data import season_code, season_codes
from schema_check import check_season, parse_dates, referee_name_clusters, read_raw

import pandas as pd

TEAMS = [f"Team {chr(65 + i)}" for i in range(20)]
HEADER = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,Referee,HF,AF,HY,AY,HR,AR,B365H,B365D,B365A"


def make_season(date_style="short", rows=None, header=HEADER) -> bytes:
    """A valid 380-match season as CSV bytes. Dates run Aug 2014 to May 2015."""
    fixtures = list(itertools.permutations(TEAMS, 2))  # 380 home/away pairs
    dates = pd.date_range("2014-08-16", "2015-05-24", periods=len(fixtures))
    fmt = "%d/%m/%y" if date_style == "short" else "%d/%m/%Y"
    lines = [header]
    for (home, away), d in zip(fixtures, dates):
        lines.append(f"E0,{d.strftime(fmt)},15:00,{home},{away},1,0,H,M Oliver,10,12,1,2,0,0,2.1,3.4,3.5")
    if rows is not None:
        lines = [header] + rows(lines[1:])
    return ("\n".join(lines) + "\n,,,,,\n").encode("utf-8")  # trailing blank row, like real files


def statuses(report):
    return {c.name: c.status for c in report.checks}


def test_season_codes():
    assert season_code(2014) == "1415"
    assert season_code(2025) == "2526"
    codes = season_codes()
    assert codes[0] == "1415" and codes[-1] == "2526" and len(codes) == 12


def test_valid_season_passes():
    report = check_season("1415", make_season())
    assert report.worst == "PASS", report.checks


def test_long_dates_also_pass():
    assert check_season("1415", make_season(date_style="long")).worst == "PASS"


def test_parse_dates_handles_both_formats():
    parsed, formats = parse_dates(pd.Series(["16/08/14", "16/08/2014", "rubbish"]))
    assert parsed.iloc[0] == parsed.iloc[1] == pd.Timestamp("2014-08-16")
    assert pd.isna(parsed.iloc[2])
    assert formats == {"dd/mm/yyyy": 1, "dd/mm/yy": 1}


def test_blank_trailing_rows_are_dropped():
    df, encoding = read_raw(make_season())
    assert len(df) == 380
    assert encoding == "utf-8-sig"


def test_missing_column_fails():
    header = HEADER.replace(",HF,", ",XX,")
    assert statuses(check_season("1415", make_season(header=header)))["Columns"] == "FAIL"


def test_short_season_fails_row_count():
    report = check_season("1415", make_season(rows=lambda r: r[:300]))
    assert statuses(report)["Row count"] == "FAIL"


def test_duplicate_match_fails():
    report = check_season("1415", make_season(rows=lambda r: r + [r[0]]))
    assert statuses(report)["Duplicates"] == "FAIL"


def test_missing_referee_fails():
    report = check_season("1415", make_season(rows=lambda r: [r[0].replace("M Oliver", "")] + r[1:]))
    assert statuses(report)["Referees"] == "FAIL"


def test_out_of_range_cards_fail():
    bad = lambda r: [r[0].replace(",1,2,0,0,", ",1,25,0,0,")] + r[1:]  # 25 away yellows
    assert statuses(check_season("1415", make_season(rows=bad)))["Value ranges"] == "FAIL"


def test_date_outside_season_fails():
    bad = lambda r: [r[0].replace(r[0].split(",")[1], "01/01/20")] + r[1:]
    assert statuses(check_season("1415", make_season(rows=bad)))["Dates"] == "FAIL"


def test_garbled_names_fail():
    content = make_season().replace(b"M Oliver", "M OliverÃ©".encode("utf-8"))
    assert statuses(check_season("1415", content))["Encoding"] == "FAIL"


def test_cp1252_file_warns_but_reads():
    content = make_season().decode("utf-8").replace("M Oliver", "M Olivér").encode("cp1252")
    report = check_season("1415", content)
    assert statuses(report)["Encoding"] == "WARN"
    assert "M Olivér" in report.referees


def test_referee_name_clusters():
    names = {"M Oliver", "Michael Oliver", "A Taylor", "M. Oliver"}
    assert referee_name_clusters(names) == [["M Oliver", "M. Oliver", "Michael Oliver"]]


def test_referee_profile_and_overlap(tmp_path):
    from referee_names import careers_overlap, load_referee_matches, profile_names

    (tmp_path / "E0_1415.csv").write_bytes(
        make_season(rows=lambda r: [r[0].replace("M Oliver", "O Oliver")] + r[1:]))
    matches = load_referee_matches(tmp_path)
    profile = profile_names(matches)
    assert profile.loc["M Oliver", "matches"] == 379
    assert profile.loc["O Oliver", "matches"] == 1
    assert profile.loc["O Oliver", "seasons"] == "14/15"
    assert careers_overlap(profile.loc["M Oliver"], profile.loc["O Oliver"])


def test_referee_name_map_is_well_formed():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "data" / "reference" / "referee_name_map.csv"
    m = pd.read_csv(path, dtype=str)
    assert list(m.columns) == ["raw_name", "canonical_name", "full_name", "status", "note"]
    assert m["raw_name"].is_unique
    assert set(m["status"]) <= {"proposed", "confirmed"}
    # every canonical name must itself be a raw name that maps to itself
    canon = set(m["canonical_name"])
    self_mapped = set(m.loc[m["raw_name"] == m["canonical_name"], "raw_name"])
    assert canon <= self_mapped
