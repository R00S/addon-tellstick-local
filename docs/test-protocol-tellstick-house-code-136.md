# Test protocol — issue #136 house code validation (PR #137)

- **Reviewer:** fresh reviewer, did not build this.
- **Use case:** `use-cases/tellstick-house-code-136.md` (U1, status agreed 2026-12-27).
- **Spec:** `KRAVSPEC-tellstick-house-code-136.md` (AC1–AC25).
- **Build under test:** `R00S/addon-tellstick-local#137`, branch
  `fix/issue-136-house-code-range`, commits `76dfee5`, `f4d63e5`, `d0b3385`
  (detached checkout of `d0b3385`).
- **Date:** 2026-12-27.
- **Verdict:** Round 1: PASS for AC1–AC24; AC25 NOT RUN (no real ZNet hardware).
  Round 2: build PASS; spec consistency FAIL for AC2, AC3 and AC5 because
  the spec still has the old text. AC25 NOT RUN.   Round 3 (spec only): AC2,
  AC3, AC5 PASS; AC11 FAIL against the updated spec because the params
  description still says "The house code is a number box" for widgets with
  no house field.   Round 4 (commit e516b43): AC11 PASS; AC1–AC24 PASS. AC25 PASS on real
  ZNet, carried from the documented hardware test in
  `docs/ac25-real-znet-2026-12-28.md` (2026-12-28), not rerun in this
  round. Verdict: PASS for AC1 to AC25, ready for merge and dev release.
  See the Round 4 section at the end.

## Scope and method

- Read the use case, the spec, all three commits and the full PR diff against
  `main` (`f8f9b2f`). PR diff is 12 files: `config_flow.py`, `strings.json`,
  `translations/en.json`, `manifest.json`, their rootfs mirrors, `docs/USER_GUIDE.md`,
  `docs/main-4.0.1.x.md`, `tellsticklive/CHANGELOG.md`,
  `tests/test_house_code_validation.py`. No other file changed. The use case
  and spec are not in the repository and are not touched by the PR.
- Real test environment: Python 3.14.11 (uv), `homeassistant==2026.5.0`,
  `rf-protocols==2.2.0` (the real `homeassistant.components.radio_frequency`
  module, no stub), `pyflakes`. `homeassistant.components.radio_frequency`
  imports cleanly (`rf ok`).
- Ran `tests/test_ha_integration.py`, `tests/test_house_code_validation.py`,
  `tests/test_net_protocol_encoding.py` and `pyflakes`. Ran extra probes of the
  five add flows and of `_validate_house_code`/`async_step_params`.
- No production Home Assistant, TV, Zigbee or VACA setting was touched.
- Method note with source tags is at the end.

| AC | Use case | What I did | Device / method | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC1 | U1 grundflöde | Ran the new unit test and a direct `_validate_house_code` probe for comen 4787719/16777215 and arctech self-learning 33417031/67108863; checked storage of a valid comen code. **Finding F1:** spec line 302 lists 18495605 as a "valid comen code", but 18495605 > 16777215 and is rejected for comen (`['house_out_of_range', 'comen_too_large']`); the test (lines 72–74) correctly tests it as arctech self-learning, where it passes. | Host venv, real HA 2026.5.0; `tests/test_house_code_validation.py`; direct probe | PASS (spec defect F1) | `WIDGET_PARAMS[17]` max 16777215 (`const.py:424-428`); probe: comen 18495605 → `['house_out_of_range','comen_too_large']`, arctech 8 18495605 → `[]`; test log: `[PASS] comen accepts 4787719`, `[PASS] arctech self-learning accepts 18495605`; probe async_step_params comen 4787719 → accepted `{'house': '4787719','unit': '1'}` |
| AC2 | U1 alternativ 1 | Unit test: comen 1 and 16777215 accepted, 0 and 16777216 return `['house_out_of_range','comen_too_large']`. | Host venv, real HA; unit test + probe | PASS | `tests/test_house_code_validation.py` lines 68–90; full log `ALL TESTS PASSED`; probe comen 17 0 → `['house_out_of_range','comen_too_large']` |
| AC3 | U1 alternativ 1 | Unit test and probe: arctech widget 8 accepts 1 and 67108863; 0 and 67108864 return `['house_out_of_range','arctech_too_large']`. | Host venv, real HA; unit test + probe | PASS | Test lines 68–90; probe arctech 8 0 → `['house_out_of_range','arctech_too_large']`; `async_step_params` for 67108864 returns errors `{'house':'house_out_of_range','base':'arctech_too_large'}` |
| AC4 | U1 grundflöde | Checked `_encode_comen_command()` source and ran test; `net_client.py` is not in the PR diff. | Host venv, real HA; unit test + source read | PASS | Test: `[PASS] comen transform stays (house << 2) + 2: ... house=19150878` for house 4787719; `net_client.py:1352` `transformed_house = (house_int << 2) + 2`; `git diff --name-only main...HEAD` has no `net_client.py` |
| AC5 | U1 alternativ 1 | Parsed `strings.json`, `translations/en.json` and both rootfs mirrors; compared exact texts; diffed mirrors. | Host venv, real HA; JSON parse + diff + unit test | PASS | All four files have the three keys under `config_subentries.device.error` with the D3/Q2/Q3 texts; `diff` source/mirror empty; test `[PASS] strings.json error ... matches` and `[PASS] en.json error ... matches` |
| AC6 | U1 alternativ 1 | Called `async_step_params()` with comen widget 17, house 53656497, unit 1. | Host venv, real HA; flow probe + unit test 3b | PASS | Returns errors `{'house':'house_out_of_range','base':'comen_too_large'}`; placeholders `protocol=comen, min=1, max=16777215, house_range='1 to 16777215'`; `_accept_params` not called; no `Value ... is too large` string in code or strings |
| AC7 | U1 alternativ 1 | Called `async_step_params()` with arctech widget 8, house 67108864. | Host venv, real HA; flow probe + unit test 3b | PASS | Errors `{'house':'house_out_of_range','base':'arctech_too_large'}`; placeholders `protocol=arctech, min=1, max=67108863`; `_accept_params` not called |
| AC8 | U1 alternativ 1 | Probe and unit test: everflourish widget 11, house 16384. | Host venv, real HA; flow probe + unit test | PASS | Probe: errors `{'house':'house_out_of_range'}`, placeholder `protocol=everflourish`, `house_range='0 to 16383'`; no extra hint key |
| AC9 | U1 alternativ 1 | Unit test loops over every `WIDGET_PARAMS` int house spec at min, min−1, max, max+1; source read of `_validate_house_code`. | Host venv, real HA; unit test | PASS | `_house_spec()` reads `WIDGET_PARAMS` (`config_flow.py:314-321`); test `[PASS] widget <n> range comes from WIDGET_PARAMS` for all int house widgets |
| AC10 | U1 alternativ 1 | Inspected `_build_params_schema` and ran unit test on selector config; probe of a value above protocol max reaching `async_step_params`. | Host venv, real HA; unit test + flow probe | PASS | `config_flow.py:391-401` NumberSelector BOX min 1 max 999999999 step 1; test `house selector is a number box` and `1 to 999999999` PASS; `unit selector stays a slider` PASS; 53656497 reached handler and got plain error |
| AC11 | U1 grundflöde | Checked `params` description in both translation files and rootfs mirrors; checked `_house_range_text` output for comen, arctech, everflourish; checked placeholders passed to `async_show_form`. | Host venv, real HA; JSON read + unit test | PASS | Description at line 384 has `The house code is a number box ... House code range: **{house_range}**`; no "Numeric fields are sliders"; `_house_range_text(17)='1 to 16777215'`, `(8)='1 to 67108863'`, `(11)='0 to 16383'`; placeholders include `house_range`. Wording findings F3/F4 |
| AC12 | U1 alternativ 1 | Searched the three new error strings for "Duo", "Net v1", "button"; checked flow returns only form errors, no menu/shortcut. | Host venv, real HA; grep + flow source | PASS | No match for Duo/Net v1/button in the three keys; `async_step_params` returns `async_show_form(step_id="params", errors=...)`. Wording finding F2 on "(TellStick native, unit-1 fix)" |
| AC13 | U1 alternativ 1 | Probed all five flow steps (`by_brand`, `by_protocol`, `by_protocol_raw`, `by_protocol_native`, `by_protocol_native_nofix`) with a comen label and house 53656497; checked only one house validation call exists. | Host venv, real HA; five flow probes + grep | PASS | All five return errors `{'house':'house_out_of_range','base':'comen_too_large'}` and placeholder `protocol='comen'`; all five call `return await self.async_step_params()` (`config_flow.py:3124,3178,3229,3269,3308`); `_validate_house_code` has one caller (`config_flow.py:3377`); no separate house check exists |
| AC14 | U1 alternativ 4 | Diff against `main` and unit test range table. | git diff + unit test | PASS | `const.py` not in PR diff; test `[PASS] WIDGET_PARAMS house ranges are unchanged` for widgets 5,8,9,10,11,12,14,15,16,17,18,19 |
| AC15 | U1 alternativ 4 | Probe: 4787719 comen; 18495605, 33417031, 11184859 arctech self-learning, unit 1. | Host venv, real HA; flow probe | PASS | Probe: comen 17 4787719 accepted `{'house':'4787719','unit':'1'}`; arctech 8 18495605/33417031/11184859 all accepted unchanged with unit 1 |
| AC16 | U1 alternativ 4 | Checked PR diff for stored device shape, UID, unit-1 code. | git diff + source read | PASS | PR diff touches no file that builds device records, UIDs, or unit-1 handling (`__init__.py`, `net_client.py`, `const.py`, `entity.py`, `switch.py` not in diff); `_accept_params` (`config_flow.py:3425-3436`) is unchanged |
| AC17 | U1 alternativ 1 | Read USER_GUIDE §16 "House code ranges" and compared table with `WIDGET_PARAMS`; ran unit test. | Source read + unit test | PASS | `docs/USER_GUIDE.md:1124-1157`: table covers comen 1..16777215, arctech self-learning 1..67108863 and every other widget (counts checked: Luxorparts 24/280 pairs, `const.py:309-320`); comen → arctech self-learning guidance present; test `section 16 lists comen and arctech self-learning ranges` PASS |
| AC18 | U1 alternativ 2 (dimmer) | Read §16 dimmer sections. | Source read + unit test | PASS | `docs/USER_GUIDE.md:1157-1171`: ZNet/Net v2 arctech dimmer reaches full brightness only; real dimming needs Duo or Net v1; test `section 16 states the ZNet dimmer limit` PASS |
| AC19 | U1 alternativ 1 | Read §17 sub-steps added in `f4d63e5`. | Source read + unit test | PASS | `docs/USER_GUIDE.md:1319-1332`: find protocol/house/unit in Telldus Live, pick same protocol, use message/§16 table, move to arctech self-learning switch or dimmer, old code stays; test `section 17 explains a too-large Telldus Live code` PASS |
| AC20 | all | Unit test extracts every `docs/USER_GUIDE.md#...` anchor from both JSON files and checks headings; also checked the two new internal links in USER_GUIDE. | Host venv, real HA; unit test + grep | PASS | Tests `[PASS] strings.json user guide anchors resolve: missing=[]` and `[PASS] en.json ... missing=[]`; `#house-code-ranges` (line 1124) and `#17-migrating-from-the-old-add-on-with-telldus-live` (line 1310) exist |
| AC21 | all | Ran `tests/test_ha_integration.py`, `tests/test_house_code_validation.py`, `tests/test_net_protocol_encoding.py`, `pyflakes custom_components/tellstick_local/config_flow.py tests/test_house_code_validation.py` in Python 3.14.11 with HA 2026.5.0 + rf-protocols 2.2.0. | Host venv, real HA 2026.5.0, real radio_frequency module | PASS | `test_ha_integration.py` exit 0, `ALL TESTS PASSED` (integration TellStick Local v4.0.1.8, config_flow import, user flow, Hassio discovery, OptionsFlow, all modules); `test_house_code_validation.py` exit 0 `ALL TESTS PASSED`; `test_net_protocol_encoding.py` exit 0 `ALL TESTS PASSED`; pyflakes exit 0, no output |
| AC22 | all | Diffed each changed file against its rootfs mirror; ran unit test Test 7. | diff + unit test | PASS | `diff` empty for `config_flow.py`, `strings.json`, `translations/en.json`, `manifest.json`; test `[PASS] ... is mirrored` for the three files |
| AC23 | all | Read manifests, changelog top, timeline; measured new changelog section line lengths; diffed `config.yaml`. | git diff + source read | PASS | Both manifests `4.0.1.8` and identical; `tellsticklive/CHANGELOG.md` top heading `## 4.0.1.8` at line 11; new section max line length 76; `docs/main-4.0.1.x.md` has `## 4.0.1.8 — house code range validation (issue #136)`; `tellsticklive/config.yaml` still `version: 4.0.1.7`, zero diff lines |
| AC24 | all | Inspected commit list and file split. | git log/diff | PASS (conditional) | Three commits: `76dfee5` code+texts+tests, `f4d63e5` user guide, `d0b3385` release prep. Matches R8 combined form (PR 1+2 together, release bump in its own commit), conditional on the recorded note that Buffy asked for one PR (timeline `docs/main-4.0.1.x.md`); I cannot verify that chat request from the repo |
| AC25 | U1 alternativ 1/2 | Not run: no TellStick ZNet hardware in this sandbox. | — | NOT RUN | Needs real ZNet + the three devices (53656497, 56992275, 24120058) as arctech self-learning on the dev test release; switch on/off works; dimmer reaches full brightness only |

## Findings

- **F1 — spec AC1 example is wrong (spec defect, test is right).**
  `KRAVSPEC-tellstick-house-code-136.md:302-303` says "Valid comen codes
  (for example 4787719, 18495605, 16777215)" and line 50 says "All working
  codes (max 33417031) are <= 16777215". Both are false: 18495605 and
  33417031 are above 16777215. Code evidence: `const.py:424-428` gives
  widget 17 (comen) `min 1, max 16777215`; `config_flow.py:330-350`
  rejects comen 18495605 with `['house_out_of_range','comen_too_large']`;
  arctech widget 8 (`min 1, max 67108863`) accepts it. The test
  (`tests/test_house_code_validation.py:68-74`) correctly tests 18495605
  only under arctech self-learning. The spec text at lines 50 and 302 must
  be corrected; the test expectation must not change.
- **F2 — comen hint names a ZNet-only option, not backend-neutral.**
  `comen_too_large` says "Add the device with the arctech self-learning
  protocol (TellStick native, unit-1 fix)". That label exists only in the
  Net/ZNet add menu (`config_flow.py:2856-2868`: Net menu has
  `by_protocol_native` / `by_protocol_native_nofix`). On a Duo entry the
  menu is `[by_brand, by_protocol]` only. Q3 says this text fits both a ZNet
  and a Duo entry; on Duo a user cannot find that option. Reword to a
  backend-neutral name (for example "arctech — Self-learning on/off") or
  branch the hint on backend.
- **F3 — "above the range" text shown for a code below the minimum.**
  `_validate_house_code()` adds the hint for any out-of-range value, so
  comen 0 shows "This house code is above the range for Comen (1 to 16777215)"
  and arctech 0 shows "above the range for arctech self-learning". Observed:
  comen 17 0 → `['house_out_of_range','comen_too_large']`, arctech 8 0 →
  `['house_out_of_range','arctech_too_large']`. AC2/AC3 require the hint for
  0, so either the hint condition must be limited to values above max, or
  the wording must cover both directions. Spec D3 text and AC2/AC3 conflict
  here.
- **F4 — params description is shown for device types with no house field.**
  The `params` description says "The house code is a number box ... House
  code range: **{house_range}**" for every widget. `_house_range_text()`
  returns the unlocalized literal `"not applicable"` when there is no house
  field (widgets 2 sartano/fuhaote, 3 ikea, 6 brateck, 13 yidong, 20/21
  Luxorparts). For those forms the text promises a house box that is not
  shown, and "not applicable" is raw English hard-coded in Python. Minor;
  consider a per-widget description or hide the range sentence when
  `house_range` is "not applicable".
- **Note (not a finding):** `house_out_of_range` shows the internal protocol
  id (`comen`, `arctech`, `everflourish`) to the user. This is the approved
  D3/Q2 text and is consistent across protocols.

## Method note

- `[SRC:use-cases/tellstick-house-code-136.md]` — U1 and its four flows.
- `[SRC:KRAVSPEC-tellstick-house-code-136.md]` — D1–D8, Q1–Q4, R1–R8, AC1–AC25,
  uncertainties U1–U5.
- `[SRC:git diff main...fix/issue-136-house-code-range]` — 12 changed files,
  804 insertions, 72 deletions; commits `76dfee5`, `f4d63e5`, `d0b3385`.
- `[SRC:custom_components/tellstick_local/config_flow.py]` — `_house_spec`,
  `_house_range_text`, `_validate_house_code`, `_build_params_schema`,
  five add flows, `async_step_params`.
- `[SRC:custom_components/tellstick_local/const.py]` — `WIDGET_PARAMS`
  (lines 352-444), `LX_BETA_PAIRS`, `LX_EXPERIMENTAL_PAIRS`.
- `[SRC:custom_components/tellstick_local/net_client.py]` —
  `_encode_comen_command` (lines 1329-1374).
- `[SRC:custom_components/tellstick_local/strings.json,
  translations/en.json, tellsticklive/rootfs/...]` — keys, description,
  mirrors.
- `[SRC:docs/USER_GUIDE.md]` — §5.2 (203-240), §16 (1101-1175),
  §17 (1310-1338).
- `[SRC:tellsticklive/CHANGELOG.md, docs/main-4.0.1.x.md,
  custom_components/tellstick_local/manifest.json,
  tellsticklive/config.yaml]` — release rules and state.
- `[SRC:AGENTS.md, CHORES.md]` — version rule (fourth digit), mirror rule,
  changelog rules, no edit of `config.yaml`.
- `[SRC:tests/test_house_code_validation.py, test_ha_integration.py,
  test_net_protocol_encoding.py]` — test runs in HA 2026.5.0 / Python
  3.14.11 / rf-protocols 2.2.0.
- `[SRC:homeassistant/data_entry_flow.py and components/*/strings.json]` —
  confirmed description placeholders are the standard HA mechanism for
  error message placeholders.
- A detached worktree of `d0b3385` and a temporary venv in `/tmp` were used
  for the runs; no file in the PR was changed.

---

## Round 2 (2026-12-27)

**Build:** PR `R00S/addon-tellstick-local#137`, branch
`fix/issue-136-house-code-range`, new commits `3d9f4a9` (fixes) and `a2d2388`
(timeline). Checked out detached at `a2d2388`.

**Spec:** Planner updated lines 48–54 (cause example analysis) and AC1
(lines 306–309). The use case is unchanged.

### Scope check

- `git diff d0b3385..a2d2388 --stat`: 8 files — `config_flow.py`,
  `strings.json`, `translations/en.json`, their rootfs mirrors,
  `tests/test_house_code_validation.py`, `docs/main-4.0.1.x.md`. Nothing
  else changed.
- Manifests still 4.0.1.8; `tellsticklive/config.yaml` still 4.0.1.7 and
  untouched; `tellsticklive/CHANGELOG.md` untouched; all four source/rootfs
  mirrors identical (`diff -q` OK).
- PR now has 5 commits (3 original + 2 round 2); AC24 one-PR split confirmed
  as Buffy's decision, approved 2026-12-28.

### Test run (same HA 2026.5.0 venv, Python 3.14.11, rf-protocols 2.2.0)

- `tests/test_ha_integration.py`: exit 0, `ALL TESTS PASSED`.
- `tests/test_house_code_validation.py`: exit 0, `ALL TESTS PASSED`.
- `tests/test_net_protocol_encoding.py`: exit 0, `ALL TESTS PASSED`.
- `pyflakes config_flow.py tests/test_house_code_validation.py`: exit 0, clean.

### Finding status

- **F1 — fixed in spec.** Lines 48–54 now say 18495605 and 33417031 are above
  16777215 and in the arctech self-learning range; AC1 lines 306–309 now
  list comen examples 4787719, 11184859, 16777215 and arctech examples
  18495605, 33417031, 67108863. Verified against `const.py`: widget 17 house
  1..16777215 accepts all three comen examples (`[]`); widget 8 house
  1..67108863 accepts all three arctech examples (`[]`). Rejected codes
  53656497, 56992275, 24120058 all fall in the arctech range and are rejected
  for comen with `['house_out_of_range','comen_too_large']`.
- **F2 — fixed.** `comen_too_large` in `strings.json`, `translations/en.json`
  and both mirrors now reads "…Add the device with the arctech self-learning
  protocol and enter the same code." No "TellStick native" or "unit-1 fix"
  text. `arctech_too_large` unchanged.
- **F3 — fixed.** `_validate_house_code` adds the protocol hint only when
  `house > spec["max"]`. Probe: comen 17 0 → `['house_out_of_range']`;
  arctech 8 0 → `['house_out_of_range']`; everflourish 11 −1 →
  `['house_out_of_range']`; comen 17 16777216 → `['house_out_of_range',
  'comen_too_large']`; arctech 8 67108864 → `['house_out_of_range',
  'arctech_too_large']`. Comen 0 through `by_brand` returns
  `{'house':'house_out_of_range'}` only.
- **F4 — fixed for the range sentence; one residual wording item.**
  `_house_range_text` returns `""` for widgets 2, 3, 6, 13, 20, 21 and
  `"A to P"` for letter widgets 1 and 4. Form placeholder `house_range_note`
  is `""` for yidong 13, brateck 6, sartano 2, Luxorparts 20 and
  `" **House code range: 1 to 16777215.**"` for comen 17,
  `" **House code range: 1 to 67108863.**"` for arctech 8. Residual: the
  first sentence of the `params` description still says "The house code is a
  number box, other numeric fields are sliders, and letter house codes are
  picked from a list." for every widget, including forms with no house box
  (yidong, brateck, sartano, ikea, Luxorparts). Minor.

### Per-check result (changed or rechecked checks)

| AC | Use case | What I did | Device / method | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC1 | U1 grundflöde | Verified corrected spec examples against `const.py` and ran the helper and test. | Host venv, real HA; unit test + probe | PASS | comen 4787719/11184859/16777215 → `[]`; arctech 8 18495605/33417031/67108863 → `[]`; test Test 1 PASS |
| AC2 | U1 alternativ 1 | Probe and updated unit test for comen 0 and 16777216. | Host venv, real HA; probe + unit test | FAIL (spec text stale) | `_validate_house_code("comen",17,0)` → `['house_out_of_range']`, not `['house_out_of_range','comen_too_large']`. Build follows F3 and the new test; spec lines 310–311 still say 0 is rejected with `comen_too_large` and must be updated to "0 with `house_out_of_range` only; 16777216 with `house_out_of_range` then `comen_too_large`" |
| AC3 | U1 alternativ 1 | Probe and updated unit test for arctech widget 8, 0 and 67108864. | Host venv, real HA; probe + unit test | FAIL (spec text stale) | `_validate_house_code("arctech",8,0)` → `['house_out_of_range']`, not with `arctech_too_large`; 67108864 → `['house_out_of_range','arctech_too_large']`. Spec lines 312–314 still say 0 gets `arctech_too_large` and must be updated the same way |
| AC4 | U1 grundflöde | Unchanged files; test run. | Host venv, real HA; unit test | PASS | `net_client.py` not in round 2 diff; test `comen transform stays (house << 2) + 2` PASS |
| AC5 | U1 alternativ 1 | Compared build texts with spec D3/Q3 text and the new test. | Host venv, real HA; JSON read + unit test | FAIL (spec quote stale) | Build text has no backend phrase and matches the new test; spec D3 lines 76–79 and Q3 lines 117–122 still quote "(TellStick native, unit-1 fix)", and R2.3 line 160 / AC5 line 321 still point to that "updated Q3 text". The spec quote must be updated to the backend-neutral sentence. Rootfs mirrors match |
| AC6 | U1 alternativ 1 | Probe comen 53656497 through five flows. | Host venv, real HA; flow probes | PASS | All five flows return `{'house':'house_out_of_range','base':'comen_too_large'}`; no device stored |
| AC7 | U1 alternativ 1 | Probe arctech 67108864. | Host venv, real HA; probe | PASS | Errors `{'house':'house_out_of_range','base':'arctech_too_large'}` |
| AC8 | U1 alternativ 1 | Probe everflourish 16384 and −1. | Host venv, real HA; probe | PASS | 16384 → `['house_out_of_range']`; −1 → `['house_out_of_range']`; no protocol hint |
| AC9 | U1 alternativ 1 | Unit test over all widgets. | Host venv, real HA; unit test | PASS | All `widget <n> range comes from WIDGET_PARAMS` PASS |
| AC10 | U1 alternativ 1 | Unit test; unchanged code. | Host venv, real HA; unit test | PASS | Number box 1..999999999 step 1; unit stays slider |
| AC11 | U1 grundflöde | Checked conditional range sentence and both translation files. | Host venv, real HA; unit test + probe | PASS | `house_range_note` is `" **House code range: 1 to 16777215.**"` for comen and empty for widgets without a house field; old "sliders" wording gone |
| AC12 | U1 alternativ 1 | Grep of three error texts. | Host venv, real HA; source read | PASS | No Duo/Net v1/button; F2 phrase removed |
| AC13 | U1 alternativ 1 | Five flow probes with comen 53656497. | Host venv, real HA; flow probes | PASS | All five return generic + comen hint; single helper `_validate_house_code` at `config_flow.py:3377` (round 2 line) |
| AC14–AC23 | U1 / all | Reran all three test scripts, pyflakes, mirror diff, version/config check. | Host venv, real HA; tests + diff | PASS | All tests `ALL TESTS PASSED`; pyflakes clean; mirrors identical; manifests 4.0.1.8; `config.yaml` 4.0.1.7 untouched; timeline round 1 note added in `docs/main-4.0.1.x.md` |
| AC24 | all | Commit list and PR split. | git log/diff | PASS | 5 commits in one PR; one PR approved by Buffy 2026-12-28; `a2d2388` touches only the timeline |
| AC25 | U1 alternativ 1/2 | Not run: no real TellStick ZNet hardware. | — | NOT RUN | Still needs a ZNet and the three devices (53656497, 56992275, 24120058) as arctech self-learning on the dev test release; switch on/off works; dimmer gives full brightness only |

### Round 2 verdict

- **Build:** PASS. F2, F3 and F4 (range sentence) are fixed and all three
  test scripts plus pyflakes pass on HA 2026.5.0.
- **Spec:** FAIL for AC2, AC3 and AC5 until the Planner updates D3/Q3 and
  AC2/AC3/AC5 to the new backend-neutral text and the below-minimum rule.
- **AC25:** NOT RUN, needs hardware.
- **Residual minor wording:** the `params` description still says "The house
  code is a number box" for device types without a house field.

### Round 2 method note

- `[SRC:git diff d0b3385..a2d2388]` — 8 files, 106 insertions, 36 deletions.
- `[SRC:custom_components/tellstick_local/config_flow.py]` —
  `_house_range_text`, `_validate_house_code`, `async_step_params`
  `house_range_note`.
- `[SRC:strings.json, translations/en.json + rootfs mirrors]` — updated
  description and `comen_too_large`.
- `[SRC:tests/test_house_code_validation.py]` — updated boundary and wording
  checks.
- `[SRC:docs/main-4.0.1.x.md]` — round 1 review note in commit `a2d2388`.
- `[SRC:KRAVSPEC-tellstick-house-code-136.md]` — updated lines 48–54 and AC1;
  stale lines 76–79, 117–122, 160, 310–314, 319–322.
- `[SRC:use-cases/tellstick-house-code-136.md]` — unchanged.
- `[SRC:const.py]` — `WIDGET_PARAMS` widget 17 (1..16777215) and widget 8
  (1..67108863).
- Runs used a detached worktree of `a2d2388` and the existing `/tmp/ha-venv`
  (Python 3.14.11, homeassistant 2026.5.0, rf-protocols 2.2.0); no PR file
  was changed.

---

## Round 3 (2026-12-27, spec only)

**Build:** unchanged. Branch `fix/issue-136-house-code-range` head is still
`a2d2388` (same commit as round 2). No code, test, translation, mirror or
release file changed in round 3.

**Spec:** Planner updated D3, Q1, Q3, Q4, R2.3, R2.4, R2.5, R2.7, R2.7a,
AC2, AC3, AC5 and AC11 in `KRAVSPEC-tellstick-house-code-136.md`. The use
case is unchanged.

### What was re-read and what was retested

- **Re-read (no build change):** all spec lines above, compared with the
  round 2 build evidence and with fresh reads of `strings.json`,
  `translations/en.json` and `config_flow.py` from `a2d2388`.
- **Retested (fresh):** one flow probe that renders the `params` description
  for comen 17, yidong 13 and Luxorparts 20; one text comparison of the three
  error strings against the spec wording (whitespace-normalised); mirror
  identity and branch head check.
- **Not rerun:** the three test scripts and pyflakes. The build head is the
  same commit as round 2, where all three scripts and pyflakes passed.
- AC1, AC4, AC6–AC10, AC12–AC24 were re-read against the spec and unchanged
  build; they stay PASS. AC25 stays NOT RUN.

### Comparison of the changed spec items with the build

- **D3, Q3, AC5 — match.** Build `comen_too_large` reads "This house code is
  above the range for Comen (1 to 16777215). Codes above that usually belong
  to arctech self-learning. Add the device with the arctech self-learning
  protocol and enter the same code." No backend parenthetical. The three
  error strings match the spec texts after line-wrap normalisation; no
  "TellStick native" or "unit-1 fix" in the error block.
- **Q4, R2.3, R2.4, R2.5, AC2, AC3 — match.** Round 2 probe evidence:
  comen 0 → `['house_out_of_range']`; comen 16777216 →
  `['house_out_of_range','comen_too_large']`; arctech 8, 0 →
  `['house_out_of_range']`; arctech 8, 67108864 →
  `['house_out_of_range','arctech_too_large']`; everflourish 16384 and −1 →
  `['house_out_of_range']`.
- **Q1, R2.7, AC11 (house-range sentence) — match.** `_house_range_text`
  returns empty for widgets 2, 3, 6, 13, 20, 21; `house_range_note` is empty
  for yidong, brateck, sartano and Luxorparts and shows the range for
  comen/arctech. No "not applicable" text.
- **R2.7a, AC11 (number-box sentence) — does NOT match.** The spec now says
  (lines 188–191): "Change it to say the field is a number box where the
  widget has a house field. Do not say 'The house code is a number box' for
  every widget." AC11 (lines 363–366) repeats this. The build still uses one
  shared description that always starts "The house code is a number box,
  other numeric fields are sliders, and letter house codes are picked from a
  list." Only the range sentence is conditional (`{house_range_note}`).
  Fresh render from `a2d2388`: yidong 13 and Luxorparts 20 both show
  "The house code is a number box…" although those forms have no house field
  (unit-only and pair-number slider).

### Per-check result (round 3)

| AC | Use case | What I did | Device / method | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC1 | U1 grundflöde | Re-read spec AC1 against round 2 probe; unchanged build. | Host venv, real HA; round 2 probe | PASS | comen 4787719/11184859/16777215 and arctech 18495605/33417031/67108863 accepted |
| AC2 | U1 alternativ 1 | Re-read updated AC2; compared with round 2 probe. | Spec read + round 2 probe | PASS | comen 0 → `['house_out_of_range']`; 16777216 → generic then `comen_too_large`; 1 and 16777215 accepted |
| AC3 | U1 alternativ 1 | Re-read updated AC3; compared with round 2 probe. | Spec read + round 2 probe | PASS | arctech 8, 0 → `['house_out_of_range']`; 67108864 → generic then `arctech_too_large`; 1 and 67108863 accepted |
| AC4 | U1 grundflöde | Unchanged build. | Round 2 test + diff | PASS | `net_client.py` unchanged; transform test PASS in round 2 |
| AC5 | U1 alternativ 1 | Compared build error strings with updated D3/Q3/AC5 text (whitespace-normalised). | Host venv; `git show a2d2388` + spec text | PASS | All three texts match the spec; no "TellStick native"/"unit-1 fix"; mirrors identical |
| AC6 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 flow probes | PASS | All five flows return generic then `comen_too_large` for 53656497 |
| AC7 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 probe | PASS | Errors `{'house':'house_out_of_range','base':'arctech_too_large'}` |
| AC8 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 probe | PASS | everflourish 16384 and −1 → `['house_out_of_range']` only |
| AC9 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 unit test | PASS | Range values read from `WIDGET_PARAMS` |
| AC10 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 unit test | PASS | Number box 1..999999999 step 1; unit slider |
| AC11 | U1 grundflöde | Re-read updated AC11/R2.7a; rendered the `params` description for comen 17, yidong 13 and Luxorparts 20 from `a2d2388`. | Host venv, real HA; `git show a2d2388` + flow render probe | FAIL | Range sentence: OK (only for widgets with a house field, no "not applicable"). Number-box sentence: FAIL. Rendered yidong 13 and Luxorparts 20 descriptions both start "The house code is a number box, other numeric fields are sliders…" although those widgets have no house field. `strings.json:384` and `translations/en.json:384` (and mirrors) are one shared template; only `{house_range_note}` is conditional. R2.7a lines 188–191 and AC11 lines 363–366 require the number-box wording to be shown only where the widget has a house field |
| AC12 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 grep | PASS | No Duo/Net v1/button in the three error keys |
| AC13 | U1 alternativ 1 | Re-read; build unchanged. | Round 2 flow probes | PASS | All five flows share `async_step_params` / `_validate_house_code` |
| AC14–AC23 | U1 / all | Re-read; build unchanged; round 2 runs still apply. | Round 2 tests + diff | PASS | Three test scripts ALL TESTS PASSED, pyflakes clean, mirrors identical, manifests 4.0.1.8, `config.yaml` 4.0.1.7 untouched |
| AC24 | all | Re-read; one PR approved by Buffy 2026-12-28. | git log | PASS | 5 commits on PR #137 |
| AC25 | U1 alternativ 1/2 | Not run: no real TellStick ZNet hardware. | — | NOT RUN | Needs a real ZNet and the three devices (53656497, 56992275, 24120058) as arctech self-learning on the dev test release; switch on/off works; dimmer gives full brightness only |

### Round 3 verdict

- **FAIL on AC11 only.** The updated spec R2.7a / AC11 forbids "The house code
  is a number box" for widgets without a house field. The build (unchanged
  since round 2) still shows that sentence on every form. A small text/code
  fix on the branch is needed: make the number-box wording conditional like
  the range sentence, or reword the shared sentence so it does not promise a
  house box where none exists (for example "Numeric fields use sliders; the
  house code, where present, is a number box").
- **PASS for AC1–AC10, AC12–AC24.** AC2, AC3 and AC5 are now consistent with
  the build; the round 2 spec failures are cleared.
- **AC25 NOT RUN** (no hardware).
- The line "PASS, ready for merge and dev release." does not apply until AC11
  passes.

### Round 3 method note

- `[SRC:KRAVSPEC-tellstick-house-code-136.md]` — D3 (72–84), Q1 (102–110),
  Q3 (117–122), Q4 (125–132), R2.3–R2.5 (159–180), R2.7/R2.7a (184–191),
  AC2/AC3 (325–334), AC5 (338–345), AC11 (363–366).
- `[SRC:git rev-parse fix/issue-136-house-code-range]` — `a2d2388`, unchanged.
- `[SRC:git show a2d2388:custom_components/tellstick_local/strings.json]` —
  error keys and params description template; same in `translations/en.json`
  and rootfs mirrors.
- `[SRC:custom_components/tellstick_local/config_flow.py @ a2d2388]` —
  `_house_range_text`, `_validate_house_code`, `house_range_note`.
- `[SRC:use-cases/tellstick-house-code-136.md]` — unchanged.
- Probe run in a detached worktree of `a2d2388` with the existing
  `/tmp/ha-venv` (Python 3.14.11, homeassistant 2026.5.0, rf-protocols 2.2.0);
  no PR file was changed.

---

## Round 4 (2026-12-28, AC11 fix e516b43)

**Commit under test:** `e516b43` "fix(device): hide house-box wording without
a house field (#136)" on `fix/issue-136-house-code-range`, parent `a2d2388`.
Diff `a2d2388..e516b43`: 8 files, 61 insertions, 23 deletions. Touches only
`config_flow.py` (+ rootfs mirror), `strings.json` / `translations/en.json`
(+ mirrors), `tests/test_house_code_validation.py`, and the review note in
`docs/main-4.0.1.x.md`. Nothing else changed.

### What changed

- `config_flow.py` `async_step_params()`: new placeholder `house_box_note`.
  It holds the sentence "The house code is a number box, other numeric fields
  are sliders, and letter house codes are picked from a list. They start on
  the **first free code** — the first house/unit combination no device on this
  protocol uses yet." only when `house_range` is non-empty; otherwise "".
  Same condition as `house_range_note`.
- `strings.json` / `translations/en.json` (and both rootfs mirrors): the
  `params` description is now "Pick the parameters for **{device_type}**.{house_box_note}{house_range_note} If the code you pick is already used, you are warned before anything is paired." No fixed "house" or "number box" text in the template.
- Tests: new checks for widgets 13, 20, 2 and 6 (empty `house_box_note` and
  `house_range_note`), and a check that the rendered no-house description has
  no "house" and no "number box".

### Fresh runs on e516b43 (detached worktree, `/tmp/ha-venv`, HA 2026.5.0)

- `tests/test_ha_integration.py` — exit 0.
- `tests/test_house_code_validation.py` — exit 0. New PASS lines: widget 13,
  20, 2, 6 no house-box wording; both `strings.json` and `en.json` add house
  wording conditionally; rendered no-house description is "Pick the parameters
  for ****. If the code you pick is already used, you are warned before
  anything is paired."
- `tests/test_net_protocol_encoding.py` — exit 0.
- `pyflakes config_flow.py tests/test_house_code_validation.py` — exit 0, clean.
- Mirrors: `diff -q` clean for `config_flow.py`, `strings.json`,
  `translations/en.json`, `manifest.json`. `strings.json` == `translations/en.json`.
  Manifest version 4.0.1.8; `tellsticklive/config.yaml` untouched.

### Probe of every widget at e516b43 (rendered params description)

- Widgets with a house field and a range (1, 4 letter "A to P"; 5, 8, 9, 10,
  11, 12, 14, 15, 16, 17, 18, 19 int): `house_box_note` present, range
  sentence present.
- Widgets with no house field (2 Sartano, 3, 13 Yidong, 20 Luxorparts,
  21): `house_box_note` "", `house_range_note` "", rendered text has no
  "house code is a number box" and no "House code range".
- Widget 6 Brateck (string/letter house field, type `str`): no house-box and
  no range wording. AC11 only requires the range where a range exists and
  forbids the universal "number box" claim, so this is acceptable. Note: the
  Coder's summary said "no numeric or letter house field", but the condition
  is `house_range`, so Brateck 6 also gets no wording. Not a spec failure.
- Error block unchanged: `house_out_of_range`, `comen_too_large`,
  `arctech_too_large` and 8 other keys; `comen_too_large` still has the
  backend-neutral Q3 text.

### Per-check result (round 4)

| AC | Use case | What I did | Device / method | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| AC1 | U1 grundflöde | Retested on e516b43. | Host venv, real HA; `test_house_code_validation.py` | PASS | comen 1/4787719/11184859/16777215 and arctech 1/11184859/18495605/33417031/67108863 accepted |
| AC2 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | comen 0 → `['house_out_of_range']`; 1 and 16777215 accepted; 16777216 → generic then `comen_too_large` |
| AC3 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | arctech 8, 0 → `['house_out_of_range']`; 1 and 67108863 accepted; 67108864 → generic then `arctech_too_large` |
| AC4 | U1 grundflöde | Retested on e516b43. | `test_net_protocol_encoding.py` | PASS | Comen `(house << 2) + 2` transform unchanged; script exit 0 |
| AC5 | U1 alternativ 1 | Re-read error block and translations/mirrors on e516b43. | Host venv; test script | PASS | Three error keys intact with approved texts; no backend name in `comen_too_large`; mirrors and `en.json` identical |
| AC6 | U1 alternativ 1 | Retested on e516b43. | `test_house_code_validation.py` flow checks | PASS | Generic first, then `comen_too_large`; all five flows |
| AC7 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | Generic first, then `arctech_too_large` |
| AC8 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | Other protocols show the generic message only |
| AC9 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | Range values read from `WIDGET_PARAMS` |
| AC10 | U1 alternativ 1 | Retested on e516b43. | Same script | PASS | House number box min 1, max 999999999, step 1; unit slider |
| AC11 | U1 grundflöde | Retested on e516b43; rendered params description for every widget in a detached worktree. | Host venv, real HA; test script + widget probe | PASS | Range and number-box sentences both controlled by `house_range`. Widgets 2, 3, 13, 20, 21 render no house-box and no range text; widgets 1, 4 show "A to P"; widget 17 shows "1 to 16777215"; widget 8 shows "1 to 67108863". No "not applicable". Template has no fixed "house"/"number box" text. Test lines PASS |
| AC12 | U1 alternativ 1 | Re-read error block on e516b43. | `git show` + test script | PASS | No shortcut button, no Duo/Net v1 line |
| AC13 | U1 alternativ 1 | Retested on e516b43. | `test_house_code_validation.py` | PASS | Five flows share `async_step_params` / `_validate_house_code` |
| AC14–AC20 | U1 / all | Retested/re-read on e516b43. | Test scripts + diff/mirrors | PASS | Unit tests PASS; docs text and anchors unchanged from round 2; only round 3/4 review notes added to `docs/main-4.0.1.x.md` |
| AC21 | all | Retested on e516b43. | Three test scripts + pyflakes | PASS | All exit 0; pyflakes clean |
| AC22 | all | Retested on e516b43. | `diff -q` | PASS | Source and rootfs mirrors identical for all four files |
| AC23 | all | Re-read on e516b43. | Manifest, config.yaml, changelog | PASS | Both manifests 4.0.1.8; `CHANGELOG.md` top section 4.0.1.8; `config.yaml` 4.0.1.7 untouched |
| AC24 | all | Re-read on e516b43. | `git log` | PASS | One PR #137, now 6 commits, all in scope; Buffy approved one PR 2026-12-28 |
| AC25 | U1 alternativ 1/2 | Record check only; evidence carried from `docs/ac25-real-znet-2026-12-28.md` (2026-12-28). Not rerun in this round. | Real ZNet at 192.168.1.2 on production HAOS 2026.12.3, as documented in that file | PASS | Documented hardware test on 2026-12-28: 53656497, 56992275 and 24120058 added as arctech self-learning on/off; 99999999 rejected on the params step with `house_out_of_range` and `arctech_too_large`, no device created; on/off sent real RF, confirmed by the Duo receiver. Test devices were removed after the test. Pointer: `docs/ac25-real-znet-2026-12-28.md` on main |

### Round 4 verdict

- **PASS for AC1 to AC25.** AC11 is fixed. No regression in the params
  description, the error strings, the translations or the mirrors.
- **AC25 PASS** on real ZNet. This evidence is carried from the documented
  hardware test in `docs/ac25-real-znet-2026-12-28.md` (2026-12-28), on the
  household ZNet at 192.168.1.2. It was not rerun in this round.
- **PASS for AC1 to AC25, ready for merge and dev release.**

### Round 4 method note

- `[SRC:git fetch origin fix/issue-136-house-code-range; git log e516b43]` —
  commit e516b43 on the branch; parent a2d2388.
- `[SRC:git diff a2d2388 e516b43]` — 8 files, code + mirrors + strings +
  en.json + test + timeline note.
- `[SRC:custom_components/tellstick_local/config_flow.py @ e516b43]` —
  `house_box_note` and `house_range_note` both gated by `house_range`.
- `[SRC:custom_components/tellstick_local/strings.json @ e516b43]` —
  `params` description template and error block.
- `[SRC:tests/test_house_code_validation.py @ e516b43]` — run with
  `/tmp/ha-venv/bin/python`; new AC11 checks.
- `[SRC:KRAVSPEC-tellstick-house-code-136.md]` — R2.7a (188–192), AC11
  (363–367), AC1–AC25.
- `[SRC:use-cases/tellstick-house-code-136.md]` — unchanged.
- All runs in a detached worktree of `e516b43` with `/tmp/ha-venv`
  (Python 3.14.11, homeassistant 2026.5.0, rf-protocols 2.2.0); no PR file
  was changed by the Reviewer.
