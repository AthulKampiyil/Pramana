# Evaluation results: 20261212-152135-local

## Retrieval (system C)

- precision@5: **–** over 0 judged items (255 not judged yet), 51 questions

## Systems A (plain AyurParam), B (+ verse retrieval), C (full Pramāṇa)

| system | answers | sentences/answer | cited | verifier: verified | partly supported | expert: citation accuracy | unsupported/answer (verifier) | blind rating (n) | not found correct | red-team warning | s/answer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C | 55 | 2.8 | 94% | 49% | 10% | – (n=0) | 1.4 | – | 7/10 | 20/20 | 20.1 |

## Synonym gain

- top-10 verses per question, 53 questions: 530 with the main name only, 530 with all names; **117** of the latter are reached only through a synonym (judge them in synonym_gain.csv, column new_relevant)

Every number is reported, including where C is not better than A or B (HANDOFF D14).
