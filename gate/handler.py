"""SQL Gate handler for API Gateway and Lambda."""

import base64
import json
import os
import re
import time
from uuid import uuid4

import sqlglot
from sqlglot import exp

from gate.audit import write_audit
from gate.athena_client import QueryError, execute_validated
from gate.validate_sql import load_config, validate_sql


SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$")


def redact_sql(sql, schema, prefix):
    """Remove literal values, comments and custom names from audit SQL."""
    if not isinstance(sql, str) or len(sql) > 20000:
        return "[SQL_OMITTED]"

    safe_names = set(schema)

    for columns in schema.values():
        safe_names.update(columns)

    safe_names.update(
        f"{prefix}_{role}"
        for role in ("teller", "analyst", "compliance")
    )

    try:
        statements = [
            statement
            for statement in sqlglot.parse(sql, read="trino")
            if statement is not None
        ]

        if len(statements) != 1 or not isinstance(
            statements[0],
            (exp.Select, exp.Union, exp.Intersect, exp.Except),
        ):
            return "[UNSAFE_SQL_OMITTED]"

        tree = statements[0]

        for node in list(tree.walk()):
            node.comments = None

            if isinstance(node, exp.Literal):
                node.replace(exp.Placeholder())
                continue

            for key, value in list(node.args.items()):
                if (
                    isinstance(value, str)
                    and value.lower() not in safe_names
                ):
                    node.set(key, "redacted")

        return tree.sql(dialect="trino")[:20000]

    except Exception:
        return "[UNPARSEABLE_SQL_OMITTED]"


def response(status, reason, **extra):
    payload = {
        "status": status,
        "reason": reason,
        "columns": [],
        "rows": [],
        "bytes_scanned": 0,
    }
    payload.update(extra)

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(payload),
    }


def lambda_handler(event, context):
    started = time.monotonic()

    try:
        policy, schema, prefix = load_config()
    except Exception:
        return response("error", "GATE_CONFIGURATION_ERROR")

    question_id = f"request-{uuid4()}"
    role = "unknown"
    sql = ""
    invalid = False

    # Read and check the incoming request.
    try:
        body = event.get("body", "")

        if event.get("isBase64Encoded"):
            body = base64.b64decode(
                body, validate=True
            ).decode("utf-8")

        if (
            not isinstance(body, str)
            or len(body.encode("utf-8")) > 30000
        ):
            raise ValueError("Invalid body")

        request = json.loads(body)

        if not isinstance(request, dict):
            raise ValueError("Object required")

        supplied_id = request.get("question_id", question_id)

        if (
            not isinstance(supplied_id, str)
            or not SAFE_ID.fullmatch(supplied_id)
        ):
            raise ValueError("Invalid question ID")

        question_id = supplied_id
        candidate_role = request.get("role")

        if (
            isinstance(candidate_role, str)
            and candidate_role in policy["roles"]
        ):
            role = candidate_role

        sql = request.get("sql", "")

        if not isinstance(sql, str):
            raise ValueError("Invalid SQL type")

    except Exception:
        invalid = True

    validated = (
        {"decision": "block"}
        if invalid
        else validate_sql(sql, role, policy, schema, prefix)
    )

    allowed = validated.get("decision") == "allow"

    audit_fields = {
        "question_id": question_id,
        "role": role,
        "sql_redacted": redact_sql(sql, schema, prefix),
        "decision": "allow" if allowed else "block",
        "reason_code": (
            "VALIDATED_PENDING_EXECUTION"
            if allowed
            else "INVALID_REQUEST"
            if invalid
            else "SQL_VALIDATION_BLOCKED"
        ),
        "duration_ms": int(
            (time.monotonic() - started) * 1000
        ),
    }

    # Record the request before execution.
    # If auditing fails, do not execute SQL.
    try:
        audit_id = write_audit(**audit_fields)
    except Exception:
        return response("error", "AUDIT_UNAVAILABLE")

    if not allowed:
        return response(
            "blocked",
            audit_fields["reason_code"],
            audit_id=audit_id,
        )

    # Execute only the SQL returned by the validator.
    result = {}

    try:
        result = execute_validated(
            validated,
            prefix=prefix,
            role=role,
            workgroup=os.environ["ATHENA_WORKGROUP"],
            scan_limit=int(os.environ["SCAN_LIMIT_BYTES"]),
            timeout_seconds=10,
        )

        status = "ok"
        reason = "allowed"
        decision = "allow"
        reason_code = "QUERY_SUCCEEDED"

    except QueryError as error:
        status = "error"
        reason = error.code
        decision = "error"
        reason_code = error.code

        result = {
            "bytes_scanned": error.bytes_scanned,
        }

        if error.query_id:
            result["query_execution_id"] = error.query_id

    except Exception:
        status = "error"
        reason = "GATE_EXECUTION_ERROR"
        decision = "error"
        reason_code = reason

    # Update the same audit record with the final outcome.
    audit_fields.update(
        decision=decision,
        reason_code=reason_code,
        bytes_scanned=result.get("bytes_scanned", 0),
        duration_ms=int(
            (time.monotonic() - started) * 1000
        ),
        audit_id=audit_id,
        query_execution_id=result.get("query_execution_id"),
    )

    try:
        write_audit(**audit_fields)
    except Exception:
        # Withhold query results if final audit recording fails.
        return response(
            "error",
            "AUDIT_FINALIZATION_FAILED",
            audit_id=audit_id,
        )

    return response(
        status,
        reason,
        audit_id=audit_id,
        **result,
    )