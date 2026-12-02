from datetime import date

from app.models import ServiceDocument


def add_documents(db, service):
    db.add_all(
        [
            ServiceDocument(
                service_id=service.id,
                name_en="Passport-size photograph",
                is_required=False,
                sort_order=2,
                reviewed_on=date(2026, 12, 1),
            ),
            ServiceDocument(
                service_id=service.id,
                name_en="Identity proof",
                sort_order=1,
                reviewed_on=date(2026, 11, 20),
            ),
            ServiceDocument(
                service_id=service.id,
                name_en="Old item",
                sort_order=3,
                is_active=False,
                reviewed_on=date(2026, 10, 1),
            ),
        ]
    )
    db.commit()


def test_documents_are_in_order_and_inactive_ones_are_hidden(client, data, db):
    add_documents(db, data["income"])
    response = client.get(f"/api/v1/services/{data['income'].id}/documents")
    assert response.status_code == 200
    names = [item["name_en"] for item in response.json()["documents"]]
    assert names == ["Identity proof", "Passport-size photograph"]


def test_reviewed_on_is_the_oldest_date_among_active_items(client, data, db):
    add_documents(db, data["income"])
    body = client.get(f"/api/v1/services/{data['income'].id}/documents").json()
    assert body["reviewed_on"] == "2026-11-20"


def test_required_flag_is_returned(client, data, db):
    add_documents(db, data["income"])
    body = client.get(f"/api/v1/services/{data['income'].id}/documents").json()
    flags = {item["name_en"]: item["is_required"] for item in body["documents"]}
    assert flags == {"Identity proof": True, "Passport-size photograph": False}


def test_unreviewed_item_clears_reviewed_on(client, data, db):
    db.add(ServiceDocument(service_id=data["income"].id, name_en="Unchecked item"))
    db.commit()
    body = client.get(f"/api/v1/services/{data['income'].id}/documents").json()
    assert body["reviewed_on"] is None


def test_service_without_documents_returns_an_empty_list(client, data):
    body = client.get(f"/api/v1/services/{data['caste'].id}/documents").json()
    assert body["documents"] == []
    assert body["reviewed_on"] is None


def test_documents_of_unknown_service_is_404(client, data):
    assert client.get("/api/v1/services/9999/documents").status_code == 404


def test_documents_of_inactive_service_is_404(client, data):
    assert client.get(f"/api/v1/services/{data['hidden'].id}/documents").status_code == 404
