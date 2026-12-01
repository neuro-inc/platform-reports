import os
from collections.abc import Iterator
from pathlib import Path

import pydantic
import pytest
from apolo_apps_client import AppsClientConfig
from yarl import URL

from platform_reports.config import (
    EnvironConfigFactory,
    GrafanaProxyConfig,
    KubeClientAuthType,
    KubeConfig,
    MetricsApiConfig,
    MetricsExporterConfig,
    PlatformAuthConfig,
    PlatformServiceConfig,
    PrometheusProxyConfig,
    ServerConfig,
)


@pytest.fixture(autouse=True)
def _reset_os_environ() -> Iterator[None]:
    environ = os.environ.copy()

    yield

    os.environ.clear()
    os.environ.update(environ)


class TestEnvironConfigFactory:
    def test_create_metrics_exporter_defaults(self) -> None:
        env = {
            "NP_CONFIG_URL": "http://dev.neu.ro",
            "NP_API_URL": "http://dev.neu.ro/api/v1",
            "NP_TOKEN": "token",
            "NP_CLUSTER_NAME": "default",
            "NP_KUBE_URL": "https://kubernetes.default.svc",
        }

        result = EnvironConfigFactory(env).create_metrics()

        assert result == MetricsExporterConfig(
            server=ServerConfig(),
            platform_config=PlatformServiceConfig(
                url=URL("http://dev.neu.ro"), token="token"
            ),
            platform_api=PlatformServiceConfig(
                url=URL("http://dev.neu.ro/api/v1"), token="token"
            ),
            kube=KubeConfig(
                url=URL("https://kubernetes.default.svc"),
                auth_type=KubeClientAuthType.NONE,
            ),
            cluster_name="default",
        )

    def test_create_metrics__exporter_custom(self) -> None:
        env = {
            "SERVER_HOST": "metrics",
            "SERVER_PORT": "9500",
            "NP_CONFIG_URL": "http://dev.neu.ro",
            "NP_API_URL": "http://dev.neu.ro/api/v1",
            "NP_TOKEN": "token",
            "NP_CLUSTER_NAME": "default",
            "NP_CLOUD_PROVIDER": "aws",
            "NP_REGION": "us-east-1",
            "NP_GCP_SERVICE_ACCOUNT_KEY_PATH": "sa.json",
            "NP_AZURE_PRICES_URL": "https://azure-prices",
            "NP_KUBE_URL": "https://kubernetes.default.svc",
        }

        result = EnvironConfigFactory(env).create_metrics()

        assert result == MetricsExporterConfig(
            server=ServerConfig(host="metrics", port=9500),
            platform_config=PlatformServiceConfig(
                url=URL("http://dev.neu.ro"), token="token"
            ),
            platform_api=PlatformServiceConfig(
                url=URL("http://dev.neu.ro/api/v1"), token="token"
            ),
            kube=KubeConfig(
                url=URL("https://kubernetes.default.svc"),
                auth_type=KubeClientAuthType.NONE,
            ),
            cluster_name="default",
            cloud_provider="aws",
            region="us-east-1",
            gcp_service_account_key_path=Path("sa.json"),
            azure_prices_url=URL("https://azure-prices"),
        )

    def test_create_prometheus_proxy_defaults(self) -> None:
        env = {
            "NP_CLUSTER_NAME": "default",
            "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat,dat",
            "PROMETHEUS_URL": "http://prometheus:9090",
            "NP_AUTH_URL": "-",
            "NP_TOKEN": "token",
            "NP_API_URL": "https://dev.neu.ro/api/v1",
            "NP_APPS_URL": "https://dev.neu.ro/apis/apps",
        }

        result = EnvironConfigFactory(env).create_prometheus_proxy()

        assert result == PrometheusProxyConfig(
            server=ServerConfig(),
            cluster_name="default",
            access_token_cookie_names=["sat", "dat"],
            prometheus_url=URL("http://prometheus:9090"),
            platform_auth=PlatformAuthConfig(url=None, token="token"),
            platform_api=PlatformServiceConfig(
                url=URL("https://dev.neu.ro/api/v1"), token="token"
            ),
            platform_apps=AppsClientConfig(
                url="https://dev.neu.ro/apis/apps", token="token"
            ),
        )

    def test_create_prometheus_proxy_custom(self) -> None:
        admin_url = URL("http://platform-admin/apis/admin/v1?access_token=secret")
        env = {
            "NP_ADMIN_URL": str(admin_url),
            "NP_CLUSTER_NAME": "default",
            "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat,dat",
            "SERVER_HOST": "platform-prometheus-proxy",
            "SERVER_PORT": "80",
            "PROMETHEUS_URL": "http://prometheus:9090",
            "NP_AUTH_URL": "https://dev.neu.ro",
            "NP_TOKEN": "test-service-token",
            "NP_API_URL": "https://dev.neu.ro/api/v1",
            "NP_APPS_URL": "https://dev.neu.ro/apis/apps",
        }

        result = EnvironConfigFactory(env).create_prometheus_proxy()

        assert result == PrometheusProxyConfig(
            cluster_name="default",
            access_token_cookie_names=["sat", "dat"],
            admin_url=admin_url,
            server=ServerConfig(host="platform-prometheus-proxy", port=80),
            prometheus_url=URL("http://prometheus:9090"),
            platform_auth=PlatformAuthConfig(
                url=URL("https://dev.neu.ro"), token="test-service-token"
            ),
            platform_api=PlatformServiceConfig(
                url=URL("https://dev.neu.ro/api/v1"), token="test-service-token"
            ),
            platform_apps=AppsClientConfig(
                url="https://dev.neu.ro/apis/apps", token="test-service-token"
            ),
        )
        assert "secret" not in repr(result)
        assert "test-service-token" not in repr(result)

    def test_create_grafana_proxy_defaults(self) -> None:
        env = {
            "NP_CLUSTER_NAME": "default",
            "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat,dat",
            "GRAFANA_URL": "http://grafana:3000",
            "NP_AUTH_URL": "-",
            "NP_TOKEN": "token",
            "NP_API_URL": "https://dev.neu.ro/api/v1",
            "NP_APPS_URL": "https://dev.neu.ro/apis/apps",
        }

        result = EnvironConfigFactory(env).create_grafana_proxy()

        assert result == GrafanaProxyConfig(
            cluster_name="default",
            access_token_cookie_names=["sat", "dat"],
            server=ServerConfig(),
            grafana_url=URL("http://grafana:3000"),
            platform_auth=PlatformAuthConfig(url=None, token="token"),
            platform_api=PlatformServiceConfig(
                url=URL("https://dev.neu.ro/api/v1"), token="token"
            ),
            platform_apps=AppsClientConfig(
                url="https://dev.neu.ro/apis/apps", token="token"
            ),
        )

    def test_create_grafana_proxy_custom(self) -> None:
        admin_url = URL("http://platform-admin/apis/admin/v1?access_token=secret")
        env = {
            "NP_ADMIN_URL": str(admin_url),
            "NP_CLUSTER_NAME": "default",
            "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat,dat",
            "SERVER_HOST": "platform-grafana-proxy",
            "SERVER_PORT": "80",
            "GRAFANA_URL": "http://grafana:3000",
            "NP_AUTH_URL": "https://dev.neu.ro",
            "NP_TOKEN": "test-service-token",
            "NP_API_URL": "https://dev.neu.ro/api/v1",
            "NP_APPS_URL": "https://dev.neu.ro/apis/apps",
        }

        result = EnvironConfigFactory(env).create_grafana_proxy()

        assert result == GrafanaProxyConfig(
            cluster_name="default",
            access_token_cookie_names=["sat", "dat"],
            admin_url=admin_url,
            server=ServerConfig(host="platform-grafana-proxy", port=80),
            grafana_url=URL("http://grafana:3000"),
            platform_auth=PlatformAuthConfig(
                url=URL("https://dev.neu.ro"), token="test-service-token"
            ),
            platform_api=PlatformServiceConfig(
                url=URL("https://dev.neu.ro/api/v1"), token="test-service-token"
            ),
            platform_apps=AppsClientConfig(
                url="https://dev.neu.ro/apis/apps", token="test-service-token"
            ),
        )
        assert "secret" not in repr(result)
        assert "test-service-token" not in repr(result)

    def test_create_kube(self) -> None:
        env = {
            "NP_KUBE_URL": "https://kubernetes.default.svc",
            "NP_KUBE_AUTH_TYPE": "token",
            "NP_KUBE_TOKEN": "k8s-token",
            "NP_KUBE_TOKEN_PATH": "k8s-token-path",
            "NP_KUBE_CERT_AUTHORITY_DATA": "k8s-ca-data",
            "NP_KUBE_CERT_AUTHORITY_PATH": "k8s-ca-path",
            "NP_KUBE_CLIENT_CERT_PATH": "k8s-client-cert-path",
            "NP_KUBE_CLIENT_KEY_PATH": "k8s-client-key-path",
            "NP_KUBE_CONN_TIMEOUT": "100",
            "NP_KUBE_READ_TIMEOUT": "200",
            "NP_KUBE_CONN_POOL_SIZE": "300",
            "NP_KUBE_CONN_KEEP_ALIVE_TIMEOUT": "400",
        }
        result = EnvironConfigFactory(env).create_kube()

        assert result == KubeConfig(
            url=URL("https://kubernetes.default.svc"),
            auth_type=KubeClientAuthType.TOKEN,
            token="k8s-token",
            token_path="k8s-token-path",
            cert_authority_data_pem="k8s-ca-data",
            cert_authority_path="k8s-ca-path",
            client_cert_path="k8s-client-cert-path",
            client_key_path="k8s-client-key-path",
            conn_timeout_s=100,
            read_timeout_s=200,
            conn_pool_size=300,
            conn_keep_alive_timeout_s=400,
        )

    def test_create_metrics_api(self) -> None:
        os.environ["PLATFORM__AUTH_URL"] = "http://platform-auth.platform"
        os.environ["PLATFORM__CONFIG_URL"] = "http://platform-config.platform"
        os.environ["PLATFORM__TOKEN"] = "test-token"
        os.environ["PROMETHEUS_URL"] = "http://prometheus.platform"
        os.environ["CLUSTER_NAME"] = "test-cluster"

        config = MetricsApiConfig()  # type: ignore

        assert config == MetricsApiConfig(
            platform=MetricsApiConfig.PlatformConfig(
                auth_url=pydantic.HttpUrl("http://platform-auth.platform"),
                config_url=pydantic.HttpUrl("http://platform-config.platform"),
                token="test-token",
            ),
            prometheus_url=pydantic.HttpUrl("http://prometheus.platform"),
            cluster_name="test-cluster",
        )

        os.environ["SERVER__HOST"] = "127.0.0.1"
        os.environ["SERVER__PORT"] = "9090"

        config = MetricsApiConfig()  # type: ignore

        assert config.server == MetricsApiConfig.Server(host="127.0.0.1", port=9090)

        admin_url = URL("http://platform-admin/apis/admin/v1?access_token=secret")
        os.environ["PLATFORM__ADMIN_URL"] = str(admin_url)
        config = MetricsApiConfig()  # type: ignore
        assert config.platform.admin_yarl_url == admin_url
        assert "secret" not in repr(config)
        os.environ["PLATFORM__ADMIN_URL"] = ""
        config = MetricsApiConfig()  # type: ignore
        assert config.platform.admin_yarl_url is None

    def test_metrics_api_requires_auth_url_with_admin(self) -> None:
        with pytest.raises(
            pydantic.ValidationError, match="Platform Auth URL is required"
        ) as error:
            MetricsApiConfig.PlatformConfig(
                auth_url=None,
                config_url=None,
                token="test-token",
                admin_url=pydantic.HttpUrl("http://platform-admin"),
            )
        assert "test-token" not in str(error.value)

    @pytest.mark.parametrize(
        ("admin_url", "error_message"),
        [
            ("http:/platform-admin/apis/admin/v1", "must be an HTTP"),
            ("http://platform admin/apis/admin/v1", "must be an HTTP"),
            ("http://admin:secret@platform-admin", "must not contain credentials"),
        ],
    )
    def test_metrics_api_rejects_invalid_admin_url(
        self, admin_url: str, error_message: str
    ) -> None:
        os.environ["PLATFORM__AUTH_URL"] = "http://platform-auth"
        os.environ["PLATFORM__CONFIG_URL"] = "http://platform-config"
        os.environ["PLATFORM__ADMIN_URL"] = admin_url
        os.environ["PLATFORM__TOKEN"] = "test-token"
        os.environ["PROMETHEUS_URL"] = "http://prometheus"
        os.environ["CLUSTER_NAME"] = "default"

        with pytest.raises(pydantic.ValidationError, match=error_message) as error:
            MetricsApiConfig()  # type: ignore
        assert "secret" not in str(error.value)
        assert "test-token" not in str(error.value)

    def test_metrics_api_rejects_non_string_admin_url(self) -> None:
        with pytest.raises(
            pydantic.ValidationError, match="must be a URL string"
        ) as error:
            MetricsApiConfig.PlatformConfig.model_validate(
                {
                    "auth_url": "http://platform-auth",
                    "config_url": None,
                    "token": "test-token",
                    "admin_url": b"http://admin:secret@platform-admin",
                }
            )
        assert "secret" not in str(error.value)

    @pytest.mark.parametrize(
        ("admin_url", "error_message"),
        [
            ("http:/platform-admin/apis/admin/v1", "must be an HTTP"),
            ("http://platform admin/apis/admin/v1", "must be an HTTP"),
            ("http://admin:secret@platform-admin", "must not contain credentials"),
        ],
    )
    def test_proxy_rejects_invalid_admin_url(
        self, admin_url: str, error_message: str
    ) -> None:
        environ = {
            "NP_CLUSTER_NAME": "default",
            "NP_AUTH_ACCESS_TOKEN_COOKIE_NAMES": "sat,dat",
            "GRAFANA_URL": "http://grafana:3000",
            "NP_AUTH_URL": "http://platform-auth",
            "NP_TOKEN": "token",
            "NP_API_URL": "http://platform-api",
            "NP_APPS_URL": "http://platform-apps",
            "NP_ADMIN_URL": admin_url,
        }
        with pytest.raises(ValueError, match=error_message) as error:
            EnvironConfigFactory(environ).create_grafana_proxy()
        assert "secret" not in str(error.value)
