def test_login_page_is_served_and_hidden_from_search_engines(client):
    response = client.get("/staff/login.html")
    assert response.status_code == 200
    assert "noindex" in response.text
    assert 'type="password"' in response.text


def test_change_password_page_is_served_and_hidden_from_search_engines(client):
    response = client.get("/staff/password.html")
    assert response.status_code == 200
    assert "noindex" in response.text
    assert 'autocomplete="new-password"' in response.text


def test_dashboard_page_is_served_and_hidden_from_search_engines(client):
    response = client.get("/staff/dashboard.html")
    assert response.status_code == 200
    assert "noindex" in response.text


def test_staff_scripts_are_served(client):
    for name in ("staff-api", "staff-login", "staff-password", "staff-dashboard"):
        response = client.get(f"/js/{name}.js")
        assert response.status_code == 200, name


def test_dashboard_page_has_the_service_list(client):
    response = client.get("/staff/dashboard.html")
    assert 'id="services"' in response.text


def test_dashboard_script_uses_the_staff_endpoints(client):
    text = client.get("/js/staff-dashboard.js").text
    assert "/api/v1/staff/services" in text
    assert "/confirm" in text
    assert "/resolve" in text
    assert "/interruptions" in text


def test_no_script_writes_html_from_data(client):
    names = (
        "app",
        "service",
        "status",
        "staff-api",
        "staff-login",
        "staff-password",
        "staff-dashboard",
    )
    for name in names:
        assert "innerHTML" not in client.get(f"/js/{name}.js").text, name
