"""The department crawl: navigation choice, cancellation, and what it reports."""
from __future__ import annotations

from dsml.portal.departments import crawl_departments


class FakePage:
    """Stands in for a Playwright Page. Records where it was told to go."""

    def __init__(self, departments, raise_on=()):
        self.departments = departments
        self.raise_on = set(raise_on)
        self.visited: list[str] = []
        self.url = ""
        self._current = ""

    def goto(self, url, **kw):
        self.visited.append(url)
        self._current = url.rsplit("/", 2)[-2] if "/edit" in url else ""
        self.url = url

    def wait_for_load_state(self, *a, **kw):
        pass

    def wait_for_timeout(self, *a, **kw):
        pass

    def evaluate(self, script):
        if self._current in self.raise_on:
            raise RuntimeError("selector blew up")
        return self.departments.get(self._current)

    def close(self):
        pass


class FakeBrowser:
    base = "https://portal.example"

    def __init__(self, page):
        self._page = page

    def new_page(self):
        return self._page


def test_a_known_id_navigates_straight_to_the_edit_page():
    page = FakePage({"77": "Development"})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "77")])
    assert page.visited == ["https://portal.example/admin/users/77/edit"]
    assert found == {"a.person": ("Development", "77")}
    assert unread == ()


def test_several_members_are_each_visited_once():
    page = FakePage({"1": "SQA", "2": "Development"})
    found, _ = crawl_departments(FakeBrowser(page),
                                 [("a.person", "1"), ("b.person", "2")])
    assert len(page.visited) == 2
    assert found["b.person"] == ("Development", "2")


def test_a_blank_department_is_recorded_as_blank_not_missing():
    """Blank means the portal field is empty. core.merge needs to tell that
    apart from 'never read', because only the second one is a failure."""
    page = FakePage({"77": ""})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "77")])
    assert found == {"a.person": ("", "77")}
    assert unread == ()


def test_a_member_whose_page_raises_is_reported_unread_and_the_crawl_continues():
    page = FakePage({"1": "SQA", "2": "Development"}, raise_on={"1"})
    found, unread = crawl_departments(FakeBrowser(page),
                                      [("a.person", "1"), ("b.person", "2")])
    assert unread == ("a.person",)
    assert found == {"b.person": ("Development", "2")}


def test_a_member_with_no_known_id_is_reported_unread_not_guessed():
    page = FakePage({})
    found, unread = crawl_departments(FakeBrowser(page), [("a.person", "")])
    assert found == {}
    assert unread == ("a.person",)
    assert page.visited == []


def test_cancelling_stops_the_crawl_and_keeps_what_was_read():
    page = FakePage({"1": "SQA", "2": "Development"})
    calls = {"n": 0}

    def should_cancel():
        calls["n"] += 1
        return calls["n"] > 1

    found, unread = crawl_departments(FakeBrowser(page),
                                      [("a.person", "1"), ("b.person", "2")],
                                      should_cancel=should_cancel)
    assert found == {"a.person": ("SQA", "1")}
    assert unread == ("b.person",)


def test_progress_is_reported_with_a_count_and_never_the_department():
    """Progress lines reach logs and screenshots. A department is staff data."""
    page = FakePage({"77": "Development"})
    seen = []
    crawl_departments(FakeBrowser(page), [("a.person", "77")],
                      progress=lambda done, total, name: seen.append(
                          (done, total, name)))
    assert seen == [(1, 1, "a.person")]
