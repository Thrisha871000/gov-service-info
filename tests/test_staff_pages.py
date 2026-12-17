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


def test_admin_page_is_served_and_hidden_from_search_engines(client):
    response = client.get("/staff/admin.html")
    assert response.status_code == 200
    assert "noindex" in response.text
    assert 'id="create-form"' in response.text
    assert 'id="temp-box"' in response.text


def test_admin_script_uses_the_admin_endpoints(client):
    text = client.get("/js/staff-admin.js").text
    assert "/api/v1/admin/staff" in text
    assert "/api/v1/admin/departments" in text
    assert "/deactivate" in text
    assert "/reactivate" in text
    assert "/reset-password" in text


def test_admin_script_does_not_store_or_render_html(client):
    text = client.get("/js/staff-admin.js").text
    for forbidden in ("innerHTML", "localStorage", "sessionStorage", "document.cookie"):
        assert forbidden not in text, forbidden


def test_dashboard_shows_the_admin_link_only_for_admins(client):
    assert 'id="admin-link"' in client.get("/staff/dashboard.html").text
    script = client.get("/js/staff-dashboard.js").text
    assert 'role === "admin"' in script


def test_staff_notices_page_is_served_and_hidden_from_search_engines(client):
    response = client.get("/staff/notices.html")
    assert response.status_code == 200
    assert "noindex" in response.text
    assert 'id="notice-form"' in response.text
    assert 'id="notices"' in response.text


def test_staff_notices_script_uses_the_right_endpoints(client):
    text = client.get("/js/staff-notices.js").text
    assert "/api/v1/staff/notices" in text
    assert "/api/v1/staff/services" in text
    assert "/api/v1/admin/departments" in text
    assert "/archive" in text
    assert '"PATCH"' in text


def test_staff_notices_script_does_not_store_or_render_html(client):
    text = client.get("/js/staff-notices.js").text
    for forbidden in ("innerHTML", "localStorage", "sessionStorage", "document.cookie"):
        assert forbidden not in text, forbidden


def test_dashboard_links_to_the_notices_page(client):
    assert "/staff/notices.html" in client.get("/staff/dashboard.html").text
