# Build ritual

Framework version: v0.1.12 from R00S/buffy-partnership.

The always-used structure for all coding work, the same way the self-research ritual is used for research.

## Roles used

- `framework/roles/roos.md`
- `framework/roles/orchestrator.md` (Buffy)
- `framework/roles/planner.md`
- `framework/roles/coder.md`
- `framework/roles/debugger.md`
- `framework/roles/reviewer.md`

Roles with no local addition in this copy: coder, debugger, orchestrator, planner, reviewer, roos.

## Purpose

Turn a request into a use case that works on the real device, and keep the evidence that proves it.

```mermaid
flowchart LR
  R["Roos"]
  B["Buffy (orchestrator)"]
  P["Planner"]
  C["Coder"]
  D["Debugger"]
  V["Reviewer"]
  G["repo"]
  B --- UC(("use-case file<br/>Each UC names device and medium; date and status agreed; user terms")) -.- S1(["use-case file"]) --- R
  P --- SP(("spec, branch timeline file<br/>Tests per UC with device and method; locked UCs untouched; branch timeline line each round")) -.- S2(["spec, branch timeline file"]) --- B
  C --- CB(("branch build, evidence, branch timeline file<br/>Builds every UC; unit tests; upstream rule; no device names or ids; branch timeline line each round")) -.- S3(["branch build, evidence, branch timeline file"]) --- B
  D --- CR(("cause report, branch timeline file<br/>Bug reproduced; causes tested; ruled out stated; every attempt in branch timeline")) -.- S4(["cause report, branch timeline file"]) --- B
  V --- RV(("test protocol, review file<br/>Every UC tested on named device and method; evidence; upstream scan; FAIL names spec or build error; new agent per FAIL; 20-round stop")) -.- S5(["test protocol, review file"]) --- B
  G --- CM(("commit<br/>Files saved with work; branch timeline updated each round")) -.- S6(["commit"]) --- B
```

The ball and socket side is strict; inside each role the work follows the pull.

## Interfaces

| Edge | Rule inputs | Artifact in | Artifact out | Contract |
|---|---|---|---|---|
| Roos and Buffy | use case format in `framework/roles/roos.md` and `framework/roles/orchestrator.md` in `R00S/buffy-partnership` | request | use-case file | Each UC names device and medium; date and status agreed; user terms |
| Buffy to Planner | role file, ritual file, use case format in `framework/roles/roos.md` and `framework/roles/orchestrator.md` in `R00S/buffy-partnership` | use-case file, review file, branch build, branch timeline file | spec, branch timeline file | Tests per UC with device and method; locked UCs untouched; branch timeline line each round |
| Buffy to Coder | role file, ritual file | spec, use-case file, review file, test protocol, branch timeline file | branch build, evidence, branch timeline file | Builds every UC; unit tests; upstream rule; no device names or ids; branch timeline line each round |
| Buffy to Debugger | role file, ritual file | use-case file, spec, review file, test protocol, branch build, branch timeline file | cause report, branch timeline file | Bug reproduced; causes tested; ruled out stated; every attempt in branch timeline |
| Buffy to Reviewer | role file, ritual file | use-case file, spec, branch build, branch timeline file | test protocol, review file | Every UC tested on named device and method; evidence; upstream scan; FAIL names spec or build error; new agent per FAIL; 20-round stop |
| Buffy to repo | none | record update | commit | Files saved with work; branch timeline updated each round |

## Order

A. **Request.** Roos reports a bug or asks for a feature.

B. **Use cases.** Buffy proposes use cases (UC) in one file per feature, for example `docs/use-cases.md`, following the use case format in `framework/roles/roos.md` and `framework/roles/orchestrator.md` in `R00S/buffy-partnership`.

C. **Agreement.** Roos and Buffy discuss the use cases until they agree. The file gets a date and status `agreed`.

D. **Spec.** The use cases go to the Planner. The Planner writes a requirements spec from them.

E. **Build.** The Coder gets the spec and the use-case file and implements it.

F. **Review.** A fresh Reviewer in a new chat gets at minimum the agreed use cases, the requirements spec and the build. The Reviewer tests every UC on the real device and writes `PASS` or `FAIL` with evidence.

A `FAIL` goes back to the Planner when the spec is wrong, or to the Coder when the build is wrong. Each `FAIL` round starts a new Planner or a new Coder in a new chat, never the same agent again; the new agent reads the use cases and the shared artifacts its role file lists before it starts. Repeat until every UC can be verified. After 20 rounds, stop and go back to Roos. Buffy gives the new Planner and the new Coder the review findings, which include the `FAIL` evidence.

Buffy calls the Debugger when a bug's cause is unclear, when a fix failed, or when a `FAIL` is not clearly a spec error or a build error. The Debugger reports to Buffy, and the fix goes to the Coder through the normal steps.

## Flow

Roos -> request -> Buffy and Roos -> agreed use-case file -> Planner -> spec -> Coder -> branch build and evidence -> Reviewer -> test protocol and review file with PASS or FAIL -> Buffy -> record update -> commit. A `FAIL` goes to a fresh Planner or Coder, or to the Debugger when the cause is unclear.

## Gates

- Use cases are written and agreed before any coding starts.
- Reported bug rule: see the use case format in `framework/roles/roos.md` and `framework/roles/orchestrator.md` in `R00S/buffy-partnership`.
- Bring work back to Roos when a decision is truly his; see Decisions in `framework/roles/roos.md` in `R00S/buffy-partnership` at v0.1.12.
- Every UC must name the device and the medium, for example "on the kitchen tablet, by voice". A text-pipeline test only counts when the UC explicitly is about text.
- Any change to a shared automation, script or integration needs a regression UC for the other devices it serves. A fix for one device must not silently break another.
- Every UC must have its own tests.
- Test descriptions and the test protocol are saved with the work (for example `test-protocol-<feature>.md` next to the spec and use cases). Buffy and the next Planner and Coder iteration can read them directly.
- Essential Outline rule: see the use case format in `framework/roles/roos.md` and `framework/roles/orchestrator.md` and the Reviewer role in `framework/roles/reviewer.md` in `R00S/buffy-partnership`.
- Upstream-ready code rules: see `BUILD_LOOP.md` section Upstream-ready code in `R00S/buffy-partnership`.
- Use cases are locked once agreed; the shared rule is in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12.
- The build review file save place is open in Topic 58 (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Artifacts).
- Briefs name the working folder, `framework/roles/<role>.md` and this ritual file, say what to ignore, and do not repeat their steps.
- The Reviewer is fresh in a new chat and does not edit code (`framework/roles/reviewer.md` in `R00S/buffy-partnership` at v0.1.12).
- The commit is read back and matches the saved files (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Proof of save).
- If a step has no rule, stop and write `Open: <question>` per `REPO_FRAMEWORK.md`; do not invent a step.

## Resources

- The repo.
- The branch timeline file, `docs/<branch-name>-<A.B.C.x>.md`.
- The agreed use cases and requirements spec.
- `BUILD_LOOP.md` in `R00S/buffy-partnership`.
- The shared test resources: the dev HAOS VM `haos-dev-ha` for HA tests; production HAOS needs Roos's yes.
- Research notes under `docs/` when a design question has prior research.
- Web sources when a fact needs a fetched source.
- The full shared resource list is in `framework/roles/orchestrator.md`.
