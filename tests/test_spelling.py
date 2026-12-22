"""The Writing spell checker: as strong as the real CELPIP one, no stronger and no weaker."""

from helpers import local_client

from app.main import app
from app.services import spelling

client = local_client(app)


def flagged(text):
    return [m["word"] for m in spelling.check(text)]


def test_flags_misspelled_words():
    assert flagged("I recieve teh email from my freind yesterday.") == ["recieve", "teh", "freind"]
    assert flagged("Definately, I dont agree.") == ["Definately", "dont"]


def test_accepts_american_canadian_and_british_spelling():
    text = ("My neighbour's favourite colour is grey; my neighbor's favorite color is gray. The centre and the center "
            "organise and organize programmes and programs. We travelled and traveled to the theatre and theater.")
    assert flagged(text) == []


def test_no_grammar_capital_or_real_word_checks():
    # The real test checks spelling only: these are mistakes, but not the spell checker's to find.
    assert flagged("Their is alot of people. i would like to except you're invitation to toronto in canada.") == ["alot"]
    assert flagged("He go to school yesterday , and she are happy") == []


def test_leaves_alone_what_isnt_a_word():
    text = ("See www.example.com or write to info@celpip.ca. The TTC and CELPIP test on the 2nd at 3pm, room A4, "
            "e.g. now. It's John's dog; can’t you see? The students' books. Well-known 21st-century ideas.")
    assert flagged(text) == []
    assert flagged("Thanks,\nwww.mysite.com\ncontact@mysite.ca") == []


def test_positions_are_the_browsers():
    # The browser counts an emoji as two characters; the positions must match its count.
    text = "Hi 😀 recieve"
    [m] = spelling.check(text)
    assert m == {"start": 6, "end": 13, "word": "recieve"}
    assert spelling.check("recieve") == [{"start": 0, "end": 7, "word": "recieve"}]


def test_suggestions():
    assert spelling.suggest("recieve")[0] == "receive"
    assert spelling.suggest("definately")[0] == "definitely"
    assert spelling.suggest("acommodate")[0] == "accommodate"
    assert spelling.suggest("dont")[0] == "don't"
    assert spelling.suggest("alot")[0] == "a lot"
    assert "which" in spelling.suggest("wich")
    assert spelling.suggest("Becuase")[0] == "Because"  # keeps the writer's capital
    assert spelling.suggest("torronto")[0] == "Toronto"  # a name keeps its own
    for word in ("recieve", "wich", "teh", "suprise", "happend"):
        assert 1 <= len(spelling.suggest(word)) <= spelling.MAX_SUGGESTIONS


def test_no_suggestions_for_correct_or_odd_words():
    assert spelling.suggest("receive") == []
    assert spelling.suggest("colour") == []
    assert spelling.suggest("12345") == []
    assert spelling.suggest("x" * 60) == []


def test_never_suggests_taboo_words():
    sizes = spelling._load()[0]
    taboo = {w for w, size in sizes.items() if size == 0}
    assert taboo
    for word in ("shiit", "fuk", "dammit"):
        assert not taboo & {s.lower() for s in spelling.suggest(word)}


def test_api():
    r = client.post("/api/spelling/check", json={"text": "I recieve it."})
    assert r.status_code == 200
    assert r.json() == {"misspelled": [{"start": 2, "end": 9, "word": "recieve"}]}
    r = client.get("/api/spelling/suggest", params={"word": "recieve"})
    assert r.json()["suggestions"][0] == "receive"
    assert client.post("/api/spelling/check", json={"text": "a" * 20_001}).status_code == 422


def test_writing_page_uses_only_this_checker():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "static" / "js" / "views" / "writing.js").read_text()
    for attr in ("spellcheck: 'false'", "autocorrect: 'off'", "autocapitalize: 'off'", "writingsuggestions: 'false'",
                 "'data-gramm': 'false'", "'data-lt-active': 'false'", "spellChecked(textarea)"):
        assert attr in js
