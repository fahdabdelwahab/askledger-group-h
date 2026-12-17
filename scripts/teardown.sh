#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

python - "$@" <<'PY'
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

parser = argparse.ArgumentParser(
    description="Preview or delete the AskLedger CloudFormation stack."
)
parser.add_argument(
    "--params",
    default="infra/params-learner-lab.json",
)
parser.add_argument("--profile", default="askledger-lab")
parser.add_argument("--region", default="us-east-1")
parser.add_argument("--execute", action="store_true")
args = parser.parse_args()

parameters = {
    row["ParameterKey"]: row["ParameterValue"]
    for row in json.loads(Path(args.params).read_text())
}

prefix = parameters["ProjectPrefix"]
environment = parameters["EnvironmentName"]
stack_name = f"{prefix}-{environment}"

session = boto3.Session(
    profile_name=None if args.profile == "-" else args.profile,
    region_name=args.region,
)
cfn = session.client("cloudformation")
s3 = session.client("s3")
account = session.client("sts").get_caller_identity()["Account"]

try:
    stack = cfn.describe_stacks(StackName=stack_name)["Stacks"][0]
except ClientError as error:
    message = error.response["Error"].get("Message", "")
    if (
        error.response["Error"]["Code"] == "ValidationError"
        and "does not exist" in message
    ):
        print(f"Stack does not exist: {stack_name}")
        raise SystemExit(0)
    raise

stack_id = stack["StackId"]
assert stack_id.split(":")[4] == account, "Stack account mismatch."
assert stack_id.split(":")[3] == args.region, "Stack region mismatch."

allowed_states = {
    "CREATE_COMPLETE",
    "UPDATE_COMPLETE",
    "UPDATE_ROLLBACK_COMPLETE",
    "ROLLBACK_COMPLETE",
    "DELETE_FAILED",
}
if stack["StackStatus"] not in allowed_states:
    raise SystemExit(
        f"Stack is not ready for teardown: {stack['StackStatus']}"
    )

resources = []
for page in cfn.get_paginator("list_stack_resources").paginate(
    StackName=stack_id
):
    resources.extend(page["StackResourceSummaries"])

buckets = [
    row["PhysicalResourceId"]
    for row in resources
    if row["LogicalResourceId"] == "DataBucket"
    and row["ResourceType"] == "AWS::S3::Bucket"
    and row["ResourceStatus"] != "DELETE_COMPLETE"
]

expected_bucket = f"{prefix}-{environment}-{account}-{args.region}"
assert len(buckets) <= 1, "Unexpected number of data buckets."
if buckets:
    assert buckets[0] == expected_bucket, "Bucket name mismatch."

out = Path("out")
out.mkdir(exist_ok=True)

plan = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "stack": stack_name,
    "stack_id": stack_id,
    "account": account,
    "region": args.region,
    "bucket_to_empty": buckets[0] if buckets else None,
    "resources": [
        {
            "logical_id": row["LogicalResourceId"],
            "type": row["ResourceType"],
            "physical_id": row.get("PhysicalResourceId"),
            "status": row["ResourceStatus"],
        }
        for row in resources
    ],
    "execution_requested": args.execute,
}

(out / "teardown-plan.json").write_text(
    json.dumps(plan, indent=2) + "\n",
    encoding="utf-8",
)

print("Stack:", stack_name)
print("Account:", account)
print("Region:", args.region)
print("Resources listed:", len(resources))
print("Bucket to empty:", plan["bucket_to_empty"])
print("Plan saved: out/teardown-plan.json")

if not args.execute:
    print("PREVIEW ONLY: no AWS resources changed.")
    print("Execution would permanently remove bucket contents")
    print("and request deletion of the stack and its managed resources.")
    print("Resources created outside this stack are not included.")
    raise SystemExit(0)

print("EXECUTION: permanently emptying the stack's data bucket.")

for bucket in buckets:
    try:
        s3.head_bucket(Bucket=bucket, ExpectedBucketOwner=account)
    except ClientError as error:
        if error.response["Error"]["Code"] in {
            "404", "NoSuchBucket", "NotFound"
        }:
            continue
        raise

    # Explicit version IDs also remove old versions and delete markers.
    for page in s3.get_paginator("list_object_versions").paginate(
        Bucket=bucket,
        ExpectedBucketOwner=account,
    ):
        entries = page.get("Versions", []) + page.get("DeleteMarkers", [])
        objects = [
            {"Key": row["Key"], "VersionId": row["VersionId"]}
            for row in entries
        ]

        for start in range(0, len(objects), 1000):
            result = s3.delete_objects(
                Bucket=bucket,
                ExpectedBucketOwner=account,
                Delete={
                    "Objects": objects[start:start + 1000],
                    "Quiet": True,
                },
            )
            if result.get("Errors"):
                raise RuntimeError(
                    "Some bucket objects could not be deleted: "
                    + json.dumps(result["Errors"])
                )

    # Abort unfinished uploads belonging to this bucket.
    for page in s3.get_paginator("list_multipart_uploads").paginate(
        Bucket=bucket,
        ExpectedBucketOwner=account,
    ):
        for upload in page.get("Uploads", []):
            s3.abort_multipart_upload(
                Bucket=bucket,
                Key=upload["Key"],
                UploadId=upload["UploadId"],
                ExpectedBucketOwner=account,
            )

print("Requesting CloudFormation stack deletion.")
cfn.delete_stack(StackName=stack_id)

print("Waiting for deletion to complete.")
cfn.get_waiter("stack_delete_complete").wait(
    StackName=stack_id,
    WaiterConfig={"Delay": 10, "MaxAttempts": 120},
)

report = {
    "stack": stack_name,
    "stack_id": stack_id,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "stack_deletion_verified": True,
    "scope": "Stack-managed resources; external resources excluded.",
}
(out / "teardown-result.json").write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)
print("Stack deletion: PASS")
print("Report: out/teardown-result.json")
PY