"""Execute validated SQL against role views through Athena."""

import json
import time
from uuid import uuid4

import boto3
import sqlglot
from botocore.config import Config
from botocore.exceptions import ClientError

from gate.validate_sql import base_tables


class QueryError(RuntimeError):
    def __init__(self, code, *, query_id=None, bytes_scanned=0):
        super().__init__(code)
        self.code = code
        self.query_id = query_id
        self.bytes_scanned = bytes_scanned


def client(service):
    return boto3.client(
        service,
        config=Config(
            connect_timeout=1,
            read_timeout=2,
            retries={"total_max_attempts": 1},
        ),
    )


def execute_validated(
    validated,
    *,
    prefix,
    role,
    workgroup,
    scan_limit,
    timeout_seconds=10,
):
    database = f"{prefix}_{role}"

    if (
        validated.get("decision") != "allow"
        or validated.get("database") != database
    ):
        raise QueryError("INVALID_EXECUTION_TARGET")

    maximum = int(validated["max_rows"])

    if not 0 <= maximum <= 1000:
        raise QueryError("INVALID_ROW_LIMIT")

    deadline = time.monotonic() + min(float(timeout_seconds), 10)
    query_id = None
    scanned = 0

    def check_time():
        if time.monotonic() >= deadline:
            raise QueryError(
                "QUERY_TIMEOUT",
                query_id=query_id,
                bytes_scanned=scanned,
            )

    # Verify the role database and every referenced view.
    glue = client("glue")

    try:
        glue.get_database(Name=database)

        tree = sqlglot.parse_one(validated["sql"], read="trino")

        for table in base_tables(tree):
            check_time()

            if table.db != database or table.catalog:
                raise QueryError("INVALID_EXECUTION_TARGET")

            definition = glue.get_table(
                DatabaseName=database,
                Name=table.name,
            )["Table"]

            if definition.get("TableType") != "VIRTUAL_VIEW":
                raise QueryError("ROLE_SOURCE_IS_NOT_A_VIEW")

    except ClientError as error:
        code = error.response.get("Error", {}).get("Code")

        if code == "EntityNotFoundException":
            raise QueryError("ROLE_VIEWS_NOT_READY") from None

        raise QueryError("ROLE_READINESS_CHECK_FAILED") from None

    athena = client("athena")
    completed = False

    try:
        check_time()

        query_id = athena.start_query_execution(
            QueryString=validated["sql"],
            ClientRequestToken=str(uuid4()),
            QueryExecutionContext={"Database": database},
            WorkGroup=workgroup,
            ResultReuseConfiguration={
                "ResultReuseByAgeConfiguration": {
                    "Enabled": False
                }
            },
        )["QueryExecutionId"]

        # Wait for execution within the time limit.
        while True:
            check_time()

            execution = athena.get_query_execution(
                QueryExecutionId=query_id
            )["QueryExecution"]

            scanned = int(
                execution.get("Statistics", {}).get(
                    "DataScannedInBytes", 0
                )
            )

            if scanned > int(scan_limit):
                raise QueryError(
                    "SCAN_LIMIT_EXCEEDED",
                    query_id=query_id,
                    bytes_scanned=scanned,
                )

            state = execution["Status"]["State"]

            if state == "SUCCEEDED":
                completed = True
                break

            if state in {"FAILED", "CANCELLED"}:
                completed = True
                raise QueryError(
                    "ATHENA_QUERY_FAILED",
                    query_id=query_id,
                    bytes_scanned=scanned,
                )

            time.sleep(
                min(0.25, max(0, deadline - time.monotonic()))
            )

        # Retrieve all required result pages, up to the row limit.
        rows = []
        columns = []
        token = None
        first_page = True
        result_size = 0

        while True:
            check_time()

            args = {
                "QueryExecutionId": query_id,
                "MaxResults": 1000,
            }

            if token:
                args["NextToken"] = token

            result = athena.get_query_results(**args)
            page = result["ResultSet"]

            if first_page:
                columns = [
                    column["Name"]
                    for column in page["ResultSetMetadata"]["ColumnInfo"]
                ]

            page_rows = page.get("Rows", [])

            # Only the first page contains the column-header row.
            if first_page:
                page_rows = page_rows[1:]

            for row in page_rows:
                if len(rows) >= maximum:
                    break

                values = [
                    field.get("VarCharValue")
                    for field in row.get("Data", [])
                ]

                result_size += len(
                    json.dumps(values).encode("utf-8")
                )

                if result_size > 900000:
                    raise QueryError(
                        "RESULT_TOO_LARGE",
                        query_id=query_id,
                        bytes_scanned=scanned,
                    )

                rows.append(values)

            token = result.get("NextToken")
            first_page = False

            if not token or len(rows) >= maximum:
                break

        return {
            "columns": columns,
            "rows": rows,
            "bytes_scanned": scanned,
            "query_execution_id": query_id,
        }

    except QueryError:
        raise

    except Exception:
        raise QueryError(
            "ATHENA_EXECUTION_ERROR",
            query_id=query_id,
            bytes_scanned=scanned,
        ) from None

    finally:
        # Attempt cancellation if execution has not finished.
        if query_id and not completed:
            try:
                athena.stop_query_execution(
                    QueryExecutionId=query_id
                )
            except Exception:
                raise QueryError(
                    "QUERY_CANCELLATION_FAILED",
                    query_id=query_id,
                    bytes_scanned=scanned,
                ) from None