import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "infra" / "template.yaml"
SCHEMAS = ROOT / "artifacts" / "warehouse_schema.json"

BEGIN = "  # BEGIN GENERATED WAREHOUSE TABLES"
END = "  # END GENERATED WAREHOUSE TABLES"


def glue_type(arrow_type):
    simple = {
        "int64": "bigint",
        "string": "string",
        "date32[day]": "date",
    }

    if arrow_type in simple:
        return simple[arrow_type]

    match = re.fullmatch(
        r"decimal128\((\d+),\s*(\d+)\)",
        arrow_type,
    )

    if match:
        return f"decimal({match[1]},{match[2]})"

    raise ValueError(f"Unsupported column type: {arrow_type}")


def main():
    schemas = json.loads(SCHEMAS.read_text())
    expected = json.loads(
        (ROOT / "group_H" / "dev_checks.json").read_text()
    )["rows"]

    if set(schemas) != set(expected):
        raise ValueError("Schema must contain all ten expected tables")

    lines = [BEGIN]

    for name, columns in schemas.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(f"Invalid table name: {name}")

        logical_id = (
            "Warehouse"
            + "".join(part.title() for part in name.split("_"))
            + "Table"
        )

        lines.extend([
            f"  {logical_id}:",
            "    Type: AWS::Glue::Table",
            "    Properties:",
            "      CatalogId: !Ref AWS::AccountId",
            "      DatabaseName: !Ref WarehouseDatabase",
            "      TableInput:",
            f"        Name: {name}",
            "        TableType: EXTERNAL_TABLE",
            "        Parameters:",
            "          classification: parquet",
            '          EXTERNAL: "TRUE"',
            "        PartitionKeys: []",
            "        StorageDescriptor:",
            f'          Location: !Sub "s3://${{DataBucket}}/curated/{name}/"',
            "          InputFormat: org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
            "          OutputFormat: org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
            "          Compressed: true",
            "          SerdeInfo:",
            "            SerializationLibrary: org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe",
            "          Columns:",
        ])

        for column in columns:
            lines.extend([
                "            - Name: " + json.dumps(column["name"]),
                "              Type: " + json.dumps(
                    glue_type(column["arrow_type"])
                ),
            ])

        lines.append("")

    lines.append(END)
    block = "\n".join(lines)
    original = TEMPLATE.read_text()

    if BEGIN in original:
        start = original.index(BEGIN)
        finish = original.index(END, start) + len(END)
        updated = original[:start] + block + original[finish:]
    else:
        marker = "\nOutputs:\n"

        if original.count(marker) != 1:
            raise ValueError("Expected one top-level Outputs section")

        updated = original.replace(
            marker,
            "\n" + block + "\n" + marker,
            1,
        )

    if updated != original:
        backup = ROOT / "out" / "template.before_glue_tables.yaml"
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_text(original)
        TEMPLATE.write_text(updated)

    print(
        f"Generated {len(schemas)} Glue table definitions "
        f"in {TEMPLATE}"
    )
    print("Local template updated. Deploy it to create the AWS tables.")


if __name__ == "__main__":
    main()