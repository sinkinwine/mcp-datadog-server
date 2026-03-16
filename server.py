import os
from datetime import datetime, timedelta, timezone

from fastmcp import FastMCP
from datadog_api_client import ApiClient, Configuration
from datadog_api_client.v1.api.monitors_api import MonitorsApi
from datadog_api_client.v1.api.metrics_api import MetricsApi
from datadog_api_client.v2.api.spans_api import SpansApi
from datadog_api_client.v2.model.spans_list_request import SpansListRequest
from datadog_api_client.v2.model.spans_list_request_data import SpansListRequestData
from datadog_api_client.v2.model.spans_list_request_attributes import SpansListRequestAttributes
from datadog_api_client.v2.model.spans_query_filter import SpansQueryFilter
from datadog_api_client.v2.model.spans_list_request_page import SpansListRequestPage
from datadog_api_client.v2.model.spans_list_request_type import SpansListRequestType

DD_API_KEY = os.environ.get("DD_API_KEY")
DD_APP_KEY = os.environ.get("DD_APP_KEY")
DD_SITE = os.environ.get("DD_SITE", "datadoghq.com")

mcp = FastMCP("Datadog MCP Server")


def _config() -> Configuration:
    cfg = Configuration()
    cfg.api_key["apiKeyAuth"] = DD_API_KEY
    cfg.api_key["appKeyAuth"] = DD_APP_KEY
    cfg.server_variables["site"] = DD_SITE
    return cfg


@mcp.tool
def get_monitors(
    name: str | None = None,
    tags: str | None = None,
    monitor_tags: str | None = None,
    with_downtimes: bool = False,
) -> list[dict]:
    """
    List Datadog monitors.

    - **name**: Optional substring to filter monitors by name.
    - **tags**: Optional comma-separated scope tags (e.g. "env:prod,service:web").
    - **monitor_tags**: Optional comma-separated monitor tags to filter by.
    - **with_downtimes**: Include downtime information in the response.

    :return: A list of monitors with id, name, type, status, and tags.
    """
    kwargs: dict = {"with_downtimes": with_downtimes}
    if name:
        kwargs["name"] = name
    if tags:
        kwargs["tags"] = tags
    if monitor_tags:
        kwargs["monitor_tags"] = monitor_tags

    with ApiClient(_config()) as api_client:
        api = MonitorsApi(api_client)
        monitors = api.list_monitors(**kwargs)

    return [
        {
            "id": m.id,
            "name": m.name,
            "type": str(m.type),
            "status": str(m.overall_state) if hasattr(m, "overall_state") else None,
            "tags": getattr(m, "tags", []),
            "query": getattr(m, "query", None),
        }
        for m in monitors
    ]


@mcp.tool
def query_metrics(
    query: str,
    from_hours_ago: int = 1,
    to_hours_ago: int = 0,
) -> list[dict]:
    """
    Query Datadog timeseries metrics.

    - **query**: Datadog metrics query string (e.g. "avg:system.cpu.user{env:prod}").
    - **from_hours_ago**: Start of the time window, expressed as hours before now (default: 1).
    - **to_hours_ago**: End of the time window, expressed as hours before now (default: 0 = now).

    :return: A list of series with metric name, scope, and point data.
    """
    now = datetime.now(timezone.utc)
    frm = int((now - timedelta(hours=from_hours_ago)).timestamp())
    to = int((now - timedelta(hours=to_hours_ago)).timestamp())

    with ApiClient(_config()) as api_client:
        api = MetricsApi(api_client)
        result = api.query_metrics(_from=frm, to=to, query=query)

    series = getattr(result, "series", []) or []
    return [
        {
            "metric": getattr(s, "metric", None),
            "display_name": getattr(s, "display_name", None),
            "scope": getattr(s, "scope", None),
            "unit": str(getattr(s, "unit", None)),
            "pointlist": [
                {
                    "timestamp": int(pt[0] / 1000),
                    "value": pt[1],
                }
                for p in (getattr(s, "pointlist", []) or [])
                if p is not None
                for pt in [p.value if hasattr(p, "value") and isinstance(p.value, list) else [p[0], p[1]]]
                if pt[1] is not None
            ],
        }
        for s in series
    ]


@mcp.tool
def query_apm_traces(
    filter_query: str = "*",
    from_hours_ago: int = 1,
    to_hours_ago: int = 0,
    limit: int = 25,
) -> list[dict]:
    """
    Search APM traces via the Datadog Spans API.

    - **filter_query**: Datadog search query for spans (e.g. "service:my-svc status:error").
    - **from_hours_ago**: Start of the time window in hours before now (default: 1).
    - **to_hours_ago**: End of the time window in hours before now (default: 0 = now).
    - **limit**: Maximum number of spans/traces to return (default: 25, max: 1000).

    :return: A list of spans with trace id, service, resource, duration, and status.
    """
    now = datetime.now(timezone.utc)
    frm = (now - timedelta(hours=from_hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    to = (now - timedelta(hours=to_hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")

    body = SpansListRequest(
        data=SpansListRequestData(
            attributes=SpansListRequestAttributes(
                filter=SpansQueryFilter(
                    query=filter_query,
                    _from=frm,
                    to=to,
                ),
                page=SpansListRequestPage(limit=limit),
            ),
            type=SpansListRequestType("search_request"),
        )
    )

    with ApiClient(_config()) as api_client:
        api = SpansApi(api_client)
        result = api.list_spans(body=body)

    spans = getattr(result, "data", []) or []
    out = []
    for s in spans:
        attrs = getattr(s, "attributes", None)
        if attrs is None:
            out.append({"span_id": getattr(s, "id", None)})
            continue
        if not isinstance(attrs, dict):
            attrs = attrs.to_dict() if hasattr(attrs, "to_dict") else vars(attrs)
        start = attrs.get("start_timestamp")
        end = attrs.get("end_timestamp")
        duration_ns = None
        if start and end:
            try:
                duration_ns = int(end) - int(start)
            except (ValueError, TypeError):
                pass
        out.append({
            "span_id": getattr(s, "id", None),
            "trace_id": attrs.get("trace_id"),
            "service": attrs.get("service"),
            "resource": attrs.get("resource_name"),
            "duration_ns": duration_ns,
            "status": attrs.get("status"),
            "env": attrs.get("env"),
            "host": attrs.get("host"),
            "type": attrs.get("type"),
            "tags": attrs.get("tags"),
        })
    return out


if __name__ == "__main__":
    mcp.run()
