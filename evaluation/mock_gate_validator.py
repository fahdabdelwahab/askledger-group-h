"""TEST DOUBLE (Voke): a copy of a parse-tree SQL validator used only by evaluation/mock_gate.py until Fahd's gate
(gate/validate_sql.py) is deployed. Never deployed; the real gate is Fahd's.
"""
"""R5: the SQL gate's validator. Pure Python (sqlglot), no AWS, so it is unit-tested locally
and runs unchanged inside Lambda.

The language model is untrusted: it may only *propose* SQL. This module decides, on a parsed
syntax tree (never on regular expressions), whether the statement may run as a given role:

  1. exactly one statement, parsed with the Trino (Athena) grammar
  2. read-only: the root is a query (SELECT / WITH ... SELECT / UNION ...) and no write, DDL or
     command node appears anywhere in the tree
  3. identifiers lower-cased (Athena is case-insensitive, even for quoted names), so
     "FULL_NAME" or Members cannot slip past the policy
  4. every real table (not a CTE) must be one the role may read, in the role's own database;
     other databases, the curated database, information_schema and system catalogs are refused
  5. columns resolved through aliases, CTEs, sub-queries and UNION legs (sqlglot qualify +
     scope analysis); SELECT * is expanded first, so a star that would expose a denied column
     is refused while COUNT(*) is not
  6. the teller may not filter on another branch_id (roles.yaml: other_branches: refuse)
  7. a row LIMIT no higher than max_rows is added or lowered
  8. every real table is rewritten to <role database>.<table>, so the query can only ever
     read the role's views

Returns a Decision dict: {"decision": "allow"|"block"|"error", "reason", "detail", "sql"}.
"error" = the statement is not a permission problem but cannot run (unknown column, parse
error), so the agent's repair loop should rewrite it; "block" = refused by policy.
"""
import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError, TokenError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

DIALECT = "trino"  # Athena engine v3 is Trino
FORBIDDEN_NODES = {
    "Insert", "Update", "Delete", "Drop", "Create", "Alter", "AlterTable", "Merge", "Command",
    "TruncateTable", "Use", "Set", "Describe", "Grant", "Revoke", "Copy", "LoadData", "Pragma",
    "Transaction", "Commit", "Rollback", "Kill", "Analyze", "Cache", "Uncache", "Refresh",
}
QUERY_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)
SYSTEM_SCHEMAS = {"information_schema", "system", "sys", "pg_catalog"}
BRANCH_COLUMNS = {"branch_id", "home_branch_id"}
MAX_SQL_CHARS = 20000


def _d(decision, reason, detail="", sql=None, **extra):
    out = {"decision": decision, "reason": reason, "detail": detail, "sql": sql}
    out.update(extra)
    return out


def _schema_for(policy):
    """sqlglot schema: every column of every table (not only the role's), so a denied column is
    recognised as existing-but-denied instead of 'unknown'."""
    return {t: {c: "VARCHAR" for c in cols} for t, cols in policy["all_columns"].items()}


def validate(sql, role, policy):
    if not isinstance(sql, str) or not sql.strip():
        return _d("block", "EMPTY_SQL", "no statement")
    if len(sql) > MAX_SQL_CHARS:
        return _d("block", "SQL_TOO_LONG", f"more than {MAX_SQL_CHARS} characters")
    r = policy["roles"].get(role)
    if r is None:
        return _d("block", "UNKNOWN_ROLE", f"role {role!r} is not in the policy")

    # 1. parse, one statement
    try:
        stmts = [s for s in sqlglot.parse(sql, read=DIALECT) if s is not None]
    except (ParseError, TokenError) as e:
        return _d("error", "PARSE_ERROR", str(e).splitlines()[0][:300])
    if len(stmts) != 1:
        return _d("block", "MULTIPLE_STATEMENTS", f"{len(stmts)} statements; exactly one is allowed")
    tree = stmts[0]

    # 2. read-only
    if not isinstance(tree, QUERY_ROOTS):
        return _d("block", "NOT_READ_ONLY", f"statement type {type(tree).__name__} is not a SELECT")
    for node in tree.walk():
        name = type(node).__name__
        if name in FORBIDDEN_NODES:
            return _d("block", "NOT_READ_ONLY", f"{name} inside the statement")

    # 3. lower-case every identifier (Athena treats quoted names case-insensitively too);
    #    refuse Athena's hidden columns ("$path", "$file_size", ...) which read file metadata
    for ident in tree.find_all(exp.Identifier):
        if ident.name.startswith("$"):
            return _d("block", "HIDDEN_COLUMN", f"{ident.name} is not allowed")
        ident.set("this", ident.name.lower())

    role_db = r["database"]
    allowed = r["tables"]                 # table -> allowed columns
    denied = r.get("denied_columns", {})  # table -> denied columns

    # 4a. database / catalog of every table reference, before qualify can touch them
    for t in tree.find_all(exp.Table):
        db, catalog = t.db.lower(), t.catalog.lower()
        if catalog and catalog != "awsdatacatalog":
            return _d("block", "CATALOG_NOT_ALLOWED", f"catalog {catalog}")
        if db in SYSTEM_SCHEMAS or t.name.lower() in SYSTEM_SCHEMAS:
            return _d("block", "SYSTEM_TABLE", f"{db + '.' if db else ''}{t.name}")
        if db and db != role_db:
            return _d("block", "DATABASE_NOT_ALLOWED", f"database {db}; this role reads only {role_db}")
        if db:
            t.set("db", None)  # resolved against the role database below
        if not isinstance(t.this, exp.Identifier):
            return _d("block", "TABLE_FUNCTION", f"table expression {t.this.sql()[:80]} is not allowed")

    # 5. resolve columns (expands *), then check every scope
    try:
        tree = qualify(tree, schema=_schema_for(policy), dialect=DIALECT, expand_stars=True,
                       validate_qualify_columns=True, identify=False, quote_identifiers=False)
    except OptimizeError as e:
        msg = str(e).splitlines()[0][:300]
        # an unknown table is a policy question first: is it a table this role has at all?
        return _d("error", "UNKNOWN_COLUMN_OR_TABLE", msg)

    real_tables = []
    touched = {}
    for scope in traverse_scope(tree):
        for alias, source in scope.sources.items():
            if isinstance(source, exp.Table):
                name = source.name.lower()
                if name not in policy["all_columns"]:
                    return _d("error", "UNKNOWN_TABLE", f"table {name} does not exist")
                if name not in allowed:
                    return _d("block", "TABLE_NOT_ALLOWED", f"role {role} may not read {name}")
                real_tables.append(source)
                touched.setdefault(name, set())
        for col in scope.columns:
            source = scope.sources.get(col.table)
            if isinstance(source, exp.Table):
                tname, cname = source.name.lower(), col.name.lower()
                touched.setdefault(tname, set()).add(cname)
                if cname in denied.get(tname, []) or cname not in allowed.get(tname, []):
                    return _d("block", "COLUMN_NOT_ALLOWED", f"role {role} may not read {tname}.{cname}")

    if not real_tables:
        return _d("block", "NO_TABLE", "the statement reads no table")

    # 6. teller: no filter on another branch
    own = r.get("own_branch_id")
    if own is not None and r.get("other_branches") == "refuse":
        for cmp in list(tree.find_all(exp.EQ)) + list(tree.find_all(exp.In)):
            cols = [c for c in cmp.find_all(exp.Column) if c.name.lower() in BRANCH_COLUMNS]
            if not cols:
                continue
            lits = [l for l in cmp.find_all(exp.Literal) if not l.is_string]
            if any(str(l.this) != str(own) for l in lits):
                return _d("block", "OTHER_BRANCH", f"a teller sees branch {own} only")

    # 7. pin every real table to the role's database (in place, before any copy is made)
    for t in real_tables:
        t.set("db", exp.to_identifier(role_db))

    # 8. row limit on the outermost query: add one, or lower one that is too high
    max_rows = int(policy.get("max_rows", 1000))
    limit = tree.args.get("limit")
    current = None
    if limit is not None:
        lit = limit.args.get("expression") or limit.this
        current = int(lit.this) if isinstance(lit, exp.Literal) and not lit.is_string else None
    if current is None or current > max_rows:
        tree = tree.limit(max_rows, copy=False)

    return _d("allow", "OK", "", sql=tree.sql(dialect="athena"),
              tables=sorted(touched), columns={t: sorted(c) for t, c in touched.items()})
