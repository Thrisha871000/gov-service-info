def test_home_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Seva Info" in response.text


def test_api_still_works_next_to_the_page(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"


def test_script_file_is_served(client):
    response = client.get("/js/app.js")
    assert response.status_code == 200
    assert "loadServices" in response.text


def test_status_labels_file_is_served(client):
    response = client.get("/js/status.js")
    assert response.status_code == 200
    assert "confirmed_operating" in response.text


def test_service_page_is_served(client):
    response = client.get("/service.html")
    assert response.status_code == 200
    assert "Seva Info" in response.text


def test_service_script_calls_the_api(client):
    response = client.get("/js/service.js")
    assert response.status_code == 200
    assert "/api/v1/services/" in response.text


def test_service_script_loads_the_document_list(client):
    response = client.get("/js/service.js")
    assert "/documents" in response.text


def test_notices_script_is_served_and_safe(client):
    text = client.get("/js/notices.js").text
    assert "innerHTML" not in text
    assert "closure" in text


def test_pages_show_notices(client):
    assert 'id="notices"' in client.get("/").text
    assert 'id="notices"' in client.get("/service.html").text
    assert "/api/v1/notices" in client.get("/js/app.js").text
    assert "/notices" in client.get("/js/service.js").text
