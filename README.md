# Mataba

Mataba is a Canadian legal-information application based on the KaziLaw FastAPI/Jinja2 application. It provides document review and Q&A for two legal domains:

- Employment law
- Residential tenant law

Both **Review** and **Q&A** use the same legal-domain selector. The selection is shared across the two pages and persisted in the browser so a change on one page is reflected on the other.

## Features

- Review a complete PDF, DOC or DOCX document, or paste a specific clause.
- Ask legal-information questions for the selected province or territory.
- Switch between employment law and residential tenant law in either workflow.
- Select one of Canada's 10 provinces or 3 territories.
- English and Canadian French interface copy.
- Responsive layout, keyboard-visible focus, light and dark modes, and text-size controls.
- Employment lawyer directory for employment and labour law.

## Residential-tenancy reference boundary

`data/canadian-residential-lease-laws.md` is the reference document supplied for this implementation. `residential_tenancy_data.py` contains the corresponding structured data used to build the AI context. It includes the jurisdiction, governing legislation, dispute body, rent-increase summary, maximum-deposit summary, and the three Canada-wide rules listed in the source.

The supplied document is a high-level summary. It does not include statutory section citations, official links, or detailed rules for every residential-tenancy issue. Mataba therefore instructs its residential-tenancy workflows not to invent section numbers, deadlines, procedures, exceptions, or URLs, and to identify when the supplied reference is insufficient. The source summary should be checked against current legislation and tribunal guidance before being relied on for a real dispute.

## Technology

- Python 3.11+
- FastAPI
- Jinja2 templates
- Google GenAI SDK
- PyMuPDF and python-docx for document text extraction
- Vercel-compatible FastAPI entry point (`main.py`)

The app uses server-rendered HTML, CSS, and vanilla JavaScript. No React or Node build step is required.

## Local setup

1. Create and activate a Python virtual environment.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Add a `.env` file in the project root:

   ```env
   GEMINI_API_KEY=your_gemini_api_key
   ```

4. Start the application:

   ```bash
   uvicorn main:app --reload --port 8000
   ```

5. Open `http://127.0.0.1:8000`.

## Main routes

- `/` — Mataba landing page
- `/audit` — document and clause review
- `/qa` — legal-information Q&A
- `/lawyers` — employment-law directory
- `/api/lawyers` — provincial lawyer-directory data

## Shared legal-domain preference

The selector is available on `/audit` and `/qa`. It is stored as `mataba-legal-domain` in local storage and `mataba_legal_domain` in a cookie. Both form submissions send the selected `legal_domain` to the FastAPI route; the server validates the value before calling the corresponding agent workflow.

## Deployment

`vercel.json` routes requests to the FastAPI application in `main.py`. Configure `GEMINI_API_KEY` as an environment variable in the deployment project. No API key should be committed to the repository.

When applying this overlay to the original KaziLaw source tree, run `python patch_legacy_branding.py` once from the project root. This updates the remaining legal-directory docstring and HTTP user-agent string that are retained in the unchanged source modules.
