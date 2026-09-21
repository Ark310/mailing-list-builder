"""Which members a department crawl targets, and how ids get read back."""
from __future__ import annotations

from dsml.core.model import Member
from dsml.portal.operations import crawl_via_list, id_from_url, targets_for


def member(username, dept="", user_id=""):
    return Member(username=username, display_name=username, email="",
                  department=dept, user_id=user_id)


ROSTER = [
    member("has.dept", dept="SQA", user_id="1"),
    member("no.dept", dept="", user_id="2"),
    member("no.dept.no.id", dept="", user_id=""),
]


# --- targeting ---------------------------------------------------------------

def test_the_default_crawl_targets_only_members_without_a_department():
    assert [m.username for m in targets_for(ROSTER, recheck_all=False)] == [
        "no.dept", "no.dept.no.id"]


def test_recheck_all_targets_everybody():
    assert len(targets_for(ROSTER, recheck_all=True)) == 3


def test_targets_are_ordered_by_username_so_progress_is_predictable():
    roster = [member("zoe"), member("adam"), member("Bea")]
    assert [m.username for m in targets_for(roster, recheck_all=True)] == [
        "adam", "Bea", "zoe"]


def test_an_empty_roster_targets_nobody():
    assert targets_for([], recheck_all=True) == []


# --- reading the id back out of the URL --------------------------------------

def test_the_id_is_read_from_the_edit_url():
    assert id_from_url("https://host/admin/users/1234/edit") == "1234"


def test_a_trailing_slash_and_query_do_not_confuse_it():
    assert id_from_url("https://host/admin/users/1234/edit/?x=1") == "1234"


def test_a_longer_id_is_returned_whole_rather_than_truncated():
    """Parsed, not length-matched: a portal that widens its ids must not
    start silently returning blanks, which would make every crawl re-pay the
    expensive list walk forever."""
    assert id_from_url("https://host/admin/users/a1b2c3d4-e5f6/edit") == "a1b2c3d4-e5f6"


def test_a_url_that_is_not_an_edit_page_yields_nothing():
    assert id_from_url("https://host/admin/users") == ""
    assert id_from_url("https://host/dashboard/dynamic") == ""


# --- the expensive path ------------------------------------------------------

class FakeRow:
    def __init__(self, cells, page):
        self._cells = cells
        self._page = page

    def query_selector_all(self, sel):
        return [FakeCell(c) for c in self._cells]

    def query_selector(self, sel):
        assert sel == 'button[title="Edit User"]', sel
        return FakeButton(self._cells[0], self._page)


class FakeCell:
    def __init__(self, text):
        self._text = text

    def inner_text(self):
        return self._text


class FakeButton:
    def __init__(self, username, page):
        self._username = username
        self._page = page

    def click(self):
        self._page.open_edit(self._username)


class FakeListPage:
    """A one-page user list that can be navigated into an edit page."""

    HEADERS = ["Username", "Name", "Organization", "Email", "Active"]

    def __init__(self, rows, departments):
        self.rows = rows                  # (username, org)
        self.departments = departments    # username -> (department, id)
        self.url = ""
        self._editing = None
        self.list_loads = 0

    # navigation
    def goto(self, url, **kw):
        self.url = url
        self._editing = None
        self.list_loads += 1

    def open_edit(self, username):
        department, user_id = self.departments[username]
        self._editing = department
        self.url = f"https://portal.example/admin/users/{user_id}/edit"

    def wait_for_selector(self, *a, **kw):
        pass

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_timeout(self, *a, **kw):
        pass

    def query_selector(self, sel):
        if sel == "select":
            return None
        if sel == 'button[title="Next"]':
            return None
        return None

    def select_option(self, *a, **kw):
        pass

    def eval_on_selector_all(self, sel, script):
        return self.HEADERS

    def query_selector_all(self, sel):
        if self._editing is not None:
            return []
        return [FakeRow([u, u.title(), org, "", "Active"], self) for u, org in self.rows]

    def evaluate(self, script):
        return self._editing

    def close(self):
        pass


class FakeBrowser:
    base = "https://portal.example"

    def __init__(self, page):
        self._page = page

    def new_page(self):
        return self._page


def test_the_list_walk_captures_both_department_and_id():
    page = FakeListPage([("a.person", "Contoso")],
                        {"a.person": ("Development", "1234")})
    found, unread = crawl_via_list(FakeBrowser(page), ["a.person"])
    assert found == {"a.person": ("Development", "1234")}
    assert unread == ()


def test_the_list_is_reloaded_for_each_member_because_back_resets_it():
    page = FakeListPage([("a.person", "Contoso"), ("b.person", "Contoso")],
                        {"a.person": ("SQA", "1"), "b.person": ("Development", "2")})
    crawl_via_list(FakeBrowser(page), ["a.person", "b.person"])
    assert page.list_loads == 2


def test_a_member_from_another_organisation_is_never_clicked():
    """The table holds ~190 other companies' staff. Opening one of their edit
    pages is not ours to do."""
    page = FakeListPage([("outsider", "Redbanx")], {"outsider": ("X", "9")})
    found, unread = crawl_via_list(FakeBrowser(page), ["outsider"])
    assert found == {}
    assert unread == ("outsider",)


def test_a_member_not_on_the_list_is_reported_unread():
    page = FakeListPage([("a.person", "Contoso")], {"a.person": ("SQA", "1")})
    found, unread = crawl_via_list(FakeBrowser(page), ["ghost"])
    assert found == {}
    assert unread == ("ghost",)


def test_cancelling_the_list_walk_keeps_what_was_read():
    page = FakeListPage([("a.person", "Contoso"), ("b.person", "Contoso")],
                        {"a.person": ("SQA", "1"), "b.person": ("Development", "2")})
    calls = {"n": 0}

    def should_cancel():
        calls["n"] += 1
        return calls["n"] > 1

    found, unread = crawl_via_list(FakeBrowser(page), ["a.person", "b.person"],
                                   should_cancel=should_cancel)
    assert found == {"a.person": ("SQA", "1")}
    assert unread == ("b.person",)


def test_progress_counts_across_both_phases_as_one_number():
    page = FakeListPage([("a.person", "Contoso")], {"a.person": ("SQA", "1")})
    seen = []
    crawl_via_list(FakeBrowser(page), ["a.person"],
                   progress=lambda d, t, n: seen.append((d, t, n)),
                   done_offset=40, grand_total=76)
    assert seen == [(41, 76, "a.person")]
