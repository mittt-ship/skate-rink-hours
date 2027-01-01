"""2026-10-17 に保存した実際のページ・カレンダーで、読み取り結果を確かめる。"""

import datetime as dt
from pathlib import Path

from skate.common import CLOSED, OPEN, PLANNED, UNPUBLISHED, CONFIRMED
from skate.sources import calendars, html_pages, rules

FX = Path(__file__).parent / "fixtures"
TODAY = dt.date(2026, 10, 17)
END = dt.date(2026, 11, 30)


def b(name):
    return (FX / name).read_bytes()


def t(name):
    return (FX / name).read_text(encoding="utf-8")


def sess(rec):
    return [(s.rink, s.start, s.end) for s in sorted(rec.sessions, key=lambda s: (s.rink != "main", s.start))]


def test_maorink():
    r = calendars.parse_maorink(b("maorink_b.ics"), b("maorink_a.ics"), TODAY, END, "u")
    assert sess(r[TODAY]) == [("main", "11:00", "17:30"), ("sub", "11:45", "16:45")]
    assert ("sub", "19:00", "21:00") in sess(r[dt.date(2026, 10, 20)])
    assert r[dt.date(2026, 10, 26)].status == CLOSED


def test_tatsumi():
    r = calendars.parse_tatsumi(b("tatsumi.ics"), TODAY, END, "u")
    assert r[dt.date(2026, 10, 18)].status == CLOSED
    assert r[dt.date(2026, 10, 19)].status == CLOSED
    d20 = r[dt.date(2026, 10, 20)]
    assert d20.status == OPEN and sess(d20) == [("sub", "11:30", "14:00")]
    assert r[dt.date(2026, 11, 5)].status == UNPUBLISHED
    assert r[dt.date(2026, 11, 16)].status == CLOSED


def test_saitama():
    r = calendars.parse_saitama(b("saitama_b.ics"), TODAY, END, "u")
    assert sess(r[TODAY]) == [("main", "10:00", "16:45"), ("sub", "10:00", "17:45")]
    assert sess(r[dt.date(2026, 10, 20)]) == [("sub", "10:00", "17:45")]
    assert ("main", "16:30", "17:45") in sess(r[dt.date(2026, 10, 19)])


def test_daido():
    r = html_pages.parse_daido(t("daido.html"), TODAY, END, "u", TODAY)
    assert r[TODAY].status == CLOSED
    assert sess(r[dt.date(2026, 10, 19)]) == [("main", "14:30", "18:00")]
    assert r[dt.date(2026, 11, 1)].status == UNPUBLISHED


def test_edogawa():
    r = html_pages.parse_edogawa(t("edogawa.html"), TODAY, END, "u", TODAY)
    assert sess(r[TODAY]) == [("main", "10:00", "18:00")]
    assert r[dt.date(2026, 10, 20)].status == CLOSED
    assert sess(r[dt.date(2026, 11, 2)]) == [("main", "9:00", "18:00")]


def test_jingu():
    r = html_pages.parse_jingu(t("jingu.html"), TODAY, END, "u", TODAY)
    assert r[TODAY].basis == CONFIRMED and sess(r[TODAY]) == [("main", "10:00", "18:00")]
    d19 = r[dt.date(2026, 10, 19)]
    assert d19.basis == PLANNED and sess(d19) == [("main", "13:00", "18:00")]


def test_higashiyamato():
    r = html_pages.parse_higashiyamato(t("higashiyamato.html"), TODAY, END, "u", TODAY)
    assert sess(r[TODAY]) == [("main", "13:30", "15:30")]


def test_kirifuri_and_rules():
    manual = rules.read_manual_sheet(t("manual_sheet.csv"))
    r = rules.kirifuri(TODAY, END, "u", manual)
    assert r[dt.date(2026, 10, 24)].basis == CONFIRMED
    assert r[dt.date(2026, 10, 25)].status == CLOSED
    assert r[dt.date(2026, 10, 26)].basis == PLANNED
    u = rules.utsunomiya(TODAY, END, "u")
    assert u[dt.date(2026, 10, 21)].status == CLOSED          # 水曜休場
    assert sess(u[dt.date(2026, 10, 19)]) == [("main", "13:00", "19:00")]
    assert sess(u[TODAY]) == [("main", "9:00", "17:00")]


def test_higashiyamato_early_morning_is_not_trusted():
    r = html_pages.parse_higashiyamato(t("higashiyamato.html"), TODAY, END, "u", TODAY, hour=5)
    assert r[TODAY].status != OPEN


def test_kirifuri_closed_words():
    csv_text = "rink_id,date,start,end,status,note\nkirifuri,2026-10-18,,,休館,\nkirifuri,2026-10-19,,,営業,\n"
    r = rules.kirifuri(TODAY, END, "u", rules.read_manual_sheet(csv_text))
    assert r[dt.date(2026, 10, 18)].status == CLOSED
    assert r[dt.date(2026, 10, 19)].status != OPEN


def test_higashiyamato_images_found_even_if_file_name_changes():
    from skate.sources import documents
    base = "https://www.seibu-leisure.co.jp/web/iceskate/index.html"
    # 実際のページ（9月・10月タブ）
    docs = documents.higashiyamato_images(t("higashiyamato.html"), base, TODAY)
    assert [(y, m) for y, m, _, _ in docs] == [(2026, 9), (2026, 10)]
    # ファイル名の形が変わった11月・年またぎの1月
    html = ('<div class="comp-tab__body"><img src="/image/calendar_nov.jpg" alt="11月のカレンダー">'
            '<img src="/image/cal01.png" alt="1月のカレンダー"></div>')
    docs = documents.higashiyamato_images(html, base, dt.date(2026, 12, 1))
    assert [(y, m) for y, m, _, _ in docs] == [(2026, 11), (2027, 1)]
    assert docs[0][2] == "https://www.seibu-leisure.co.jp/image/calendar_nov.jpg"


def test_shinyoko_access_block_is_not_unpublished(monkeypatch):
    from skate.sources import documents
    monkeypatch.setattr(documents, "fetch_text", lambda url: "<html><iframe>Request unsuccessful. Incapsula incident ID</iframe></html>")
    import pytest
    with pytest.raises(documents.AccessBlocked):
        documents.find_documents("shinyoko", TODAY)


def test_yokohama_month_link_with_space(monkeypatch):
    from skate.sources import documents
    html = '<a href="/wp-content/uploads/2026/11/x-1.pdf">★2027年 1月の一般滑走営業カレンダー</a>'
    monkeypatch.setattr(documents, "fetch_text", lambda url: html)
    docs = documents.find_documents("yokohama", TODAY)
    assert [(y, m) for y, m, _, _ in docs] == [(2027, 1)]


def test_manual_file_rows():
    from pathlib import Path
    manual = rules.read_manual_file(Path(__file__).resolve().parent.parent / "manual" / "manual.csv")
    sy = manual["shinyoko"]
    r = rules.manual_day(sy[dt.date(2027, 1, 17)], "u", "公式PDFから管理者が入力")
    assert sess(r) == [("main", "10:15", "16:00")] and r.resurfacing == ["12:00", "14:00"]
    assert rules.manual_day(sy[dt.date(2027, 1, 1)], "u").status == CLOSED
    k = rules.kirifuri(dt.date(2027, 1, 1), dt.date(2027, 1, 31), "u", manual)
    assert k[dt.date(2027, 1, 9)].status == CLOSED
    assert sess(k[dt.date(2027, 1, 12)]) == [("main", "10:00", "13:00")]
    assert k[dt.date(2027, 1, 18)].basis == CONFIRMED
