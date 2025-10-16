from openai import OpenAI
from sqlalchemy import create_engine, text
import re
import os

# =========================
# --- API KEYS / CONFIG ---
# =========================
os.environ["OPENAI_API_KEY"] = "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"
os.environ["OPENAI_BASE_URL"] = "https://openrouter.ai/api/v1"

# Create OpenAI client
client = OpenAI(
    base_url=os.environ["OPENAI_BASE_URL"],
    api_key=os.environ["OPENAI_API_KEY"]
)

# Database
DATABASE_URI = "mysql://root:03345265362@localhost/luxora"
engine = create_engine(DATABASE_URI)


# =========================
# --- DB HELPERS ---
# =========================
def get_tables():
    """Return all table names."""
    with engine.connect() as connection:
        result = connection.execute(text("SHOW TABLES;"))
        return [row[0] for row in result.fetchall()]


def get_schema(table_name):
    """Return schema of a table (columns)."""
    with engine.connect() as connection:
        result = connection.execute(text(f"SHOW COLUMNS FROM {table_name};"))
        return [(row[0], row[1]) for row in result.fetchall()]


# =========================
# --- AI INTERPRETER ---
# =========================
def interpret_prompt_with_ai(prompt, tables, schemas):
    """Generate a SQL query from user input using LLM."""
    schema_info = "\n".join(
        [f"Table `{tbl}`: {cols}" for tbl, cols in schemas.items()]
    )

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": (
                    f"You are an intelligent MySQL query generator.\n\n"
                    f"Database connection string: {DATABASE_URI}\n\n"
                    f"Schema:\n{schema_info}\n\n"
                    f"Rules:\n"
                    f"1. First, check available table names. If `products` exists, assume it contains product info.\n"
                    f"2. Always check schema before writing queries.\n"
                    f"3. When searching products, ALWAYS include both `name` and `description` fields.\n"
                    f"   Example: For 'red shirt', generate:\n"
                    f"   SELECT * FROM products WHERE (name LIKE '%red%' OR description LIKE '%red%')\n"
                    f"   AND (name LIKE '%shirt%' OR description LIKE '%shirt%');\n"
                    f"4. If user asks for product names only: SELECT name FROM products;\n"
                    f"5. Only output the SQL query. Do not explain anything."
                )
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0,
        max_tokens=200,
    )

    response_text = response.choices[0].message.content.strip()

    # Extract SQL inside ```sql ... ```
    sql_match = re.search(r"```sql\n(.*?)\n```", response_text, re.DOTALL)
    if sql_match:
        return sql_match.group(1).strip()
    return response_text


def execute_query(sql_query):
    """Execute SQL query and return results + columns."""
    with engine.connect() as connection:
        result = connection.execute(text(sql_query))
        return result.fetchall(), result.keys()


def results_to_natural_language(user_prompt, results, columns):
    """Convert raw SQL results into natural-language response."""
    if not results:
        return "I couldn’t find any matching results."

    rows_text = "\n".join([str(dict(zip(columns, row))) for row in results[:10]])

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant. Convert SQL query results into a clear, human-friendly answer. "
                    "Summarize concisely like answering a customer."
                )
            },
            {"role": "user", "content": f"User query: {user_prompt}\n\nDatabase results:\n{rows_text}"}
        ],
        temperature=0.3,
        max_tokens=200,
    )

    return response.choices[0].message.content.strip()


# =========================
# --- MAIN CHAT FUNCTION ---
# =========================
def chatting(user_prompt: str):
    """Main function to convert user input -> SQL -> DB results -> Natural language."""
    # Step A: Fetch tables + schemas
    tables = get_tables()
    schemas = {tbl: get_schema(tbl) for tbl in tables}

    # Step B: LLM generates SQL
    sql_query = interpret_prompt_with_ai(user_prompt, tables, schemas)
    print(f"\nGenerated SQL Query:\n{sql_query}")

    # Step C: Run SQL
    results, columns = execute_query(sql_query)

    # Step D: Convert to natural language
    answer = results_to_natural_language(user_prompt, results, columns)

    print("\nAnswer:")
    print(answer)
    return answer


# =========================
# --- CLI TEST ---
# =========================
if __name__ == "__main__":
    print("Welcome! Ask me about your database in plain English:")
    while True:
        user_input = input("> ")
        if user_input.lower() in ["exit", "quit"]:
            break
        chatting(user_input)
