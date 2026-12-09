"""Roadmap-Abgleich bei Updates: neue Standardpunkte ergänzen, unveränderte nachziehen, Nutzeränderungen/-löschungen behalten."""
import server  # noqa: F401
import routes

D = routes.DEFAULT_ROADMAP
SHIPPED = {d["id"]: d for d in D}


def test_legacy_store_gets_missing_items_and_done_progress() -> None:
    planned = {**D[0], "status": "planned", "title": "alt"}
    custom = {"id": "eigen-1", "title": "Eigener Punkt", "status": "wip", "date": "Zukunft"}
    merged = routes.merge_roadmap([planned, custom], None)
    ids = [i["id"] for i in merged]
    assert ids[:2] == [D[0]["id"], "eigen-1"] and set(SHIPPED) <= set(ids)
    assert merged[0] == D[0]
    assert merged[1] == custom


def test_user_edits_and_deletions_survive_updates() -> None:
    edited = {**D[0], "title": "Von mir umbenannt"}
    stored = [edited] + [d for d in D[2:]]
    merged = routes.merge_roadmap(stored, SHIPPED)
    assert merged[0]["title"] == "Von mir umbenannt"
    assert D[1]["id"] not in [i["id"] for i in merged]


def test_unchanged_items_follow_new_default_and_new_ids_are_added() -> None:
    old_version = {**D[0], "title": "Alter Standardtext", "status": "planned"}
    shipped_before = {**{k: v for k, v in SHIPPED.items() if k != D[-1]["id"]}, D[0]["id"]: old_version}
    stored = [old_version] + [d for d in D[1:-1]]
    merged = routes.merge_roadmap(stored, shipped_before)
    assert merged[0] == D[0]
    assert merged[-1] == D[-1]


def test_current_store_is_unchanged() -> None:
    assert routes.merge_roadmap(list(D), SHIPPED) == D


def test_legacy_store_adopts_known_old_default_versions() -> None:
    old = dict(routes.LEGACY_DEFAULTS["alarm-push"])
    edited = {**routes.LEGACY_DEFAULTS["smartshunt-protocol-export"], "title": "Meine Notiz"}
    merged = {i["id"]: i for i in routes.merge_roadmap([old, edited], None)}
    assert merged["alarm-push"] == SHIPPED["alarm-push"]
    assert merged["smartshunt-protocol-export"]["title"] == "Meine Notiz"
