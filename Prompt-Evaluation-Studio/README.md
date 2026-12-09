# 🎯 Prompt Evaluation Studio

> An **LLM-as-a-Judge** prompt evaluator with a bold *Industrial Neo-Brutalism* Streamlit interface, powered by the Groq API.

Prompt Evaluation Studio scores your prompts against six prompt-engineering criteria (**Role, Goal, Context, Constraints, Format, Style**), explains every score, lists strengths, weaknesses and missing components, gives recommendations, and writes an optimized version of your prompt that you can copy, download or load back into the editor.

---

## 📌 Table of Contents

1. [Project Overview](#-project-overview)
2. [Key Features](#-key-features)
3. [Technology Stack](#-technology-stack)
4. [Project Structure](#-project-structure)
5. [Installation](#-installation)
6. [Virtual Environment Setup](#-virtual-environment-setup)
7. [Groq API Key Configuration](#-groq-api-key-configuration)
8. [Running the Application](#-running-the-application)
9. [Screenshots](#-screenshots)
10. [Future Improvements](#-future-improvements)
11. [Author & Contributing](#-author--contributing)
12. [License](#-license)

---

## 🧭 Project Overview

Writing good prompts is a skill, and most people get little feedback on it. Prompt Evaluation Studio turns a large language model into a strict, structured judge:

1. Choose a **domain** (Business, HR, Marketing, Data Analytics, Software Development) and a **difficulty level** (Beginner, Intermediate, Advanced). Each combination is a concrete challenge (15 in total).
2. Write a prompt that solves the challenge.
3. The evaluation engine sends your prompt to Groq (`openai/gpt-oss-20b`, temperature `0.2`) and asks for a response that follows a **strict JSON schema**.
4. Each criterion gets a score from **0 to 10**. The **overall score is calculated in Python**, not by the model:

   ```text
   overall_score = round(sum_of_six_scores / 60 × 100)
   ```

5. The dashboard shows the score ring, per-criterion bars, a radar chart, explanations, findings and the optimized prompt.

## ✨ Key Features

- **Six-dimension scoring**: Role, Goal, Context, Constraints, Format and Style, each 0–10 with a written explanation.
- **Deterministic overall score**, computed in Python from the six model scores.
- **15 built-in challenges** across 5 domains × 3 difficulty levels, plus example starter prompts.
- **Structured feedback**: strengths, weaknesses, missing components and actionable recommendations.
- **Optimized prompt generation**: copy it, download it as `.txt`, or load it straight back into the editor.
- **Interactive dashboard**: animated score ring and counters, score bars, and a Plotly radar chart.
- **Session history**: every attempt is listed with score, domain, level and time; reopen any attempt, compare progress on a chart, and export scores as **CSV**.
- **Prompt library**: all challenges plus the optimized prompts generated during the session.
- **Settings**: reduce-motion toggle (also respects the OS setting), clear history, and evaluator facts read directly from the engine source.
- **Custom design system**: warm off-white `#F5F4EF`, near-black `#171717`, industrial orange `#FF6428`, grid grey `#DAD9D2`, success green `#B7E36B`; Space Grotesk, Inter and IBM Plex Mono.
- **Safe key handling**: the API key is read from the environment, never hard-coded, printed or sent to the browser.
- **Friendly error handling**: missing keys, invalid keys, rate limits, network failures and malformed model output each produce a clear message, and your prompt is kept.

## 🛠 Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.9+ |
| Web framework | [Streamlit](https://streamlit.io/) (`>=1.40,<1.50`) |
| LLM provider | [Groq API](https://console.groq.com/) via the official `groq` Python SDK |
| Model | `openai/gpt-oss-20b` (JSON-schema structured output) |
| Charts | [Plotly](https://plotly.com/python/) |
| Data handling | [Pandas](https://pandas.pydata.org/) (notebook analysis) |
| Configuration | `python-dotenv` + environment variables |
| Prototyping | Jupyter / Google Colab notebook |

## 📁 Project Structure

```text
Prompt-Evaluation-Studio/
│
├── app.py                      # Streamlit UI (Analyze, Dashboard, History, Library, Settings)
├── evaluation_engine.py        # Scenarios, criteria, Groq client and evaluate_prompt()
├── Prompt_Evaluator_up.ipynb   # Original Colab notebook (supplementary resource)
├── requirements.txt            # Python dependencies
├── README.md                   # Project documentation
├── .gitignore                  # Ignores secrets, virtual envs, caches and temp files
├── .env.example                # Template for your GROQ_API_KEY
└── LICENSE                     # MIT License
```

## 📦 Installation

**Prerequisites:** Python 3.9 or newer, `pip`, and a free Groq API key.

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/Prompt-Evaluation-Studio.git
cd Prompt-Evaluation-Studio
```

Then create a virtual environment (next section) and install the dependencies:

```bash
pip install -r requirements.txt
```

## 🐍 Virtual Environment Setup

Using a virtual environment keeps the project's packages separate from your system Python.

**Windows (PowerShell / Command Prompt)**

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

> If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

To leave the environment later, run `deactivate`.

## 🔑 Groq API Key Configuration

1. Create a free key at **https://console.groq.com/keys**.
2. Copy the example environment file:

   ```bash
   # macOS / Linux
   cp .env.example .env

   # Windows
   copy .env.example .env
   ```

3. Open `.env` and replace the placeholder:

   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

The app loads `.env` automatically. Alternatively you can set the variable in your shell:

```bash
# macOS / Linux
export GROQ_API_KEY="your_groq_api_key_here"

# Windows PowerShell
$env:GROQ_API_KEY="your_groq_api_key_here"
```

**Deploying on Streamlit Community Cloud?** Add `GROQ_API_KEY` under *App settings → Secrets* (or in a local `.streamlit/secrets.toml`). The app reads it from there when no environment variable is set.

> 🔒 `.env` and `.streamlit/secrets.toml` are listed in `.gitignore`. **Never commit your real API key.** If the key is missing, the app shows a clear setup message instead of crashing.

## 🚀 Running the Application

With the virtual environment active and the key configured:

```bash
streamlit run app.py
```

Streamlit opens the app at **http://localhost:8501**.

**How to use it:**

1. **Analyze**: pick a domain and difficulty, write your prompt (or load an example), then click **Analyze my prompt**.
2. **Dashboard**: review the overall score, the six score bars, the radar chart, per-criterion explanations, findings and the optimized prompt.
3. **History**: reopen earlier attempts, watch your score trend and export scores as CSV.
4. **Prompt Library**: start any of the 15 challenges or reuse an optimized prompt.
5. **Settings**: turn animations off, clear session history and see the evaluator configuration.

**Using the notebook:** `Prompt_Evaluator_up.ipynb` is the original Google Colab version. It reads the key from Colab Secrets (or a hidden prompt), generates the same `evaluation_engine.py` and `app.py`, includes offline tests that use a fake Groq client, and launches the app through Colab's port proxy. You do not need it to run the project locally.

## 🖼 Screenshots

> Replace the placeholders below with your own screenshots (for example, save them in a `docs/screenshots/` folder).

| Screen | Preview |
|---|---|
| Analyze (prompt studio) | `![Analyze](docs/screenshots/analyze.png)` |
| Dashboard (results) | `![Dashboard](docs/screenshots/dashboard.png)` |
| History | `![History](docs/screenshots/history.png)` |
| Prompt Library | `![Library](docs/screenshots/library.png)` |
| Settings | `![Settings](docs/screenshots/settings.png)` |

## 🔭 Future Improvements

- Persistent history (SQLite or a hosted database) so attempts survive browser sessions.
- User accounts and a personal progress dashboard.
- Model selector to compare judges (different Groq models, OpenAI, Anthropic, local models).
- Side-by-side comparison of two prompts or two attempts.
- Custom rubrics: user-defined criteria and weights.
- Batch evaluation of prompts from a CSV file.
- PDF report export for an evaluation.
- Automated test suite (pytest + Streamlit `AppTest`) and CI with GitHub Actions.
- Docker image for one-command deployment.

## 👤 Author & Contributing

**Author:** *Your Name* · [GitHub](https://github.com/<your-username>) · [LinkedIn](https://www.linkedin.com/in/<your-profile>)

Contributions are welcome:

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/my-improvement`
3. Commit your changes: `git commit -m "Add my improvement"`
4. Push the branch: `git push origin feature/my-improvement`
5. Open a Pull Request.

Please keep API keys out of commits, follow the existing code style, and describe what you changed and how you tested it. For bugs or ideas, open an issue.

## 📄 License

This project is licensed under the **MIT License**. See [`LICENSE`](LICENSE) for details.

---

<p align="center">Built with Python · Groq · Streamlit · Plotly · LLM-as-a-Judge</p>
