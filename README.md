# Conformance vectors for the pre-release review gates (v5)

[![conformance vectors](https://github.com/zhaoxinghua09-cell/lgd-conformance-vectors/actions/workflows/verify.yml/badge.svg)](https://github.com/zhaoxinghua09-cell/lgd-conformance-vectors/actions/workflows/verify.yml)

MIT licensed. Python ≥ 3.11, standard library only.

A two-sided vector set for twelve review gates (G1–G12) that must be answered
before any material leaves this workspace for an international standards body.

**Two-sided** means: one vector must pass every gate, and each gate has one
vector that must fail it. A suite that can only say "fail" is not a conformance
suite — it is a wish.

## Quickstart

```bash
# nothing to install: standard library only
python run_vectors.py            # uses vectors_v5.json next to this file
```

Expected output — 14 vectors, 0 unexpected:

```
向量       门      期望        结果
V-P00    全部     全过        符合
V-N01    G1     判红        符合
...
14 条向量，不符 0 条
```

Exit code 0 when every vector behaves as declared, 1 otherwise.

## What is in here

| File | Role |
|---|---|
| `vectors_v5.json` | The contract. 14 vectors, each carrying its own fixture files inline. |
| `run_vectors.py` | Runner: materialises a vector into a temp dir, runs the checker, compares declared expectation with actual verdicts. |
| `standards_check_v5.py` | The reference checker these vectors were written against. |

Each vector declares `must_fail` (a gate name) or `must_fail: []` for the
positive vector. **The expectations are data, not code** — an independent
implementation can consume the same file and be compared against it.

## Gates

| Gate | Question |
|---|---|
| G1 | Which expert reviewed it, and was that expert independent? |
| G2 | Was the process followed, and is the owner's authorisation on record? |
| G3 | Was competitor research actually done, including where we lose? |
| G4 | Did red-teaming land at least one hit, and was it fixed? |
| G5 | Did someone unrelated to the owner run it, with evidence that does not name the owner's accounts? |
| G6 | Did an external AI from a *different* vendor find something? |
| G7 | Does every cited link resolve, with content matched and anchors checked? |
| G8 | Is the visualisation self-contained (≥3 figures, no external loads)? |
| G9 | Is the material anonymously reachable? |
| G10 | Does every denominator equal the declared universe? |
| G11 | Is the sign-off bound to the artefacts by hash? |
| G12 | Can a stranger reproduce it from the recorded commands? |

## Portability (this was a real bug, found by the badge)

The first public run of `verify.yml` was green on `ubuntu-latest` and
`macos-latest` and **red on both `windows-latest` jobs**:

```
UnicodeEncodeError: 'charmap' codec can't encode characters in position 0-1
```

The runner and the checker print Chinese gate labels; a stock Windows console
uses `cp1252`/`cp936`, which cannot encode them. Publishing it without noticing
would have meant "works on my machine" dressed as a conformance suite.

Fixed by forcing UTF-8 on the output streams in `run_vectors.py`,
`standards_check_v5.py` and `verify_from_spec.py`, and by passing
`PYTHONIOENCODING=utf-8` / `PYTHONUTF8=1` to the checker subprocess.
No `PYTHONIOENCODING` needs to be set by you — running `python run_vectors.py`
on a bare Windows box is enough.

## Known trap: line endings change the hash

`G11` compares the SHA-256 of an artefact file against the value in the
sign-off. On Windows, writing text with Python's default `write_text` turns
`\n` into `\r\n`, so the same text produces a **different digest on a different
machine**. That is not the producer's bug — it is a byte-canonicalisation hole
in any judge that compares "text" instead of "bytes".

This runner writes fixture bytes explicitly to sidestep it. **If you produce
artefacts for G11, pin the line endings (LF) and say so in your record.**
(In the first run of this suite, 12 of 13 vectors showed a false `G11` red for
exactly this reason.)

## If you write a third implementation

`SPEC.md` is the normative text. `vectors_v5.json` carries the expectations as
data, so **any** implementation can be compared against it: materialise the
fixtures byte-exactly, evaluate the twelve gates, print whether `must_fail` was
honoured, and print any collateral reds.

`verify_from_spec.py` is a second implementation written from `SPEC.md` alone
(same author, so not independent by itself: it tests whether the spec is
sufficient, not whether the gates are good). It agrees with all 13 vectors.

If you build another one, run it against this file and post the result — a
disagreement is a bug in the spec, and we would rather learn that from you.

## Honest scope

- One implementation (this checker) plus declared expectations. **This does not
  by itself establish interoperability.** Interoperability would need a second
  implementation written independently that matches the same `must_fail` data.
- The vectors describe *our* gates. They are not a general-purpose standard.
- Passing these vectors says nothing about whether the material is *correct* —
  only that the review record is shaped the way the gates require.
- No adoption claim: at the time of writing, no external project depends on this
  suite.


## 本版（v5）与 v4 的三处差别

1. **新件必须给出外人托管的复跑留痕。** `S9` 收据须含 `recomputation_source`，
   且该地址不得落在作者三个账号下。合规外人收据必然记录
   `git clone https://github.com/<owner>/...`，所以该字段只扫"托管位置"，不扫命令文本。
2. **各门必须写明 scope。** `S5/S6/S7/S9` 的分母各数的是不同东西（用例数 / AI 家数 /
   引用条数 / 可及步数），只写数字不写"数的是什么"→ 判红。这一步是为了防分母随手写大。
3. **G5 负向量换了攻击点。** v4 里它靠"证据文本里出现作者账号"判红；v5 里攻击点改为
   "把复跑留痕托管在作者自家仓"——前者会把诚实收据一起判红，后者才真的是自证。

`python run_vectors.py` 期望：14 条向量，不符 0 条。

## License

MIT — see `LICENSE`. You may copy the vectors, the runner and the reference
checker into your own pipeline; attribution is welcome but not required.

## Status of the badge

The badge above is the GitHub Actions status of `verify.yml` in this repository,
i.e. it is recomputed by GitHub on every push, on three operating systems and
two Python versions. It is not a hand-maintained number.

### V-N13 — the back-dated name (added 2026-11-27)

`V-N13` is a record whose id says `2026-11-26` while `created_at` says
`2026-11-27`, with no `recomputation_source` and no `universe_domains`.

- Under the old rule (id date only) it was judged as a **legacy** item: `G5`
  green, `G10` green — a new item could escape the new requirements simply by
  being named yesterday.
- Under the current rule (`id` **or** `created_at`, later wins) it MUST fail
  `G5`.

Measured: the pre-fix checker scores 13/14 on this set (`V-N13` fails to be
caught); the current checker scores 14/14. That difference is the whole point
of keeping the vector.

