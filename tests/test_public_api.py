from datetime import timedelta

from app.models import ServiceConfirmation, ServiceInterruption

# In December 2026: day 1 is a Tuesday, day 6 is a Sunday.


def test_list_returns_only_active_services(client, data, set_time):
    set_time(1, 11)
    response = client.get("/api/v1/services")
    assert response.status_code == 200
    names = [item["name_en"] for item in response.json()]
    assert names == ["Income certificate", "Caste certificate"]


def test_everything_is_closed_on_sunday(client, data, set_time):
    set_time(6, 11)
    statuses = {item["status"] for item in client.get("/api/v1/services").json()}
    assert statuses == {"closed"}


def test_search_ignores_capital_letters(client, data, set_time):
    set_time(1, 11)
    response = client.get("/api/v1/services", params={"q": "INCOME"})
    assert [item["name_en"] for item in response.json()] == ["Income certificate"]


def test_search_treats_percent_sign_as_plain_text(client, data, set_time):
    set_time(1, 11)
    response = client.get("/api/v1/services", params={"q": "%"})
    assert response.json() == []


def test_search_text_that_is_too_long_is_rejected(client, data, set_time):
    set_time(1, 11)
    response = client.get("/api/v1/services", params={"q": "x" * 101})
    assert response.status_code == 422


def test_recent_confirmation_shows_confirmed_operating(client, data, db, set_time):
    now = set_time(1, 11)
    confirmed = now - timedelta(minutes=30)
    db.add(ServiceConfirmation(service_id=data["income"].id, confirmed_at=confirmed))
    db.commit()
    items = {i["name_en"]: i["status"] for i in client.get("/api/v1/services").json()}
    assert items["Income certificate"] == "confirmed_operating"
    assert items["Caste certificate"] == "not_recently_confirmed"


def test_open_interruption_shows_unavailable(client, data, db, set_time):
    now = set_time(1, 11)
    db.add(
        ServiceInterruption(
            service_id=data["caste"].id, reason="server_down", started_at=now - timedelta(hours=1)
        )
    )
    db.commit()
    items = {i["name_en"]: i["status"] for i in client.get("/api/v1/services").json()}
    assert items["Caste certificate"] == "unavailable"


def test_detail_returns_full_service(client, data, set_time):
    set_time(1, 11)
    response = client.get(f"/api/v1/services/{data['income'].id}")
    body = response.json()
    assert response.status_code == 200
    assert body["name_en"] == "Income certificate"
    assert body["department"]["name_en"] == "Revenue"
    assert body["status"] == "not_recently_confirmed"
    assert body["last_confirmed_at"] is None
    assert body["checked_at"].endswith("Z")


def test_detail_shows_last_confirmed_time_in_utc(client, data, db, set_time):
    now = set_time(1, 11)
    confirmed = now - timedelta(minutes=30)
    db.add(ServiceConfirmation(service_id=data["income"].id, confirmed_at=confirmed))
    db.commit()
    body = client.get(f"/api/v1/services/{data['income'].id}").json()
    assert body["last_confirmed_at"].endswith("Z")


def test_detail_of_unknown_service_is_404(client, data, set_time):
    set_time(1, 11)
    assert client.get("/api/v1/services/9999").status_code == 404


def test_detail_of_inactive_service_is_404(client, data, set_time):
    set_time(1, 11)
    assert client.get(f"/api/v1/services/{data['hidden'].id}").status_code == 404
