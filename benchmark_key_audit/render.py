import json
from importlib.resources import files
def render(report):
    template = files("benchmark_key_audit").joinpath("report.html").read_text(encoding="utf8")
    data = (
        json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    return template.replace("__PAYLOAD__", data)
