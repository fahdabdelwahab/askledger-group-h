"""Write SQL gate audit records to DynamoDB."""

import os
from datetime import datetime, timezone
from uuid import uuid4

import boto3


def write_audit(
    *,
    question_id,
    role,
    sql_redacted,
    decision,
    reason_code,
    bytes_scanned=0,
    duration_ms=0,
):
    """
    sql_redacted must contain sanitized SQL, not raw user input.
    reason_code must be a controlled code, not a raw error message.
    """
    if decision not in {"allow", "block", "error"}:
        raise ValueError("Unsupported audit decision")

    item = {
        "audit_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question_id": question_id,
        "role": role,
        "sql": sql_redacted,
        "decision": decision,
        "reason": reason_code,
        "bytes_scanned": int(bytes_scanned),
        "duration_ms": int(duration_ms),
    }

    table = boto3.resource("dynamodb").Table(
        os.environ["AUDIT_TABLE"]
    )

    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(audit_id)",
    )

    return item["audit_id"]