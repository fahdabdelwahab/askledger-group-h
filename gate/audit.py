"""Create and update SQL gate audit records in DynamoDB."""

import os
from datetime import datetime, timezone
from uuid import uuid4

import boto3
from botocore.config import Config


def write_audit(
    *,
    question_id,
    role,
    sql_redacted,
    decision,
    reason_code,
    bytes_scanned=0,
    duration_ms=0,
    audit_id=None,
    query_execution_id=None,
):
    """
    Pass sanitized SQL and controlled reason codes only.

    Without audit_id: create a new record.
    With audit_id: replace an existing record with its final outcome.
    """
    if decision not in {"allow", "block", "error"}:
        raise ValueError("Unsupported audit decision")

    item = {
        "audit_id": audit_id or str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question_id": question_id,
        "role": role,
        "sql": sql_redacted,
        "decision": decision,
        "reason": reason_code,
        "bytes_scanned": int(bytes_scanned),
        "duration_ms": int(duration_ms),
    }

    if query_execution_id:
        item["query_execution_id"] = query_execution_id

    dynamodb = boto3.resource(
        "dynamodb",
        config=Config(
            connect_timeout=1,
            read_timeout=2,
            retries={"total_max_attempts": 1},
        ),
    )

    table = dynamodb.Table(os.environ["AUDIT_TABLE"])

    condition = (
        "attribute_exists(audit_id)"
        if audit_id
        else "attribute_not_exists(audit_id)"
    )

    table.put_item(
        Item=item,
        ConditionExpression=condition,
    )

    return item["audit_id"]