# Survey & interview kit

## A. System Usability Scale (SUS) — 10 statements, 1 = strongly disagree … 5 = strongly agree
1. I think that I would like to use FoundIt frequently.
2. I found FoundIt unnecessarily complex.
3. I thought FoundIt was easy to use.
4. I think I would need the support of a technical person to use FoundIt.
5. I found the various functions in FoundIt were well integrated.
6. I thought there was too much inconsistency in FoundIt.
7. I would imagine most people would learn to use FoundIt very quickly.
8. I found FoundIt very cumbersome to use.
9. I felt very confident using FoundIt.
10. I needed to learn a lot of things before I could get going with FoundIt.

Enter answers as `q1..q10` columns in a CSV (see `docs/sus_responses_template.csv`) and run `python scripts/sus_score.py your.csv`. Scoring: odd items (score − 1) + even items (5 − score), summed × 2.5 → 0–100; ~68 is average, > 80 excellent. Collect at least ~12 responses for a usable estimate.

## B. Short feedback (also built into the "How it works" page)
1. Overall, how satisfied are you? (1–5)
2. Did the suggested matches look sensible? (never / sometimes / mostly / always)
3. Was the verification step clear and acceptable? (yes / mostly / no — why?)
4. Did you feel your privacy was respected? (1–5) What would make you more comfortable?
5. What is the one thing we should fix first? (free text)
6. Would you recommend FoundIt to a friend? (0–10)

## C. Interview guide (5–8 people: owners, finders, desk staff; 15 min, record only with consent)
1. Tell me about the last time you lost or found something. What did you do?
2. Walk me through how you used FoundIt. (Observe: where did they hesitate?)
3. Look at this suggestion — why do you think the system ranked it this way? (Tests whether score explanations are understood.)
4. Did you ever not trust a suggestion? Why?
5. How did you feel about the verification question? Would you answer one? Write one?
6. What worried you about posting here? What would make you post more?
7. How did you hear about it? What would make you check back more often?
8. If this disappeared tomorrow, what would you miss?
Analyse with simple thematic coding (group quotes into themes; count how many participants mention each).
