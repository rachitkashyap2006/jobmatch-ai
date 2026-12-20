# Dataset

All data here is fictional and machine-generated. The labels come from a
rule-based scoring function, not from real recruiters or hiring results, so use
the data for building and testing the project, not for claims about real hiring.

| File | Rows | What it is |
|---|---|---|
| jobs.csv | 100 | The job catalog the app recommends from (10 jobs for each of 10 job families) |
| resumes.csv | 200 | Sample resumes with the true skills, years of experience and education level |
| training_pairs.csv | 2000 | 10 (resume, job) pairs per resume with a label: 0 = not relevant, 1 = partly relevant, 2 = highly relevant |

Used by `train_model.py` (to train the ranking model) and `evaluate.py`
(to measure accuracy). `jobs.csv` is also the job catalog used by the app.
