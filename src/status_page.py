"""The friendly status page for `GET /`, and the same facts as JSON.

The page answers one question from a browser: is this agent running, and what
is missing before a real call? It reads the readiness report, so `/`, `/ready`
and `/status.json` can never disagree.

Safety: names only, never values. Every value that comes from the environment
is HTML-escaped, and no host name is hardcoded, so the page works the same on
Render, Cloud Run or a laptop.
"""

from __future__ import annotations

import html
from typing import Mapping

from src.config import Settings
from src.readiness import report as readiness_report


def summary(
    settings: Settings,
    *,
    active_calls: int = 0,
    uptime_seconds: float = 0.0,
    env: Mapping[str, str] | None = None,
) -> dict:
    """A small, secret-free snapshot of this deployment."""
    checks = readiness_report(settings, env)

    try:
        voice_socket = settings.ws_url()
    except ValueError:
        voice_socket = ""

    base = settings.public_base_url.strip().rstrip("/")

    return {
        "service": "voice-agent",
        "status": "ready" if checks["ready"] else "not ready",
        "ready": checks["ready"],
        "business": settings.business_name,
        "model": settings.gemini_model,
        "language": settings.default_language,
        "voice_socket": voice_socket,
        "webhook_url": f"{base}/twiml" if base else "",
        "active_calls": int(active_calls),
        "uptime_seconds": round(float(uptime_seconds), 1),
        "blocking": checks["blocking"],
        "warnings": checks["warnings"],
    }


def render(
    settings: Settings,
    *,
    active_calls: int = 0,
    uptime_seconds: float = 0.0,
    env: Mapping[str, str] | None = None,
) -> str:
    """The status page as one self-contained HTML document."""
    data = summary(
        settings,
        active_calls=active_calls,
        uptime_seconds=uptime_seconds,
        env=env,
    )

    if data["ready"]:
        headline = "Agent is running"
        tone = "ok"
        lede = "The voice agent is configured and ready for a call."
    else:
        headline = "Agent is running, but not ready"
        tone = "warn"
        lede = "The server answers, but a real call cannot complete yet. See the checks below."

    rows = [
        ("Business", data["business"] or "not set"),
        ("Model", data["model"] or "not set"),
        ("Language", data["language"] or "not set"),
        ("Voice socket", data["voice_socket"] or "not set"),
        ("Twilio webhook", data["webhook_url"] or "not set"),
    ]
    table = "\n".join(
        f"<tr><th>{html.escape(name)}</th><td>{html.escape(value)}</td></tr>"
        for name, value in rows
    )

    checks = []
    for item in data["blocking"]:
        checks.append(
            '<li class="bad"><strong>'
            + html.escape(item["name"])
            + "</strong> "
            + html.escape(item["detail"])
            + "</li>"
        )
    for item in data["warnings"]:
        checks.append(
            '<li class="warn"><strong>'
            + html.escape(item["name"])
            + "</strong> "
            + html.escape(item["detail"])
            + "</li>"
        )
    if not checks:
        checks.append('<li class="good"><strong>all checks</strong> Every setting the agent needs is present.</li>')

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>Voice agent status</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: #f5f6f8; color: #1b1f24; }}
main {{ max-width: 46rem; margin: 0 auto; padding: 2rem 1.25rem 3rem; }}
h1 {{ font-size: 1.6rem; margin: 0 0 .4rem; }}
.badge {{ display: inline-block; padding: .2rem .6rem; border-radius: 999px; font-size: .8rem; font-weight: 600; }}
.ok .badge {{ background: #e3f6e8; color: #14682c; }}
.warn .badge {{ background: #fff3d6; color: #8a5a00; }}
p {{ margin: .5rem 0 1.5rem; }}
.card {{ background: #fff; border: 1px solid #dfe3e8; border-radius: 12px; padding: 1rem 1.1rem; margin: 0 0 1rem; }}
table {{ width: 100%; border-collapse: collapse; }}
th, td {{ text-align: left; padding: .45rem .2rem; border-bottom: 1px solid #eef0f3; font-size: .95rem; vertical-align: top; }}
th {{ width: 34%; color: #5b6470; font-weight: 600; }}
td {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all; }}
.numbers {{ display: flex; gap: 2rem; }}
.numbers .num {{ font-size: 1.7rem; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.numbers small {{ display: block; color: #5b6470; font-size: .8rem; }}
ul {{ list-style: none; padding: 0; margin: 0; }}
li {{ padding: .55rem .7rem; border-radius: 8px; margin-bottom: .5rem; font-size: .92rem; }}
li.bad {{ background: #fdecec; color: #8a1f1f; }}
li.warn {{ background: #fff7e5; color: #7a5300; }}
li.good {{ background: #eaf7ee; color: #14682c; }}
a {{ color: #0b62c4; }}
footer {{ color: #6b7480; font-size: .85rem; }}
@media (prefers-color-scheme: dark) {{
  body {{ background: #14171b; color: #e7eaee; }}
  .card {{ background: #1b1f24; border-color: #2a3038; }}
  th, td {{ border-color: #2a3038; }}
  th, .numbers small, footer {{ color: #9aa4b0; }}
}}
</style>
</head>
<body class="{tone}">
<main>
<h1>{html.escape(headline)} <span class="badge">{html.escape(data["status"])}</span></h1>
<p>{html.escape(lede)}</p>

<div class="card">
<table>
{table}
</table>
</div>

<div class="card numbers">
<div><span class="num">{data["active_calls"]}</span><small>active calls</small></div>
<div><span class="num">{html.escape(_duration(data["uptime_seconds"]))}</span><small>uptime</small></div>
</div>

<div class="card">
<ul>
{chr(10).join(checks)}
</ul>
</div>

<p><a href="/health">/health</a> · <a href="/ready">/ready</a> · <a href="/status.json">/status.json</a> · <a href="/docs">/docs</a></p>
<footer>This page shows setting names only. It never shows a secret value.</footer>
</main>
</body>
</html>
"""


def _duration(seconds: float) -> str:
    """A short, readable age: 12s, 2m 5s, 1h 2m."""
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"
