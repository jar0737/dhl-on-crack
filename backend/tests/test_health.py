def test_health_returns_ok(client):
    assert client.get("/health").status_code == 200


def test_list_packages_returns_a_list(auth_client):
    response = auth_client.get("/api/packages")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
