# Community pilot plan

**Goal:** test whether FoundIt helps a real community recover lost items faster and more often than its current process, safely, and learn where the matcher fails.

## 1. Questions and hypotheses
| # | Question | Hypothesis (to test, not assume) |
|---|---|---|
| H1 | Do owners recover more items? | Recovery rate (lost reports matched/returned) is higher than the baseline |
| H2 | Is it faster? | Median time report → return is shorter than the baseline |
| H3 | Are the suggestions useful? | The true item appears in the top-3 for ≥ 70 % of confirmed returns (suggested target; set your own before starting) |
| H4 | Is it safe? | No item handed to a wrong person; false claims are rejected |
| H5 | Is it usable? | Mean SUS ≥ 68 (industry average) |

## 2. Setting
* **One bounded community:** a hostel block, a department, a society or a library — ~100–300 potential users, 4–6 weeks.
* **Why bounded:** a lost-and-found network only works when the people who lose and find things are on it.
* **Physical anchor:** a labelled "Found items" box/desk (warden, security, library counter) so finders have a drop-off point that matches the app's hand-over contact.

## 3. Permissions & ethics (before anything else)
- [ ] Written permission from the warden / HOD / library in-charge.
- [ ] Faculty guide (and, if required, the institution's ethics committee) reviewed the plan.
- [ ] `docs/CONSENT_FORM.md` and `docs/PRIVACY_POLICY.md` adapted with your name, contact and retention period.
- [ ] Participants are adults, participation voluntary; the existing process stays available.
- [ ] Data-protection plan: purge/export routine scheduled for the end date.

## 4. Baseline (measure *before* launch)
For the previous 4–6 weeks (or from the first 2 weeks of observation), record for the **current** process (notice board / WhatsApp group / security desk): number of lost items reported, how many were recovered, and time to recovery. Sources: group chat history, the security register, a short interview with the person who manages it. Write down how you counted so the comparison is like-for-like.

## 5. Pre-launch checklist
- [ ] Edit `data/campus_zones.csv` for the real locations (x/y in metres from any origin; a rough sketch is fine).
- [ ] Set `FOUNDIT_ADMIN_PASSWORD`; run `python scripts/clear_demo.py` (removes demo **and** practice reports; practice reports posted later are kept separate from real ones and can be purged from Admin).
- [ ] Deploy (see `DEPLOYMENT.md`) on a stable HTTPS address; set a nightly `scripts/backup_db.py`.
- [ ] Put the in-app guide (`/guide.html`) on every poster/announcement; run one 10-minute onboarding session (plan in `docs/USER_GUIDE.md`) and let people post a *practice* report.
- [ ] Test the full flow with 3–5 volunteers (lost, found, claim, approve, return) on their own phones.
- [ ] QR-code posters at notice boards, canteen, library, hostel entrances (text below).
- [ ] Brief the person at the found-items desk: they may be a finder/handler in the app.

**Poster text:** *"Lost something? Found something? Scan → report in 1 minute → get ranked matches. No login. Your phone number stays private until the owner is verified."* + QR + the help contact.

## 6. Timeline (example: 6 weeks)
| Week | Activity |
|---|---|
| −2…0 | Permissions, baseline, deploy, volunteer test |
| 1 | Launch, posters, 5-minute demo in a hostel/department meeting, daily health check |
| 2–4 | Run; weekly 15-minute review of the dashboard + flags; fix bugs; **do not change matching weights mid-pilot** (note any changes in a log) |
| 5 | Survey (SUS + feedback) and 5–8 interviews |
| 6 | Freeze; export anonymised data; analysis; purge/retain per policy |

## 7. Measures
| Metric | Definition | Source |
|---|---|---|
| Reports | # lost / # found | `items` |
| Recovery rate | lost reports with status matched/returned ÷ lost reports | `items` |
| Time to match / return | report → `matched` / `returned` event (median, IQR) | `status_events` |
| Suggestion quality (real-world Hit@k) | rank of the confirmed found item in the owner's list | `matches.rank_for_lost` + approved claims |
| Suggestion rating | % 👍 among rated suggestions | `matches.user_feedback` |
| Verification safety | claims rejected; incidents (wrong handover) reported to the pilot lead | `claims`, incident log |
| Funnel | suggestion → claim → approved → returned | notebook 05 |
| Usability | SUS score | `docs/SURVEY.md`, `scripts/sus_score.py` |
| Satisfaction | 1–5 rating + comments | `feedback` |
| Qualitative | 5–8 interviews (owners, finders, desk staff) | interview notes |

`python scripts/pilot_report.py` prints the quantitative table (demo data excluded); `notebooks/05_pilot_analysis.ipynb` does the funnel, baseline comparison (Fisher exact test) and SUS.

## 8. Analysis plan (write it *before* the data arrives)
* Primary: recovery rate and median time to return vs baseline, with uncertainty (exact test / bootstrap CI). Report effect sizes, not just p-values.
* Secondary: real-world Hit@1/Hit@3; funnel drop-offs; SUS mean ± 95 % CI.
* Matcher re-evaluation: export the anonymised pilot data, build pairs from confirmed returns, re-run `scripts/evaluate.py`, compare with the synthetic/benchmark numbers, and read every failure.
* Not a randomised trial: describe confounders (season, awareness, exam periods). Avoid causal claims.

## 9. Risks and mitigations
| Risk | Mitigation |
|---|---|
| Too few reports (cold start) | Seed awareness (posters, class announcements, desk staff), keep the community small and active; report honestly if numbers are low |
| Owners don't check back | Remind via poster/WhatsApp group; (future) notifications; measure the suggestion→claim drop-off |
| False claims / theft | Verification question, finder approves, public hand-over place, never share OTP/bank details; log incidents |
| Privacy incident | Minimal data, no contact in public views, EXIF stripped, ID photos never stored, delete-on-request, 90-day expiry |
| Spam / misuse | Rate limits, honeypot, flags, admin moderation |
| Server down / data loss | Nightly backup, health check, one named maintainer |
| Look-alike items | Expect it; the verification step handles it; study failures |

## 10. Success criteria (decide in advance)
Example: *success* = recovery rate and median time better than baseline **and** top-3 hit rate ≥ 70 % **and** no wrong hand-over **and** SUS ≥ 68. *Partial/negative results are still valid findings* — report them with the reasons.

## 11. Wrap-up
Export anonymised data → analysis → write-up (`PROJECT_REPORT_TEMPLATE.md`) → thank participants and share a one-page summary → purge or retain data exactly as the consent form promised.
