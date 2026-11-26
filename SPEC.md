# SPEC — Pre-release review gates G1–G12 (normative)

Status: written 2026-11-26 as the machine-readable companion to `vectors_v5.json`.
Purpose: give a **second implementer** everything needed to build an independent
verifier, so interoperability can be tested against data instead of against our
code.

Keywords MUST / MUST NOT / SHOULD follow RFC 2119.

## 0. Inputs

A verifier consumes:

1. `vectors_v5.json` — schema `conformance-vectors/v1`
2. A *record*: one ledger row plus the files it points at.

A **record** is a JSON object. `record.universe` is an integer > 0 or absent.
`record.gates` maps gate-slot names `S1…S11` to an object
`{verdict, denominator, checked, evidence}`; `verdict` ∈ {`PASS`,`FAIL`,`N/A`,`NOT RUN`,`EXEMPT-BY-L3`}.
`evidence` is a path relative to the record directory, or empty.

**Denominator rule (used by every gate that cites one).** A slot *has a denominator*
iff `denominator` is an integer, `> 0`, and `checked == denominator`.

**New-item rule (normative, added 2026-11-27).** A record may carry
`created_at` (ISO-8601 string, any precision). A record is a **new item** iff
either `record.id` or `record.created_at` yields a `YYYYMMDD` date that is
`>= 2026-11-27` — the **later** of the two wins, not the earlier.

Rationale: before this rule, only the date embedded in `record.id` counted. An
item created on 2026-11-27 but named `OUT-20261126-01` therefore fell back to
the legacy rules (full-text owner scan, no `recomputation_source`), and nothing
turned red. Naming was an undocumented bypass. A verifier MUST read
`created_at` for this decision and MUST NOT let a back-dated id downgrade a
record.

## 1. Gate definitions

**G1 — expert, independent, final review.**
MUST be true iff all of: `S1.verdict == PASS` and S1 has a denominator;
(`S10.verdict == PASS`) or (`S10.verdict == "EXEMPT-BY-L3"` and `record.l3_authorization` is non-empty);
`S11.verdict ∈ {PASS, EXEMPT-BY-L3}`.

**G2 — process followed with owner authorisation.**
MUST be true iff: `S2.verdict == PASS`, S2 has a denominator, `record.authorization` is non-empty.

**G3 — competitor research, including where we lose.**
Read the file at `S3.evidence` as text (`T3`). MUST be true iff: `S3.verdict == PASS`,
S3 has a denominator, `T3` non-empty, `T3` contains at least one of
{`不如`,`落后`,`0 分`,`缺口`,`实况`,`不遮掩`} on **≥ 2 distinct lines**,
`T3` contains `最好`, `T3` contains **≥ 8 distinct http(s) URLs**, and `T3` contains
a `YYYY-MM-DD` date no older than 60 days.

**G4 — red team landed a hit and fixed it.**
Load JSON at `S4.evidence`. Accept either shape: top-level `S4`, or `gates.S4`, or the
object itself. Counts: `attacks`/`cases`, `hits_fixed`/`hits`, `fixed`.
MUST be true iff: `S4.verdict == PASS`, S4 has a denominator, JSON loaded,
`cases ≥ 3`, `hits ≥ 1`, `fixed ≥ 1`.

**G5 — an unrelated person ran it; evidence is not self-certifying.**

Read `S9.evidence` as text (`T9`). MUST be true iff: `S5.verdict == PASS` and S5 has a
denominator; `S9.verdict == PASS`; S9 has a denominator; `T9` is non-empty; and the
**owner scan** below does not fire.

The owner scan has two modes, chosen by whether the record id contains a date
`≥ 2026-11-27` (`new`) or not (`legacy`):

- **legacy**: `T9` MUST NOT contain any owner account string
  (`zhaoxinghua09-cell`, `LGD-Eval`, `stevenzhao07`, case-insensitive), anywhere.
- **new**: if `T9` parses as a JSON object, the scan is **field-scoped**:

  1. *identity fields* — `relationship`, `relationship_source`, `runner`, `runner_name`,
     `runner_account`, `reviewer`, `self_description`, `identity` — MUST NOT contain an
     owner account string. (A receipt that says "I am the owner's advisor" is self-certifying.)
  2. *hosting fields* — `recomputation_source`, `receipt_url`, `report_url`, `archive_url`,
     `hosted_at`, `evidence_url` — MUST NOT contain an owner account string.
     (A recomputation trace stored in the owner's own repository is the owner vouching for itself.)
  3. *material fields* — `commands`, `results`, `repos`, `per_repo`, `clone_source`, `url`,
     `repo`, `material_url`, `git_exe` — are **EXEMPT**. They name the artefact under test, so a
     compliant receipt necessarily contains `git clone https://github.com/<owner>/...`.
  4. `relationship ∈ {none, unrelated, no-relation}` and `relationship_source` is a string
     starting `http`.
  5. `recomputation_source` is a string starting `http` and contains no owner account string.

  If `T9` is not a JSON object, the whole-text scan of `legacy` applies and G5 MUST be false
  when it fires.

*Rationale.* An earlier draft scanned the whole receipt text for owner accounts. That made the
gate unsatisfiable: an honest outsider must record the clone URL, so writing the truth failed the
gate, and deleting the command destroyed reproducibility. The field split keeps "who am I" and
"where is the trace stored" separable from "what did I test".

**G6 — external AI from a different vendor found something.**
Concatenate the text and, if JSON, the serialised JSON at `S6.evidence` (`B6`).
Vendor of a model string = the substring before the first `/`, lowercased, else the first word.
MUST be true iff: `S6.verdict == PASS`, S6 has a denominator,
`vendor(record.S6_model) != vendor(record.S1_model)`, `B6` non-empty,
`B6` contains at least one of {`FAIL`,`failed`,`FAILED`,`overstatement`,`不可验`,`部分`,`partly`,`不成立`,`不正确`,`缺口`,`失败`}.

**G7 — every citation resolves, content matched, anchors checked, full coverage.**
Load `S7.evidence` as JSON with `rows` (or `links`). For every row, all MUST hold:
`verdict == PASS`; `status` (alias `http_status`,`html_status`) is `200` or absent;
`checked_at` (alias `at`, or document-level `checked_at`/`at`) present;
`content_matched` (alias `matched`,`marker_found`) is `true`;
if `url` contains `#`, `anchor_ok` MUST be `true`.
If the document declares `doc`, every http(s) URL in that file (fragment stripped) MUST appear
in the rows. Otherwise the record MUST NOT pass.

**G8 — visualisation self-contained.**
Read `record.viz` as HTML. Count: external loads = occurrences of `src=` + `<img` +
`href="http` + `url(http`; `svg` = count of `<svg`; `aria` = count of `aria-label=`.
MUST be true iff `S8.verdict == PASS` and `external == 0`, `svg ≥ 3`, a non-empty `<title>`,
`aria ≥ svg`, and the text contains one of {`数据来源`,`数据源`,`生成时间`,`generated`}.
OR `S8.verdict == "N/A"` and `record.na_reasons.S8` is non-empty.

**G9 — anonymously reachable.**
Load `external_<record.id>.json`. MUST be true iff: `anonymous` truthy, `steps` is an integer
`> 0`, `steps_rc0 == steps`, and `checked_at` (or `at`) present. If `record.type == "repo"`,
additionally `commit`, `clone_source`, `runner` non-empty and `runner_collaborator is False`.
If no such file exists and `record.type == "email"`, G9 is EXEMPT (true) — record the exemption.

**G10 — denominators equal the declared universe, in the material domain only.**

MUST be true iff all of:

1. `record.universe` is an integer `> 0`;
2. `S5`, `S6`, `S7`, `S9` each have a denominator (integer `> 0`, `checked == denominator`)
   **and** each carries a `scope` (or `note`) string of **length ≥ 6** saying what that
   denominator counts — a bare number MUST NOT pass;
3. `S7.denominator == universe` (the material/citation domain is the one bound to the public
   claim of "we checked all of them");
4. where `S7` evidence is JSON with a list `items` or `rows`, `len(list) == S7.denominator`;
5. for records whose id contains a date `≥ 2026-11-27`, `record.universe_domains` MUST be present;
   for older records it is optional. When present, it MUST be a non-empty object whose keys are a subset of
   {`S5`,`S6`,`S7`,`S9`}, each value an integer `> 0`, and each slot's `denominator` MUST equal its
   declared value. A declared value that is not a positive integer, or that does not match the
   denominator actually used, MUST fail G10.

*Why an explicit per-domain declaration.* "Full coverage" cannot mean one number: use cases run,
   external vendors consulted and reachability steps probed have different full sets (observed:
   1,120 / 4 / 7 while the material domain was 45). Binding all of them to `universe` is arithmetically
   impossible; leaving them undeclared lets "we ran three of them" read as "we ran all". The field makes
   the claimed full set explicit per domain, and the denominator must meet it.

*Rationale.* The four slots count different things — use cases run, external AI vendors
consulted, citations resolved, reachability steps probed (observed in practice: 1,120 / 4 / 45 / 7).
Demanding that all four equal one number is arithmetically impossible and would fail every
compliant record; demanding only that each slot state its own scope prevents denominators from
being written large while nothing is named.

**G11 — sign-off bound to artefacts by hash.**
Load `expert/<record.id>.json`. MUST be true iff: `reviewer` non-empty, `independent is True`,
`sequence` contains all of {`调研`,`红队`,`外人实跑`,`外部AI`,`可视化`,`引用直达`},
`signed_at` matches `^20\d\d-\d\d-\d\d`, `artifacts` is a non-empty map, and for every
`rel → expected`, the file exists and `sha256(bytes)[:16] == str(expected)[:16]`.

**G12 — reproducible by a stranger.**
If `record.type != "repo"`, EXEMPT (true). Else load `external_<record.id>.json` and require:
`commands` is a list with ≥ 1 non-empty entry; `checked_at` ≤ 30 days old;
`commit` and `clone_source` non-empty; `runner_collaborator is False`.

## 2. Byte and line-ending rule (normative, new)

`sha256` in G11 MUST be computed over **bytes exactly as stored**.
Producers MUST write artefact files with **LF** line endings and MUST NOT rely on
"the same text will hash the same elsewhere": on Windows, a text-mode write turns
`\n` into `\r\n` and the digest changes (observed: 12 of 13 vectors showed a false
G11 red for this reason).

A verifier SHOULD report which of these two it observed:
`BYTES_MATCH` or `BYTES_MISMATCH_LINE_ENDINGS` (detected by comparing the file re-encoded
with LF). Reporting the second as a plain `FAIL` without naming the cause is a defect.

## 3. Vector semantics

`vectors_v5.json#vectors[]` entries carry `id`, `kind` ∈ {`positive`,`negative`},
`gate` (null for positive), `row` (the record), `files` (relative path → file content),
`must_fail` (a list of gate names that MUST evaluate false; empty for positive).
The negative vector for `G5` targets clause 2 of the new-mode owner scan (a trace hosted
in the owner's own repository), not the presence of a clone URL in `commands`.

A conforming verifier MUST: materialise `files` byte-exactly; evaluate the 12 gates;
report for each vector whether `must_fail` was honoured; treat additional gates failing
("collateral") as information, not as vector failure — but MUST print them.

## 4. What this spec does not buy

A second implementation matching this spec proves the **expectations are expressible as data**.
It does not prove the gates are *good*, and it does not prove any record is correct.
