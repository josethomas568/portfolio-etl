# Portfolio matcher

A small Streamlit app for job applications. It tracks where you applied, and it compares a job description with your GitHub projects to suggest which ones to show.

## What it does

- **Tracker:** log each application with its date, status and your own match score. You can edit the table in the app.
- **Matcher:** paste a job description. The app gets your public repositories from GitHub, asks Gemini to choose the 3 best matches, and drafts resume bullets for them.
- **Export:** download the result as a Markdown file.

## Run it

You need a free [Gemini API key](https://aistudio.google.com/apikey). Enter the key and your GitHub username in the sidebar.

```bash
git clone https://github.com/josethomas568/portfolio-etl
cd portfolio-etl
pip install streamlit pandas requests google-generativeai
streamlit run app.py
```

## Privacy

- The tracker data stays on your computer, in `job_tracker.json`. Git ignores that file.
- The matcher sends the job description and your public repository list to Google's Gemini API.

## Limits

- Gemini sees only the name, description and main language of each repository, not the code. Check every bullet against what you really did.
- The match score in the tracker is your own estimate. The app does not calculate it.
