from unittest.mock import Mock, patch

import pydantic
import pytest
from aiohttp import web
from jose import jwt
from pytest_aiohttp import AiohttpClient, AiohttpServer
from yarl import URL

from platform_reports.api import (
    create_grafana_proxy_app,
    create_metrics_api_app,
    create_prometheus_proxy_app,
)
from platform_reports.config import EnvironConfigFactory, MetricsApiConfig


CALLER_TOKEN = jwt.encode(
    {"https://platform.neuromation.io/user": "alice"}, "test-signing-key"
)
CLUSTER_READ = {"uri": "cluster://default", "action": "read"}


@pytest.fixture
async def upstream(
    aiohttp_server: AiohttpServer, decision_status: int
) -> tuple[URL, Mock, Mock]:
    auth_verification = Mock()
    permission_check = Mock()

    async def verify(request: web.Request) -> web.Response:
        auth_verification(request.match_info["name"], request.headers["Authorization"])
        if decision_status == 401:
            raise web.HTTPUnauthorized()
        return web.json_response({"name": "alice"})

    async def evaluate(request: web.Request) -> web.Response:
        payload = await request.json()
        permission_check(
            request.match_info["backend"],
            request.match_info["name"],
            request.headers["Authorization"],
            payload,
        )
        if decision_status == 502:
            # This response means the service account cannot perform the check.
            return web.json_response(
                {"error": "Sensitive upstream details"}, status=403
            )
        missing = payload if decision_status == 403 else []
        return web.json_response(
            {"missing": missing},
            status=decision_status,
            headers={"X-Apolo-Permissions-Evaluated": "true"},
        )

    async def proxy(request: web.Request) -> web.Response:
        return web.json_response({"proxied": True})

    app = web.Application()
    app.router.add_get("/api/v1/users/{name}", verify)
    app.router.add_post("/{backend:.+}/users/{name}/permissions/check", evaluate)
    app.router.add_get("/{path:.*}", proxy)
    server = await aiohttp_server(app)
    return server.make_url("/"), auth_verification, permission_check


@pytest.mark.parametrize(
    ("admin_enabled", "decision_status"),
    [
        (False, 200),
        (False, 401),
        (False, 403),
        (True, 200),
        (True, 401),
        (True, 403),
        (True, 502),
    ],
)
async def test_metrics_api_permissions(
    aiohttp_client: AiohttpClient,
    upstream: tuple[URL, Mock, Mock],
    caplog: pytest.LogCaptureFixture,
    *,
    admin_enabled: bool,
    decision_status: int,
) -> None:
    base, auth_verification, permission_check = upstream
    admin_url = pydantic.HttpUrl(str(base / "apis/admin/v1")) if admin_enabled else None
    config = MetricsApiConfig(
        platform=MetricsApiConfig.PlatformConfig(
            auth_url=pydantic.HttpUrl(str(base)),
            config_url=pydantic.HttpUrl(str(base)),
            token="service-token",
            admin_url=admin_url,
        ),
        prometheus_url=pydantic.HttpUrl(str(base)),
        cluster_name="default",
    )

    with (
        patch("platform_reports.api.RefreshableClusterHolder", autospec=True),
        patch("platform_reports.api.MetricsService", autospec=True) as metrics_service,
    ):
        usage = metrics_service.return_value.get_credits_usage
        usage.return_value = []
        client = await aiohttp_client(create_metrics_api_app(config))
        async with client.post(
            "/api/v1/metrics/credits/usage",
            headers={"Authorization": f"Bearer {CALLER_TOKEN}"},
            json={
                "start_date": "2026-01-01T00:00:00+00:00",
                "end_date": "2026-01-02T00:00:00+00:00",
            },
        ) as response:
            assert response.status == decision_status
            if decision_status == 403:
                assert await response.json() == {"missing": [CLUSTER_READ]}

        auth_verification.assert_called_once_with("alice", f"Bearer {CALLER_TOKEN}")
        if decision_status == 401:
            permission_check.assert_not_called()
        else:
            permission_check.assert_called_once_with(
                "apis/admin/v1" if admin_enabled else "api/v1",
                "alice",
                "Bearer service-token",
                [CLUSTER_READ],
            )

        if decision_status == 502:
            assert "ClientResponseError, HTTP status 403" in caplog.text
            assert "Sensitive upstream details" not in caplog.text

        if decision_status == 200:
            usage.assert_awaited_once()
        else:
            usage.assert_not_awaited()


@pytest.mark.parametrize("proxy_name", ["grafana", "prometheus"])
@pytest.mark.parametrize(
    ("admin_enabled", "decision_status"),
    [(False, 200), (False, 403), (True, 200), (True, 403), (True, 502)],
)
async def test_proxy_permissions(
    aiohttp_client: AiohttpClient,
    upstream: tuple[URL, Mock, Mock],
    proxy_name: str,
    *,
    admin_enabled: bool,
    decision_status: int,
) -> None:
    base, auth_verification, permission_check = upstream
    environ = {
        "NP_AUTH_URL": str(base),
        "NP_TOKEN": "service-token",
        "NP_API_URL": str(base),
        "NP_APPS_URL": str(base),
        "NP_CLUSTER_NAME": "default",
        "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat",
        "GRAFANA_URL": str(base),
        "PROMETHEUS_URL": str(base),
    }
    if admin_enabled:
        environ["NP_ADMIN_URL"] = str(base / "apis/admin/v1")
    factory = EnvironConfigFactory(environ)
    if proxy_name == "grafana":
        app = create_grafana_proxy_app(factory.create_grafana_proxy())
        path = "/api/dashboards/uid/nodes"
        params = {}
    else:
        app = create_prometheus_proxy_app(factory.create_prometheus_proxy())
        path = "/api/v1/query"
        params = {"query": "node_cpu_seconds_total{job='node-exporter'}"}

    client = await aiohttp_client(app)
    async with client.get(
        path, params=params, cookies={"sat": CALLER_TOKEN}
    ) as response:
        assert response.status == decision_status
        if decision_status == 200:
            assert await response.json() == {"proxied": True}
    auth_verification.assert_not_called()
    permission_check.assert_called_once_with(
        "apis/admin/v1" if admin_enabled else "api/v1",
        "alice",
        "Bearer service-token",
        [CLUSTER_READ],
    )
