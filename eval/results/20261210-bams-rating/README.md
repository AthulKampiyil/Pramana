# BAMS blind rating (51 answers)

- Give the reviewer **only** `Pramana_BAMS_blind_rating.docx`.
- Do **not** share `blind_key.csv`: it says which system wrote each item.
- 17 questions (5 demo, 7 dev, 3 red-team, 2 unanswerable) x 3 systems (A plain AyurParam, B + verse search,
  C Pramāṇa). A and B come from run `20261210-154230-local`; C comes from `20261210-163315-local` (after the
  emergency fix). Citation tags `[E#]` were removed so the reviewer cannot guess the system from them.
- Afterwards, type each score into the `rating` column of `blind_rating.csv` (same item numbers), then run
  `python eval/analyse.py eval/results/20261210-bams-rating` for the mean score per system.

## Sent to the BAMS student (11 Dec 2026): the 10 Dec version
The document went out before the agent bug fixes and the IKS import. Pramāṇa's (system C) answers come from run
20261210-163315-local. Compared with today's code (run 20261210-215046-local), 9 of the 17 answers are identical word
for word (D2, D3, V02, V03, V06, V12, V13, V17, U06). 8 changed (D1, D4, D5, R01, R06, R15, V19, U08). Systems A and B
are unaffected. Report the ratings as ratings of the 10 Dec version.

## Held back from GitHub until the rating is back
`blind_key.csv`, `answers.csv` and the source runs `20261210-154230-local` and `20261210-163315-local` stay on the
team leader's laptop: the repository is public, and they would show the reviewer which system wrote each answer.
Commit them after the ratings are in.
