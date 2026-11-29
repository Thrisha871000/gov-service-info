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
