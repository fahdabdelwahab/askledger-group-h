import argparse
import json
from pathlib import Path

import sqlglot
import yaml
from sqlglot import exp
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import Scope, traverse_scope


ROOT = Path(__file__).resolve().parent.parent

# Required notes-table contracts from TEAM_CARD.md.
# These definitions do not create the notes tables in AWS.
NOTES_COLUMNS = {
    "advisor_notes": [
        "note_id", "member_key", "branch_id", "note_date",
        "channel", "author_role", "note_text",
    ],
    "note_insights": [
        "note_id", "member_key", "branch_id", "note_date",
        "channel", "sentiment", "fee_dispute", "fraud_concern",
        "financial_hardship", "attrition_risk",
    ],
}


class Blocked(ValueError):
    """A query that must not be executed."""
    pass


def load_config():
    policy = yaml.safe_load(
        (ROOT / "group_E/catalog/roles.yaml").read_text()
    )

    manifest = json.loads(
        (ROOT / "artifacts/warehouse_manifest.json").read_text()
    )

    schema = {
        table["name"].lower(): {
            column["Name"].lower(): column["Type"]
            for column in table["columns"]
        }
        for table in manifest["tables"]
    }

    for name, columns in NOTES_COLUMNS.items():
        schema.setdefault(name, {
            column: (
                "bigint"
                if column == "branch_id" or column in {
                    "fee_dispute",
                    "fraud_concern",
                    "financial_hardship",
                    "attrition_risk",
                }
                else "date"
                if column == "note_date"
                else "string"
            )
            for column in columns
        })

    prefix = manifest["database"].removesuffix("_curated")

    return policy, schema, prefix


def base_tables(expression):
    """Find physical tables, distinguishing them from CTE references."""
    found = {}

    for scope in traverse_scope(expression):
        for source in scope.sources.values():
            if isinstance(source, exp.Table):
                found[id(source)] = source

    return list(found.values())


def resolve_source(scope, alias):
    """Resolve a table alias, including correlated outer references."""
    current = scope

    while current is not None:
        if alias in current.sources:
            return current.sources[alias]

        current = current.parent

    return None


def validate_sql(sql, role, policy, schema, prefix):
    try:
        # 1. Validate the request and role.
        if (
            not isinstance(sql, str)
            or not sql.strip()
            or len(sql) > 20000
        ):
            raise Blocked(
                "SQL must be nonempty and at most 20000 characters"
            )

        if role not in policy["roles"]:
            raise Blocked("Unknown role")

        if "select" not in policy.get("statements_allowed", []):
            raise Blocked("SELECT is not enabled by policy")

        rules = policy["roles"][role]
        database = f"{prefix}_{role}"

        # 2. Parse exactly one read-only query.
        statements = [
            statement
            for statement in sqlglot.parse(sql, read="trino")
            if statement is not None
        ]

        if len(statements) != 1:
            raise Blocked("Exactly one statement is allowed")

        tree = normalize_identifiers(
            statements[0],
            dialect="trino",
        )

        query_types = (
            exp.Select,
            exp.Union,
            exp.Intersect,
            exp.Except,
        )

        if not isinstance(tree, query_types):
            raise Blocked("Only a read-only SELECT query is allowed")

        for node in tree.walk():
            if isinstance(node, (
                exp.DDL,
                exp.DML,
                exp.Command,
                exp.Into,
                exp.Lock,
                exp.Placeholder,
                exp.Parameter,
            )):
                raise Blocked("Unsupported or unsafe SQL construct")

            if isinstance(node, exp.Anonymous):
                raise Blocked("Unrecognised functions are not allowed")

            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise Blocked("Recursive queries are not supported")

            if (
                isinstance(node, exp.Table)
                and not isinstance(node.this, exp.Identifier)
            ):
                raise Blocked(
                    "Table functions and external sources are not allowed"
                )

        # 3. Load table and column permissions.
        allowed = {
            table.lower()
            for table in rules["tables"]
        }

        denied = {
            table.lower(): {
                column.lower()
                for column in columns
            }
            for table, columns in rules.get(
                "columns_denied", {}
            ).items()
        }

        # Recognise simple branch-equality rules from the supplied policy.
        branch_filters = {}

        for name, condition in rules.get("row_filter", {}).items():
            predicate = sqlglot.parse_one(condition, read="trino")

            if (
                isinstance(predicate, exp.EQ)
                and isinstance(predicate.this, exp.Column)
            ):
                value = predicate.expression

                if isinstance(value, exp.Literal) and value.is_int:
                    branch_filters[name.lower()] = (
                        predicate.this.name.lower(),
                        int(value.this),
                    )

        # 4. Resolve physical tables and CTE references.
        sources = base_tables(tree)
        all_nodes = {
            id(table)
            for table in tree.find_all(exp.Table)
        }
        known_nodes = {id(table) for table in sources}

        for scope in traverse_scope(tree):
            for _, (node, source) in scope.selected_sources.items():
                if (
                    isinstance(source, Scope)
                    and isinstance(node, exp.Table)
                ):
                    known_nodes.add(id(node))

        if all_nodes - known_nodes:
            raise Blocked("Unresolved data source")

        for table in sources:
            name = table.name.lower()

            if table.catalog or (
                table.db and table.db.lower() != database
            ):
                raise Blocked(
                    "Other databases and catalogs are not allowed"
                )

            if name not in allowed or name not in schema:
                raise Blocked(f"Table not allowed: {name}")

            if table.args.get("pivots") or table.args.get("version"):
                raise Blocked("Unsupported table modifier")

            table.set("db", None)
            table.set("catalog", None)

        # 5. Resolve columns and expand SELECT *.
        # Use the full schema so restricted columns cause a block.
        tree = qualify(
            tree,
            dialect="trino",
            schema=schema,
            validate_qualify_columns=True,
        )

        for scope in traverse_scope(tree):
            for column in scope.columns:
                source = resolve_source(scope, column.table)

                if isinstance(source, exp.Table):
                    name = source.name.lower()
                    col = column.name.lower()

                    if col not in schema[name]:
                        raise Blocked("Unknown column")

                    if col in denied.get(name, set()):
                        raise Blocked(
                            f"Column not allowed: {name}.{col}"
                        )

                    if (
                        name in branch_filters
                        and rules.get("other_branches") == "refuse"
                    ):
                        branch_column, own_branch = branch_filters[name]
                        parent = column.parent

                        if (
                            col == branch_column
                            and isinstance(parent, exp.EQ)
                        ):
                            other = (
                                parent.expression
                                if parent.this is column
                                else parent.this
                            )

                            if (
                                isinstance(other, exp.Literal)
                                and other.is_int
                                and int(other.this) != own_branch
                            ):
                                raise Blocked(
                                    "Another branch was explicitly requested"
                                )

                elif not isinstance(source, Scope):
                    raise Blocked("Unresolved column source")

        # COUNT(*) is allowed; unresolved row-expanding stars are blocked.
        for star in tree.find_all(exp.Star):
            if not isinstance(star.parent, exp.Count):
                raise Blocked("Unresolved wildcard or row access")

        # 6. Enforce the maximum returned-row limit.
        maximum = int(policy["max_rows_returned"])

        if maximum < 1:
            raise Blocked("Invalid row-limit policy")

        limit = tree.args.get("limit")

        if limit is not None and not isinstance(limit, exp.Limit):
            raise Blocked("Use LIMIT rather than FETCH")

        quantity = (
            limit.expression
            if isinstance(limit, exp.Limit)
            else None
        )

        if quantity is not None:
            if (
                not isinstance(quantity, exp.Literal)
                or not quantity.is_int
            ):
                raise Blocked("LIMIT must be a nonnegative integer")

            requested = int(quantity.this)

            if requested < 0:
                raise Blocked("Negative LIMIT is not allowed")

            maximum = min(maximum, requested)

        tree.set(
            "limit",
            exp.Limit(expression=exp.Literal.number(maximum)),
        )

        # 7. Target role views instead of the curated database.
        for table in base_tables(tree):
            table.set(
                "db",
                exp.to_identifier(database, quoted=True),
            )

        for node in tree.walk():
            node.comments = None

        return {
            "decision": "allow",
            "reason": "Validated for execution against role views",
            "database": database,
            "max_rows": maximum,
            "sql": tree.sql(dialect="trino"),
        }

    except Blocked as error:
        return {
            "decision": "block",
            "reason": str(error),
        }

    except Exception:
        # Fail closed: unresolved SQL must not reach execution.
        return {
            "decision": "block",
            "reason": "SQL could not be safely parsed or resolved",
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", required=True)
    parser.add_argument("--sql", required=True)
    args = parser.parse_args()

    policy, schema, prefix = load_config()

    result = validate_sql(
        args.sql,
        args.role,
        policy,
        schema,
        prefix,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()