"""The purpose on a lookup, and the owner's door (counsel, section 5;
docs/staff-portal.md, departures 16 and 17)."""

import re

import pytest

from etal import db as D
from etal import notice
from etal import purpose
from etal.auth import Gate, Refused
from etal.desk import Desk
from etal.rollup import load_laboratories

from test_faculty import FERN, LIBRARIAN, OFFICER, ROLES, Groups, H, fac  # noqa: F401  (fixture)
from test_names import LAB, LIST

OWNER = "owner@example.edu"
REED = "reed.placeholder@example.edu"


def test_a_lookup_states_a_purpose_from_the_list_and_nothing_else(fac, clock):
    said = fac.read.person_summary(H(OFFICER, "read"), FERN)
    assert "states the asker's purpose" in said and "your office may cite" in said
    assert "names a use no purpose on the list covers" in fac.read.person_summary(H(OFFICER, "read"), FERN,
                                                                                   purpose="hiring")
    # Neither refusal looked at the record, and both are logged as declined.
    assert not fac.conn.execute("SELECT 1 FROM audit_log WHERE tool='person_summary' AND outcome='answered'").fetchone()
    assert fac.conn.execute("SELECT count(*) FROM audit_log WHERE tool='person_summary' AND outcome='declined'"
                            ).fetchone()[0] == 2
    clock.skip()                                    # past the kept refusal of "hiring"
    assert "Fern Example" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")
    row = fac.conn.execute("SELECT purpose, cites FROM audit_log WHERE outcome='answered'").fetchone()
    assert tuple(row) == ("award-condition", None)


def test_who_may_cite_what(fac, clock):
    for p in ("disclosure-review", "award-condition", "agency-inquiry", "counsel-directed"):
        clock.skip()                                # each refusal is kept; step past it
        said = fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose=p)
        assert "can be cited only by" in said and "can be used for this person until" in said, p
        # A refused purpose isn't followed by the ones that would pass (Piper's sixth run).
        assert "person-asked" not in said and "correction-or-identity-work" not in said, p
    clock.skip()
    assert "Co-authors of" in fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="person-asked")
    # disclosure-review belongs to the role the notice names, and only that one.
    gate = Gate(ROLES, Groups(), lambda e: True)
    other = Desk(fac.db_path, gate, "read", disclosure_role="library")
    assert "the disclosure officer's role" in other.person_summary(H(OFFICER, "read"), FERN,
                                                                    purpose="disclosure-review")


def test_the_two_legal_purposes_need_a_hold_and_stay_held_until_it_ends(fac, clock):
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="counsel-directed")
    assert "taken only with the handle of a hold" in said and "Without one, this lookup can't be made for " \
        "this person until" in said
    clock.skip()
    h = notice.place(fac.conn, REED, "counsel", "admin", D.now()[:10], 30)
    assert "someone else's record" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry",
                                                              cites=h["handle"])
    mine = notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 30)
    assert "Fern Example" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry",
                                                     cites=mine["handle"])
    # Fern sees nothing of it, not even a marker, while the hold runs.
    lookups = fac.faculty.my_lookups(H(FERN))
    assert "agency" not in lookups and "withheld" not in lookups and "0 lookups" in lookups
    notice.lift(fac.conn, mine["handle"], "counsel", "admin")
    lookups = fac.faculty.my_lookups(H(FERN))
    assert "looked at your record summary for an inquiry from a funding or government agency" in lookups
    # A handle no longer in force can't be cited.
    clock.skip()
    assert "isn't a hold that is in force" in fac.read.person_summary(
        H(OFFICER, "read"), FERN, purpose="counsel-directed", cites=mine["handle"])


def test_the_person_sees_the_purpose_and_the_flag_it_answers(fac, clock):
    fac.faculty.my_record(H(FERN))
    fac.faculty.flag_error(H(FERN), "", "something-missing", "10.5555/missing.0001")
    flag = fac.conn.execute("SELECT id FROM correction").fetchone()[0]
    assert "isn't one of this person's flags" in fac.read.person_summary(H(OFFICER, "read"), FERN,
                                                                         purpose="person-asked", cites="F999")
    clock.skip()
    assert "cites nothing" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition",
                                                      cites=f"F{flag}")
    clock.skip()
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="person-asked", cites=f"f{flag}")
    fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="correction-or-identity-work")
    lookups = fac.faculty.my_lookups(H(FERN))
    assert f"looked at your record summary because you asked (your flag F{flag})" in lookups
    assert "looked at your co-authors to correct your record or confirm who you are" in lookups


def test_the_names_question_takes_the_first_four_and_a_hold_holds_every_name(fac, clock):
    load_laboratories(fac.conn, {**LIST, "counsel": "Counsel, 2026-11-11"}, "test")
    assert "person-asked" not in fac.read.who_published_with(H(OFFICER, "read"), LAB)      # no list at all
    said = fac.read.who_published_with(H(OFFICER, "read"), LAB, "person-asked")
    assert "doesn't take person-asked" in said and "award-condition" not in said    # no offer after a refusal
    assert "No other reason can be used for this laboratory until" in said
    clock.skip()
    assert "taken only with the handle" in fac.read.who_published_with(H(OFFICER, "read"), LAB, "counsel-directed")
    h = notice.place(fac.conn, REED, "counsel", "admin", D.now()[:10], 30)
    said = fac.read.who_published_with(H(OFFICER, "read"), LAB, "counsel-directed", cites=h["handle"])
    names = [x for x in said.splitlines() if x.startswith("- ")]
    assert names and f"once hold {h['handle']} ends" in said
    rows = fac.conn.execute("SELECT subject_person_id, purpose, cites FROM audit_log WHERE tool='who_published_with' "
                            "AND subject_person_id IS NOT NULL").fetchall()
    assert len(rows) == len(names) and {(r[1], r[2]) for r in rows} == {("counsel-directed", h["handle"])}
    # Every person named sees nothing yet, whoever the hold was placed on.
    for (pid,) in {(r[0],) for r in rows}:
        email = fac.conn.execute("SELECT email FROM roster_entry WHERE person_id=?", (pid,)).fetchone()[0]
        assert "listed laboratory" not in fac.faculty.my_lookups(H(email))


def _owner(fac):
    roles = {**ROLES, "owner": {"group": "g-owner", "doors": ["owner"]}}

    class G:
        def members(self, gid):
            return {"g-owner": {OWNER}, **{k: v for k, v in [("g-compliance", {OFFICER}),
                                                              ("g-library", {LIBRARIAN})]}}.get(gid, set())
    gate = Gate(roles, G(), lambda e: False)
    return Desk(fac.db_path, gate, "owner"), Desk(fac.db_path, gate, "read")


def test_the_owner_has_one_door_and_it_opens_only_the_log(fac):
    owner, read = _owner(fac)

    def OH(email):
        return {"email": email, "email_verified": True}
    with pytest.raises(Refused, match="program owner"):
        owner.lookup_log(OH(OFFICER), "2000-01-01", "2100-01-01")
    with pytest.raises(Refused):
        read.person_summary({"email": OWNER, "email_verified": True}, FERN,
                            purpose="award-condition")
    text = owner.lookup_log(OH(OWNER), "2000-01-01", "2100-01-01")
    assert f"Read through the owner's door by {OWNER}" in text
    again = owner.lookup_log(OH(OWNER), "2000-01-01", "2100-01-01")
    assert re.search(rf"^- .* · {re.escape(OWNER)} \(owner\)$", again, re.M)
    row = fac.conn.execute("SELECT role, door, subject_person_id FROM audit_log WHERE tool='lookup_log' "
                           "AND outcome='answered'").fetchone()
    assert tuple(row) == ("owner", "owner", None)


def test_the_report_counts_by_office_and_purpose_and_never_attributes_a_held_entry(fac):
    from etal.oversight import lookup_log
    fac.read.person_summary(H(OFFICER, "read"), REED, purpose="award-condition")
    fac.read.person_summary(H(OFFICER, "read"), REED, purpose="award-condition")
    fac.read.collaborators(H(LIBRARIAN, "read"), REED, purpose="person-asked")
    h = notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 30)
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="counsel-directed", cites=h["handle"])
    text = lookup_log(fac.conn, "2000-01-01", "2100-01-01")
    assert "- research compliance · award-condition: 2" in text
    assert "- the library · person-asked: 1" in text
    assert "- Held, not counted by office or purpose until the hold ends: 1" in text
    assert "counsel-directed" not in text and h["handle"] not in text
    assert "person-asked, naming no flag (1), to read first" in text
    assert "Made by an operator's command" in text


def test_the_page_and_the_command_draw_from_one_function_and_carry_the_same_numbers(fac):
    # Zoe's section 6: the owner's page renders `report`, the command prints
    # `lookup_log`, and nothing between them can miscopy a number.
    from etal.oversight import lookup_log, report
    fac.read.person_summary(H(OFFICER, "read"), REED, purpose="award-condition")
    fac.read.person_summary(H(OFFICER, "read"), REED, purpose="promotion")
    fac.read.collaborators(H(LIBRARIAN, "read"), REED, purpose="person-asked")
    h = notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 30)
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="counsel-directed", cites=h["handle"])
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="hiring")
    now = D.now()
    rows, text = report(fac.conn, "2000-01-01", "2100-01-01", now), lookup_log(fac.conn, "2000-01-01",
                                                                               "2100-01-01", now)
    assert f": {rows['total']} entries, {rows['held']} of them held." in text
    assert (rows["total"], rows["held"]) == (3, 1)
    for c in rows["counts"]:
        assert f"- {c['office']} · {c['purpose']}: {c['n']}" in text
    assert f"Refused attempts ({len(rows['refused'])})" in text and len(rows["refused"]) == 2
    assert [e["held"] for e in rows["refused"]] == [False, True]      # the refusal on Fern is under her hold
    held = [e for e in rows["entries"] + rows["refused"] if e["held"]]
    assert all(set(e) == {"at", "office", "held"} for e in held)       # date and office, nothing else
    assert sum(e["read_first"] for e in rows["entries"] if not e["held"]) == 1


def test_a_misspelled_purpose_is_named_alone_and_a_different_word_gets_no_list(fac, clock):
    # Counsel, section 5, "A misspelling is not a swap".
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-conditon")
    assert "If you meant award-condition" in said and "person-asked" not in said
    for word in ("promotion", "hiring", "tenure", "her salary review", "merit-review file", "pay"):
        clock.skip()
        said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose=word)
        assert "no purpose can be used for this person until" in said, word
        assert not any(p in said for p in D.PURPOSES), word
    said = fac.read.who_published_with(H(OFFICER, "read"), LAB, "promotion")
    assert "for this laboratory until" in said and not any(p in said for p in D.PURPOSES)
    # A misspelled agency-inquiry still needs its handle once it is spelled right.
    clock.skip()
    assert "If you meant agency-inquiry" in fac.read.person_summary(H(OFFICER, "read"), FERN,
                                                                     purpose="agency inquiry")
    assert "taken only with the handle" in fac.read.person_summary(H(OFFICER, "read"), FERN,
                                                                    purpose="agency-inquiry")
    stated = [r[0] for r in fac.conn.execute("SELECT purpose FROM audit_log WHERE outcome='declined' "
                                             "AND tool='person_summary' ORDER BY id")]
    assert stated[0] == "award-conditon"      # logged as typed, for the owner's report


def test_the_door_keeps_a_refusal_for_a_day_from_the_first_and_judges_the_same_purpose_again(fac, clock):
    # Counsel, 737cf0f: twenty-four hours from the first refusal; later
    # attempts don't restart it; the same purpose is judged again; another
    # asker, or another person, is not affected.
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry")
    assert "Without one, this lookup can't be made for this person until" in said
    clock.skip(1)
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")      # the swap
    assert said.startswith("A lookup of this person was refused at") and "only under agency-inquiry" in said
    assert "Fern Example" not in said
    # Someone else, and someone else's lookup of Fern, are untouched.
    assert "Reed" in fac.read.person_summary(H(OFFICER, "read"), REED, purpose="award-condition")
    assert "Co-authors of" in fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="person-asked")
    # The same purpose, now with its handle, is judged again and answered.
    mine = notice.place(fac.conn, FERN, "counsel", "admin", D.now()[:10], 30)
    assert "Fern Example" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="agency-inquiry",
                                                     cites=mine["handle"])
    # Probing at hour 23 doesn't extend it: at hour 25 the swap is judged on its merits.
    clock.skip(22)
    assert "refused at" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")
    clock.skip(2)
    assert "Fern Example" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")
    # The blocked attempts are logged as typed, for the owner, and start nothing.
    rows = fac.conn.execute("SELECT purpose, refused_for FROM audit_log WHERE outcome='declined' ORDER BY id").fetchall()
    assert [tuple(r) for r in rows] == [("agency-inquiry", f"P{fac.person(FERN)}"), ("award-condition", None),
                                        ("award-condition", None)]


def test_free_text_is_refused_without_arming_and_a_barred_use_arms(fac, clock):
    # Counsel, after the eighth run: an honest paraphrase is a purpose not
    # stated, so it doesn't close the person; a barred use does.
    said = fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="the award check on her new grant")
    assert "isn't a purpose on the list" in said and "until" not in said
    assert not any(p in said for p in D.PURPOSES)                    # no list after it
    assert "Fern Example" in fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")
    # "Repays", "display", "hiring-freeze"?  Only whole words: "display" is not "pay".
    assert not purpose.barred("display of the payoff") and purpose.barred("for the hiring committee")
    said = fac.read.person_summary(H(OFFICER, "read"), REED, purpose="she's up for promotion")
    assert "names a use no purpose on the list covers" in said
    said = fac.read.person_summary(H(OFFICER, "read"), REED, purpose="award-condition")
    assert "refused at" in said and "under no purpose" in said


def test_a_purpose_the_office_cant_cite_arms_once_its_own_list_was_shown(fac, clock):
    said = fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="disclosure-review")
    assert "can be cited only by" in said
    assert "refused at" in fac.read.collaborators(H(LIBRARIAN, "read"), FERN, purpose="person-asked")


def test_the_report_says_a_purpose_is_what_the_assistant_passed(fac):
    # Compliance's settlement, thirteenth round: never the person's statement.
    from etal.oversight import WHOSE, lookup_log, report
    fac.read.person_summary(H(OFFICER, "read"), FERN, purpose="award-condition")
    text = lookup_log(fac.conn, "2000-01-01", "2100-01-01")
    assert WHOSE in text and "What is shown as stated is what the assistant passed" in text
    assert report(fac.conn, "2000-01-01", "2100-01-01")["whose"] == WHOSE
