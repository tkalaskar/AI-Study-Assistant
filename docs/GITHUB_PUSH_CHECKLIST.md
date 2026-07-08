# GitHub Push Checklist

Use this checklist before the first push.

## Local Checks

```bash
.venv/bin/python -m pytest backend evals
npm --prefix frontend run typecheck
npm --prefix frontend run build
docker compose --env-file .env.example config
```

## Secret Safety

- `.env` must stay ignored.
- Do not commit real API keys, database passwords, Chroma data, PostgreSQL data,
  or local vector indexes.
- If a real key was ever committed, rotate it before pushing.

## Recommended First Push

```bash
git init -b main
git add .
git status --short
git commit -m "Initial PDF RAG study assistant"
git remote add origin <your-github-repo-url>
git push -u origin main
```

If `.env` appears in `git status`, stop and fix `.gitignore` before committing.
