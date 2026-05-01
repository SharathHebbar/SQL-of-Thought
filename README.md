# 🧠 SQL of Thought

![SQL of Thought](demo_image.png)
**Natural language → Chain-of-Thought reasoning → DuckDB SQL → Insights**

A local agentic system that uses **Groq LLM** to reason step-by-step before generating SQL queries against open-source datasets loaded into **DuckDB**.

```
User question
     ↓
[Groq LLM] THINK → SCHEMA → SQL
     ↓
[DuckDB]  Execute SQL
     ↓
[Groq LLM] Interpret result
     ↓
Rich terminal output or Streamlit UI
```

---

## ✨ Features

- **SQL-of-Thought (SoT)**: LLM reasons out loud before writing SQL — reduces hallucinations
- **Self-correction**: If SQL fails, the agent automatically retries with the error message
- **Multi-dataset warehouse**: 5 open-source datasets pre-loaded into DuckDB
- **Two UIs**: Rich terminal REPL + optional Streamlit web app
- **Fully local**: DuckDB runs in-process, no server needed
- **Fast**: Groq inference is extremely fast (often < 1s)

---

## 🚀 Quick Start

### 1. Clone / copy this project

```bash
cd sql-of-thought
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set your Groq API key

```bash
cp .env.example .env
# Edit .env and add your GROQ_API_KEY
# Free key at: https://console.groq.com
```

### 4. Run

**Terminal REPL (recommended):**
```bash
python main.py
```

**Single question:**
```bash
python main.py --question "What is the survival rate by class on the Titanic?"
```

**Demo mode (runs 6 built-in questions):**
```bash
python main.py --demo
```

**Streamlit web UI:**
```bash
pip install streamlit
streamlit run app.py
```

---

## 🗄 Datasets

All datasets are downloaded automatically on first run from public GitHub URLs.

| Table | Description | Rows |
|-------|-------------|------|
| `titanic` | Passenger survival data | 891 |
| `tips` | Restaurant tipping data | 244 |
| `flights` | Monthly airline passengers (1949–1960) | 144 |
| `diamonds` | Diamond prices & attributes | 53,940 |
| `penguins` | Palmer penguin morphology | 344 |

Data is stored in `data/warehouse.duckdb` and `data/raw/*.csv`.

---

## 🧠 How SQL-of-Thought Works

Traditional text-to-SQL: `question → SQL`

SQL-of-Thought: `question → reasoning → SQL → result → interpretation`

The LLM is prompted to return structured JSON:

```json
{
  "thought": "Step-by-step analysis of the question: which tables are relevant,
              what aggregations are needed, any edge cases...",
  "sql": "SELECT passenger_class, AVG(survived) AS survival_rate FROM titanic ...",
  "explanation": "First class passengers survived at 63%, vs 47% in second class..."
}
```

This forces the model to plan before writing SQL, dramatically improving accuracy.

---

## 🤖 Models

Default: `llama-3.3-70b-versatile` (recommended, free tier, very fast)

Other options (set with `--model`):
- `llama3-70b-8192`
- `mixtral-8x7b-32768`
- `gemma2-9b-it`

---

## 📁 Project Structure

```
sql-of-thought/
├── main.py              # CLI REPL + single question runner
├── app.py               # Streamlit web UI
├── sql_of_thought.py    # Core SoT agent (Groq + DuckDB)
├── dataset_loader.py    # Dataset download + DuckDB loader
├── requirements.txt
├── .env.example
└── data/
    ├── warehouse.duckdb  # DuckDB file (auto-created)
    └── raw/              # CSV files (auto-downloaded)
        ├── titanic.csv
        ├── tips.csv
        ├── flights.csv
        ├── diamonds.csv
        └── penguins.csv
```

---

## 💡 Example Questions

```
What is the survival rate for each passenger class on the Titanic?
Which day of the week has the highest average tip percentage?
What were the top 5 months with the most airline passengers across all years?
What is the average price of diamonds for each cut quality?
How does penguin body mass differ by species and sex?
On the Titanic, did women survive at a higher rate than men in each class?
What percentage of Titanic passengers were in each embarkation port?
Which diamond color gets the best price per carat on average?
```

---

## 🔧 Extending

**Add your own dataset:**
```python
# In dataset_loader.py, add to DATASETS dict:
"my_data": {
    "url": "https://..../my_data.csv",
    "description": "My custom dataset",
    "local": "data/raw/my_data.csv",
}
```

**Use PostgreSQL instead of DuckDB:**
```python
# In sql_of_thought.py, swap duckdb.connect() for psycopg2.connect()
# and adjust the _execute_sql method accordingly.
```

---

## 📄 License

MIT — use freely, build cool things.