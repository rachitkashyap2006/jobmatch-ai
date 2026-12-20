# Resume Analyzer and Job Matcher

A web app that reads a resume (PDF) and can:

1. **Match it with a job description** and show matched, partly covered and missing skills.
2. **Find the 5 best jobs** for the resume from a catalog of 100 jobs.
3. **Suggest what to learn** and find YouTube courses for the missing skills,
   in **English or Hindi** (the user chooses).

Your resume is processed in memory and is not saved anywhere.

**Tech used:** Python, FastAPI, scikit-learn (TF-IDF and Random Forest), pypdf / pdfminer,
React (Vite). No database and no Docker.

## Folder structure

```
backend/
  main.py                 the API (4 endpoints)
  pdf_text.py             reads text from the PDF
  skill_extractor.py      finds skills in text
  resume_parser.py        builds a profile: skills, education, experience, projects
  recommend_jobs.py       scores and ranks jobs
  train_model.py          trains the Random Forest (job_ranker.joblib)
  evaluate.py             prints accuracy numbers
  text_similarity.py      TF-IDF + cosine similarity
  skill_gap.py            exact / related / missing skills
  skill_knowledge.py      what to learn for each skill
  recommendation_engine.py  turns the gaps into a learning plan
  learning_resources.py   YouTube search (language aware)
  catalog.py              loads the job catalog
  data/claude_dataset/    jobs, resumes and labeled pairs (synthetic)
  tests/                  automatic tests
frontend/
  src/App.jsx             main page
  src/components/         result pages (match, jobs, profile, videos)
  src/api.js              calls to the backend
```

## How to run

You need Python 3.10+ and Node.js 20+.

**Backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
uvicorn main:app --reload
```

Open `backend/.env` and put your YouTube API key in it. Without a key the app
still works, only the "Find videos" button shows a message. Never upload or share `.env`.

The first start may take 5-15 seconds: if the saved model was made with a
different scikit-learn version, the server trains a new one automatically and saves it.

**Frontend** (second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The frontend expects the backend at http://127.0.0.1:8000
(change it with `VITE_API_URL` in `frontend/.env` if needed).

## How it works

**1. Reading the resume.** `pdf_text.py` extracts text with two libraries
(pypdf and pdfminer) and keeps the result that looks more like a resume, which helps with
two-column layouts. Scanned/image PDFs, password-protected and broken files give a clear message.

**2. Finding skills.** `skill_extractor.py` matches a vocabulary of about 170 skills with aliases
(`sklearn` = `scikit-learn`) and punctuation (`CI/CD`, `A/B Testing`). Words that are also normal
English ("go", "excel", "react") only count when the context shows a technology.

**3. Building the profile.** `resume_parser.py` splits the resume into sections and groups lines into
jobs, projects and degrees. Experience is calculated from the dates (month by month). A skill that
was *used* in a job or project counts more than one that is only *listed*.

**4. Ranking jobs.** For each job, `recommend_jobs.py` computes five scores: required skills,
preferred skills, text similarity, role keywords and experience fit. A Random Forest then
predicts the job relevance from 18 numbers made from these scores. The final score is
**80% Random Forest + 20% rule-based score**. If the model file is missing, only the rules are used.

**5. Learning plan and videos.** Missing skills become a learning plan with prerequisites, first steps and a
practice project. For YouTube, `learning_resources.py`:

- searches in the language the user chose (Hindi searches add "in Hindi" and use `relevanceLanguage=hi`),
- guesses each video's real language (Devanagari text, words like "Hindi", the language fields) and
  removes videos in the other language,
- requires the skill name in the video title, and skips short videos (under 20 minutes),
- ranks the rest by title match, length, views, like ratio, recency and whether it looks like a
  beginner course or a project course (depending on the user's level),
- allows at most 2 videos per channel,
- if fewer than 2 Hindi videos exist, adds English ones and tells the user,
- remembers results while the server runs, to save the free YouTube quota (10,000 units per day,
  one search costs 100).

## Accuracy

Run `python evaluate.py` in the `backend` folder to get these numbers again.

| What | Result |
|---|---|
| Skill extraction (precision / recall / F1) | 0.939 / 1.000 / 0.969 |
| Experience years within 1 year of the truth | 100% |
| Highest education level correct | 100% |

Job ranking, tested on resumes the model never saw (5-fold cross validation):

| Method | NDCG@5 | Recall@5 |
|---|---:|---:|
| Rules only (the older method) | 0.921 | 0.737 |
| Random Forest only | 0.963 | 0.783 |
| **Final (80% forest + 20% rules)** | **0.964** | **0.785** |

**Important:** the resumes, jobs and labels are synthetic and follow clean templates, and the labels
come from a rule-based generator. These numbers show the code works as designed; real resumes
will be messier and the accuracy will be lower. Precision@5 stays near 0.42 because each resume has
only about two "highly relevant" jobs among its 10 labeled jobs. The YouTube part could not be
tested against the real YouTube service here; it is tested with fake responses.

## Tests

```bash
cd backend
python -m pytest        # 63 tests
python evaluate.py      # accuracy numbers
python train_model.py   # retrain the ranking model
```

## Known limits

- Only text PDFs (no OCR). Very unusual resume layouts may miss some details.
- Only skills in the vocabulary are found; unknown skills are ignored.
- The job catalog has 100 fictional jobs. To use real jobs, replace `data/claude_dataset/jobs.csv`
  (same columns) and run `python train_model.py` again.
- The job scores are for ranking only, they are not the chance of getting hired.
- Video language detection is a best guess; some videos have no language information.
