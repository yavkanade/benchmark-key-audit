import hashlib
import json
import os
import tempfile
from pathlib import Path
from .engine import AuditError
def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()
def strict_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise AuditError("duplicate JSON object key")
    return record
def records(path):
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        try:
            import pyarrow.parquet as pq
        except ImportError as ex:
            raise AuditError("Parquet input requires pyarrow. Install the parquet extra.") from ex
        pf = pq.ParquetFile(path)
        wanted = {"id", "question_id", "question", "options", "choices", "answer", "answer_index", "pred", "prediction"}
        cols = [x for x in pf.schema_arrow.names if x in wanted]
        if not cols:
            raise AuditError("no recognized Parquet columns")
        for batch in pf.iter_batches(columns=cols, batch_size=4096):
            yield from batch.to_pylist()
        return
    if suffix not in (".json", ".jsonl", ".ndjson", ".pred"):
        raise AuditError(f"unsupported input type {suffix!r}")
    with path.open(encoding="utf-8-sig") as stream:
        if suffix in (".jsonl", ".ndjson"):
            for i, line in enumerate(stream, 1):
                if line.strip():
                    try:
                        yield json.loads(line, object_pairs_hook=strict_object)
                    except json.JSONDecodeError as e:
                        raise AuditError(f"invalid JSON at line {i}") from e
        else:
            data = json.load(stream, object_pairs_hook=strict_object)
            if not isinstance(data, list):
                raise AuditError("expected an array of records")
            yield from data
def save(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=".audit-", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(raw)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
def encode(result):
    return (json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
def fingerprint(paths):
    return [digest(p) for p in paths]
