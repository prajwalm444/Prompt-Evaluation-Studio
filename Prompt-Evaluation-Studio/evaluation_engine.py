"""
evaluation_engine.py
====================
Prompt Evaluation Studio - evaluation engine.

This module is the single source of truth for the scenario data, the six
evaluation criteria and `evaluate_prompt()`.  The code in the three
"CANONICAL" blocks below is copied unchanged from the original, more complete
Streamlit implementation in the notebook (JSON-schema evaluation, six scored
dimensions, Python-calculated overall score).  Only the surrounding module
plumbing (docstring, imports, Groq client creation) is new.

The API key is read from the GROQ_API_KEY environment variable (a local
`.env` file is loaded automatically when python-dotenv is installed).  It is
never written to any file, never printed and never sent to the browser.
"""

import os
import json

from groq import Groq

try:  # optional: load GROQ_API_KEY from a local .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional; plain env vars still work
    pass


# ==================================================
# GROQ CLIENT  (key comes from the environment only)
# ==================================================

api_key = os.environ.get("GROQ_API_KEY", "").strip()

if not api_key:
    raise RuntimeError(
        "GROQ_API_KEY is not configured. "
        "Copy .env.example to .env and set GROQ_API_KEY, "
        "or export it as an environment variable."
    )

client = Groq(
    api_key=api_key
)


# ==================================================
# SCENARIO CATALOG  (titles + long descriptions from the notebook)
# ==================================================

SCENARIO_CATALOG = {

    "Business": {

        "Beginner": {
            "title": "Business Email",
            "description": """
Create a professional email explaining a one-week
project delay to a client.
"""
        },

        "Intermediate": {
            "title": "Meeting Summary",
            "description": """
Convert meeting notes into a structured summary
containing decisions, action items, owners and deadlines.
"""
        },

        "Advanced": {
            "title": "Executive Business Report",
            "description": """
Analyze quarterly business performance and create
an executive report containing insights, risks,
trends and recommendations.
"""
        }
    },

    "HR": {

        "Beginner": {
            "title": "Job Description",
            "description": """
Create a job description for a Python Developer.
"""
        },

        "Intermediate": {
            "title": "Interview Questions",
            "description": """
Generate structured interview questions for an AI/ML Engineer.
"""
        },

        "Advanced": {
            "title": "Candidate Evaluation",
            "description": """
Evaluate candidate interview responses against predefined
competencies and provide structured feedback.
"""
        }
    },

    "Marketing": {

        "Beginner": {
            "title": "Social Media Post",
            "description": """
Create a LinkedIn post announcing a new technology product.
"""
        },

        "Intermediate": {
            "title": "Marketing Campaign",
            "description": """
Design a marketing campaign for a new technology product.
"""
        },

        "Advanced": {
            "title": "Go-To-Market Strategy",
            "description": """
Analyze a target market and create a complete
go-to-market strategy.
"""
        }
    },

    "Data Analytics": {

        "Beginner": {
            "title": "Sales Summary",
            "description": """
Summarize monthly sales data.
"""
        },

        "Intermediate": {
            "title": "Business Insights",
            "description": """
Analyze sales data and identify trends,
patterns and anomalies.
"""
        },

        "Advanced": {
            "title": "Executive Analytics",
            "description": """
Analyze a business dataset and produce actionable
executive insights.
"""
        }
    },

    "Software Development": {

        "Beginner": {
            "title": "Python Function",
            "description": """
Generate a Python function to calculate factorial.
"""
        },

        "Intermediate": {
            "title": "REST API",
            "description": """
Create a REST API using Python and FastAPI.
"""
        },

        "Advanced": {
            "title": "Code Review",
            "description": """
Perform a detailed code review covering security,
performance, maintainability and coding standards.
"""
        }
    }
}


# Short title for every challenge (used by the UI next to the description).
SCENARIO_TITLES = {
    domain: {level: item["title"] for level, item in levels.items()}
    for domain, levels in SCENARIO_CATALOG.items()
}

LEVELS = ["Beginner", "Intermediate", "Advanced"]


# ==================================================
# CANONICAL SCENARIOS  (as used by the original Streamlit app)
# The text of SCENARIOS[domain][level] is what the evaluator receives.
# ==================================================

SCENARIOS = {

    "Business": {

        "Beginner":
        "Create a professional email explaining a project delay.",

        "Intermediate":
        "Convert meeting notes into decisions, action items, owners and deadlines.",

        "Advanced":
        "Analyze quarterly business performance and produce an executive report."
    },

    "HR": {

        "Beginner":
        "Create a job description for a Python Developer.",

        "Intermediate":
        "Generate interview questions for an AI/ML Engineer.",

        "Advanced":
        "Evaluate candidate interview responses against predefined competencies."
    },

    "Marketing": {

        "Beginner":
        "Create a LinkedIn post announcing a new product.",

        "Intermediate":
        "Design a marketing campaign for a technology product.",

        "Advanced":
        "Create a complete go-to-market strategy."
    },

    "Data Analytics": {

        "Beginner":
        "Summarize monthly sales data.",

        "Intermediate":
        "Analyze sales data and identify trends and anomalies.",

        "Advanced":
        "Analyze business data and produce actionable executive insights."
    },

    "Software Development": {

        "Beginner":
        "Generate a Python factorial function.",

        "Intermediate":
        "Create a REST API using Python and FastAPI.",

        "Advanced":
        "Perform a detailed code review covering security, performance and maintainability."
    }
}


# ==================================================
# CANONICAL CRITERIA  (as used by the original Streamlit app)
# ==================================================

CRITERIA = {

    "Role":
    "Does the prompt clearly define who the AI should act as?",

    "Goal":
    "Does the prompt clearly state what the AI needs to accomplish?",

    "Context":
    "Does the prompt provide sufficient background information?",

    "Constraints":
    "Does the prompt define rules or limitations?",

    "Format":
    "Does the prompt specify the expected output structure?",

    "Style":
    "Does the prompt specify tone or communication style?"
}


# ==================================================
# CANONICAL EVALUATION FUNCTION  (unchanged)
# Scores each criterion 0-10 via Groq JSON-schema output; the overall score
# is calculated here in Python: round(sum_of_six_scores / 60 * 100).
# ==================================================

def evaluate_prompt(
    prompt,
    scenario,
    level
):

    criteria_text = "\n".join(
        [
            f"{k}: {v}"
            for k, v in CRITERIA.items()
        ]
    )


    system_prompt = f"""

You are an expert Prompt Engineering evaluator.

Evaluate the user's prompt using:

{criteria_text}

Scenario:
{scenario}

Difficulty:
{level}

Scoring:

0-2 = Missing
3-4 = Weak
5-6 = Basic
7-8 = Good
9 = Excellent
10 = Outstanding

Provide:

1. Six scores
2. Explanation for each score
3. Strengths
4. Weaknesses
5. Missing components
6. Recommendations
7. Optimized prompt

Do not calculate the overall score.
Python will calculate it.

"""


    response = client.chat.completions.create(

        model="openai/gpt-oss-20b",

        messages=[

            {
                "role":
                "system",

                "content":
                system_prompt
            },

            {
                "role":
                "user",

                "content":
                f"Evaluate this prompt:\n\n{prompt}"
            }
        ],

        response_format={

            "type":
            "json_schema",

            "json_schema": {

                "name":
                "prompt_evaluation",

                "strict":
                True,

                "schema": {

                    "type":
                    "object",

                    "properties": {

                        "scores": {

                            "type":
                            "object",

                            "properties": {

                                "Role":
                                {"type": "number"},

                                "Goal":
                                {"type": "number"},

                                "Context":
                                {"type": "number"},

                                "Constraints":
                                {"type": "number"},

                                "Format":
                                {"type": "number"},

                                "Style":
                                {"type": "number"}

                            },

                            "required": [
                                "Role",
                                "Goal",
                                "Context",
                                "Constraints",
                                "Format",
                                "Style"
                            ],

                            "additionalProperties":
                            False
                        },

                        "explanations": {

                            "type":
                            "object",

                            "properties": {

                                "Role":
                                {"type": "string"},

                                "Goal":
                                {"type": "string"},

                                "Context":
                                {"type": "string"},

                                "Constraints":
                                {"type": "string"},

                                "Format":
                                {"type": "string"},

                                "Style":
                                {"type": "string"}

                            },

                            "required": [
                                "Role",
                                "Goal",
                                "Context",
                                "Constraints",
                                "Format",
                                "Style"
                            ],

                            "additionalProperties":
                            False
                        },

                        "strengths": {

                            "type":
                            "array",

                            "items":
                            {"type": "string"}
                        },

                        "weaknesses": {

                            "type":
                            "array",

                            "items":
                            {"type": "string"}
                        },

                        "missing_components": {

                            "type":
                            "array",

                            "items":
                            {"type": "string"}
                        },

                        "recommendations": {

                            "type":
                            "array",

                            "items":
                            {"type": "string"}
                        },

                        "optimized_prompt": {

                            "type":
                            "string"
                        }
                    },

                    "required": [
                        "scores",
                        "explanations",
                        "strengths",
                        "weaknesses",
                        "missing_components",
                        "recommendations",
                        "optimized_prompt"
                    ],

                    "additionalProperties":
                    False
                }
            }
        },

        temperature=0.2
    )


    result = json.loads(
        response
        .choices[0]
        .message
        .content
    )


    total = sum(
        result["scores"].values()
    )


    result["overall_score"] = round(
        total / 60 * 100
    )


    return result