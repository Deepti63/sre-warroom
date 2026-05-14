import re
import json


def strip_fences(text: str) -> str:
    """Remove markdown code fences that Claude wraps around JSON/text responses."""
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    return text.strip()


def parse_json_response(text: str) -> dict:
    """Strip fences then parse JSON; raise ValueError with the raw text on failure."""
    clean = strip_fences(text)
    try:
        return json.loads(clean)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Agent returned non-JSON output: {clean}") from exc


def fmt_incident(incident: dict) -> str:
    """Render an incident dict as a readable prompt block."""
    lines = [
        f"Incident ID : {incident['incident_id']}",
        f"Title       : {incident['title']}",
        f"Severity    : {incident.get('severity_hint', 'unknown')}",
        f"Services    : {', '.join(incident.get('affected_services', []))}",
        f"Summary     : {incident['annotations']['summary']}",
        f"Description : {incident['annotations']['description']}",
    ]
    extra = incident.get("annotations", {})
    for key in ("pipeline_id", "build_id", "branch", "repo", "stage", "error_code"):
        if key in extra:
            lines.append(f"{key.replace('_', ' ').title():12}: {extra[key]}")
    return "\n".join(lines)
