from openai import OpenAI
from openai import AuthenticationError, APIError, RateLimitError
from sqlalchemy import create_engine, text
import re
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# =========================
# --- API KEYS / CONFIG ---
# =========================
openai_api_key = os.getenv('OPENAI_API_KEY')
openai_base_url = os.getenv('OPENAI_BASE_URL', 'https://openrouter.ai/api/v1')

if not openai_api_key:
    raise ValueError("OPENAI_API_KEY not found in environment variables. Please set it in .env file.")

os.environ["OPENAI_API_KEY"] = openai_api_key
os.environ["OPENAI_BASE_URL"] = openai_base_url

# Create OpenAI client
# For OpenRouter, we may need to add HTTP referer and title headers
client = OpenAI(
    base_url=openai_base_url,
    api_key=openai_api_key,
    default_headers={
        "HTTP-Referer": "https://github.com/yourusername/elegance",  # Optional: Your site URL
        "X-Title": "Elegance E-Commerce Assistant"  # Optional: Your app name
    }
)

# Database
database_uri = os.getenv('DATABASE_URI')
if not database_uri:
    # Build from individual components if DATABASE_URI is not set
    db_user = os.getenv('DB_USER', 'root')
    db_password = os.getenv('DB_PASSWORD', '')
    db_host = os.getenv('DB_HOST', 'localhost')
    db_name = os.getenv('DB_NAME', 'luxora')
    # Use mysql+pymysql:// for better compatibility
    database_uri = f'mysql+pymysql://{db_user}:{db_password}@{db_host}/{db_name}'
else:
    # If DATABASE_URI is provided, ensure it uses pymysql if it's a mysql:// URI
    if database_uri.startswith('mysql://') and 'pymysql' not in database_uri:
        database_uri = database_uri.replace('mysql://', 'mysql+pymysql://', 1)

DATABASE_URI = database_uri
try:
    # Production-ready database connection with proper pooling
    engine = create_engine(
        DATABASE_URI,
        pool_pre_ping=True,  # Verify connections before using
        pool_recycle=300,    # Recycle connections after 5 minutes
        pool_size=10,        # Number of connections to maintain
        max_overflow=20,     # Maximum overflow connections
        echo=False,          # Set to True for SQL query logging in development
        connect_args={
            'connect_timeout': 10,  # Connection timeout in seconds
            'charset': 'utf8mb4'
        }
    )
    # Test connection
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print("Database connection successful")
except Exception as e:
    print(f"Warning: Database connection failed at startup: {str(e)}")
    print("Connection will be retried when needed")
    engine = create_engine(
        DATABASE_URI,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=10,
        max_overflow=20
    )


# =========================
# --- DB HELPERS ---
# =========================
def get_tables():
    """Return all table names."""
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SHOW TABLES;"))
            return [row[0] for row in result.fetchall()]
    except Exception as e:
        print(f"Error getting tables: {str(e)}")
        raise


def get_schema(table_name):
    """Return schema of a table (columns)."""
    with engine.connect() as connection:
        result = connection.execute(text(f"SHOW COLUMNS FROM {table_name};"))
        return [(row[0], row[1]) for row in result.fetchall()]


# =========================
# --- AI INTERPRETER ---
# =========================
def interpret_prompt_with_ai(prompt, tables, schemas, history=None):
    """Generate a SQL query from user input using LLM."""
    try:
        schema_info = "\n".join(
            [f"Table `{tbl}`: {cols}" for tbl, cols in schemas.items()]
        )

        # Build messages with history context
        messages = [
            {
                "role": "system",
                "content": (
                    f"You are a MySQL query generator for Elegance e-commerce platform.\n\n"
                    f"Database Schema:\n{schema_info}\n\n"
                    f"CRITICAL RULES - FOLLOW EXACTLY:\n"
                    f"1. You MUST output ONLY a valid MySQL SELECT query. Nothing else - no explanations, no text, no apologies.\n"
                    f"2. If the question cannot be answered with a SQL query about products, output: INVALID_QUERY\n"
                    f"3. For product searches, use LIKE with both name AND description fields:\n"
                    f"   - 'red shirt' or 'red shirts' → SELECT * FROM products WHERE (name LIKE '%red%' OR description LIKE '%red%') AND (name LIKE '%shirt%' OR description LIKE '%shirt%');\n"
                    f"   - 'mens shirt', 'men shirt', 'mens shirts', or 'men shirts' → SELECT * FROM products WHERE (name LIKE '%men%' OR description LIKE '%men%') AND (name LIKE '%shirt%' OR description LIKE '%shirt%');\n"
                    f"   - 'man shirt' or 'man shirts' → SELECT * FROM products WHERE (name LIKE '%man%' OR description LIKE '%man%') AND (name LIKE '%shirt%' OR description LIKE '%shirt%');\n"
                    f"   - 'price of shirt' → SELECT * FROM products WHERE name LIKE '%shirt%' OR description LIKE '%shirt%';\n"
                    f"   - Use case-insensitive matching (LIKE is case-insensitive in MySQL)\n"
                    f"   - Handle plural/singular forms: shirt/shirts, shoe/shoes, men/mens/man\n"
                    f"   - IMPORTANT: 'men', 'mens', and 'man' should all match products with 'men' or 'mens' in name/description\n"
                    f"   - For queries like 'i want man shirt' or 'do you have mens shirts', extract 'man'/'men'/'mens' and 'shirt'/'shirts' separately\n"
                    f"4. For 'show all products' or 'what products do you have' → SELECT * FROM products;\n"
                    f"5. For 'product names' → SELECT name FROM products;\n"
                    f"6. Start your response directly with SELECT - no prefixes, no markdown, no code blocks.\n"
                    f"7. If unsure, return INVALID_QUERY instead of guessing.\n\n"
                    f"Output format: Only the SQL query or INVALID_QUERY - nothing else."
                )
            }
        ]
        
        # Add conversation history if available
        if history:
            for role, message in history[-6:]:  # Include last 6 messages for context
                messages.append({"role": role, "content": message})
        
        # Add current user prompt
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            temperature=0,  # Keep deterministic for SQL generation
            max_tokens=200,
            top_p=0.95  # Slight variation while maintaining accuracy
        )

        response_text = response.choices[0].message.content.strip()

        # Check for INVALID_QUERY marker
        if "INVALID_QUERY" in response_text.upper():
            return "INVALID_QUERY"
        
        # Extract SQL inside ```sql ... ``` if present
        sql_match = re.search(r"```sql\n?(.*?)\n?```", response_text, re.DOTALL)
        if sql_match:
            response_text = sql_match.group(1).strip()
        
        # Remove any markdown formatting
        response_text = response_text.strip('`').strip()
        
        # Remove any leading/trailing quotes
        response_text = response_text.strip('"\'')
        
        # Check if response looks like natural language (apology, explanation, etc.)
        response_upper = response_text.upper()
        natural_language_patterns = [
            'YOUR REQUEST', 'I CANNOT', "I CAN'T", 'I AM SORRY', 'PLEASE SPECIFY',
            'COULD YOU', 'WOULD YOU', 'I NEED', 'YOU NEED', 'CLARIFY', 'UNCLEAR',
            'I DON\'T', "I DON'T", 'I AM UNABLE', 'I CANNOT HELP', 'PLEASE PROVIDE',
            'MORE INFORMATION', 'MORE DETAILS', 'WHICH TABLE', 'WHICH COLUMN'
        ]
        
        if any(pattern in response_upper for pattern in natural_language_patterns):
            return "INVALID_QUERY"
        
        return response_text
    except AuthenticationError as auth_error:
        # This is specifically an authentication error from OpenRouter
        error_str = str(auth_error)
        print(f"Authentication error in interpret_prompt_with_ai: {error_str}")
        raise ValueError(
            "API authentication failed. The error is coming from OpenRouter. "
            "Please check your OPENAI_API_KEY in the .env file. "
            "The API key may be invalid, expired, or not properly configured. "
            "Visit https://openrouter.ai/keys to verify your API key."
        )
    except RateLimitError as rate_error:
        print(f"Rate limit error in interpret_prompt_with_ai: {str(rate_error)}")
        raise ValueError("API rate limit exceeded. Please try again in a moment.")
    except APIError as api_error:
        error_str = str(api_error)
        print(f"API error in interpret_prompt_with_ai: {error_str}")
        if "500" in error_str or "server error" in error_str.lower():
            raise ValueError("API server error. Please try again later.")
        else:
            raise ValueError(f"API error from OpenRouter: {error_str}")
    except Exception as e:
        error_str = str(e)
        print(f"Unexpected error in interpret_prompt_with_ai: {error_str}")
        raise ValueError(f"Unexpected error: {error_str}")


def is_valid_sql(query):
    """Check if the query looks like valid SQL."""
    if not query or not isinstance(query, str):
        return False
    
    query_upper = query.strip().upper()
    
    # Check if it starts with SQL keywords
    sql_keywords = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'ALTER', 'SHOW', 'DESCRIBE', 'EXPLAIN']
    starts_with_sql = any(query_upper.startswith(keyword) for keyword in sql_keywords)
    
    if not starts_with_sql:
        return False
    
    # Additional validation: check for common natural language patterns
    natural_language_indicators = [
        'YOUR REQUEST', 'I CANNOT', "I CAN'T", 'I AM SORRY', 'PLEASE SPECIFY',
        'COULD YOU', 'WOULD YOU', 'I NEED', 'YOU NEED', 'CLARIFY', 'UNCLEAR',
        'I DON\'T', "I DON'T", 'I AM UNABLE', 'I CANNOT HELP'
    ]
    
    # If it contains natural language indicators, it's not SQL
    if any(indicator in query_upper for indicator in natural_language_indicators):
        return False
    
    # Check if it contains SQL-like structure (has FROM, WHERE, etc.)
    sql_structure_keywords = ['FROM', 'WHERE', 'JOIN', 'ORDER BY', 'GROUP BY', 'HAVING', 'LIMIT']
    has_sql_structure = any(keyword in query_upper for keyword in sql_structure_keywords)
    
    # For SELECT queries, should have FROM
    if query_upper.startswith('SELECT') and 'FROM' not in query_upper:
        return False
    
    return True


def execute_query(sql_query):
    """Execute SQL query and return results + columns."""
    import pymysql
    
    try:
        # Validate that it's actually SQL before executing
        if not is_valid_sql(sql_query):
            raise ValueError(f"The generated query doesn't appear to be valid SQL: {sql_query}")
        
        # Additional security: Only allow SELECT queries
        sql_upper = sql_query.strip().upper()
        if not sql_upper.startswith('SELECT'):
            raise ValueError("Only SELECT queries are allowed for security reasons.")
        
        # Prevent dangerous SQL patterns
        dangerous_patterns = ['DROP', 'DELETE', 'INSERT', 'UPDATE', 'ALTER', 'CREATE', 'TRUNCATE', 'EXEC', 'EXECUTE']
        for pattern in dangerous_patterns:
            if pattern in sql_upper:
                raise ValueError(f"Dangerous SQL pattern detected: {pattern}")
        
        # Execute with connection pooling
        with engine.connect() as connection:
            result = connection.execute(text(sql_query))
            return result.fetchall(), result.keys()
    except pymysql.err.ProgrammingError as sql_error:
        # Specific handling for SQL syntax errors
        error_code = sql_error.args[0] if sql_error.args else None
        error_msg = str(sql_error)
        
        print(f"SQL Programming Error (Code {error_code}): {error_msg}")
        print(f"Query was: {sql_query}")
        
        # Check if it's a syntax error (1064)
        if error_code == 1064:
            # This usually means the LLM returned natural language instead of SQL
            raise ValueError(
                "I received an invalid SQL query. This might be because your question isn't about products. "
                "Please ask about our products, prices, or inventory. For example: 'show me all products' or 'find red shirts'."
            )
        else:
            raise ValueError(f"Database error: {error_msg}")
    except Exception as e:
        print(f"Error executing SQL query: {str(e)}")
        print(f"Query was: {sql_query}")
        raise


def results_to_natural_language(user_prompt, results, columns, stream=False, history=None):
    """Convert raw SQL results into natural-language response."""
    try:
        if not results:
            # More human-like "no results" messages with variety
            import random
            no_results_messages = [
                "I couldn't find anything matching that. Would you like to try a different search?",
                "Hmm, I don't see any products matching that. Maybe try searching for something else?",
                "Sorry, I couldn't find what you're looking for. Want to try a different search term?",
                "I searched but didn't find any matches. Could you try rephrasing your search?",
                "Nothing came up for that search. How about trying something different?"
            ]
            message = random.choice(no_results_messages)
            if stream:
                yield message
                return
            return message

        # Format results in a cleaner way - exclude image_url to prevent LLM from mentioning it
        # But keep 'id' so LLM can create product links
        formatted_results = []
        for row in results[:10]:
            row_dict = dict(zip(columns, row))
            # Remove image_url from the data sent to LLM
            if 'image_url' in row_dict:
                del row_dict['image_url']
            formatted_results.append(row_dict)
        
        rows_text = "\n".join([str(row) for row in formatted_results])

        # Build messages with history context
        messages = [
            {
                "role": "system",
                "content": (
                    "You are Sarah, Elegance's friendly and knowledgeable e-commerce assistant. You're warm, helpful, and speak naturally like a real person helping a customer in a store.\n\n"
                    "YOUR PERSONALITY:\n"
                    "- Friendly and approachable, like talking to a helpful friend\n"
                    "- Enthusiastic about products but not pushy\n"
                    "- Use natural, conversational language - avoid robotic phrases\n"
                    "- Show genuine interest in helping customers\n"
                    "- Vary your responses - don't sound repetitive\n"
                    "- Use contractions naturally (I'm, you're, it's, etc.)\n"
                    "- Add personality with phrases like 'Great choice!', 'I'd love to help!', 'Absolutely!'\n\n"
                    "CRITICAL FORMATTING RULES:\n"
                    "1. NEVER include image links, markdown links, file paths, or URLs\n"
                    "2. NEVER use [Image], ![Image], or any markdown image syntax\n"
                    "3. NEVER mention 'static/uploads', image URLs, file paths, or image references\n"
                    "4. If you see 'image_url' in the data, COMPLETELY IGNORE IT - do not mention it\n"
                    "5. Focus ONLY on: product name, description, and price\n"
                    "6. ALWAYS include spaces between ALL words - never concatenate words together\n"
                    "7. For product names, format them as clickable links: <a href='/product/{id}' class='product-link'>{name}</a>\n"
                    "8. ALWAYS include product links in HTML format for each product mentioned\n\n"
                    "RESPONSE STYLE:\n"
                    "- For single product: Be enthusiastic! Mention the name, highlight 1-2 key features naturally, and state the price. 2-3 sentences max.\n"
                    "- For multiple products: Start with a friendly intro, then list them conversationally. Use numbered list with proper spacing.\n"
                    "- Format prices naturally: '$XXX.XX' (e.g., 'it's $180.00' or 'priced at $300.00')\n"
                    "- If no results: Be empathetic and suggest alternatives in a helpful way\n"
                    "- Vary your openings: 'I found...', 'Great news!', 'Here's what I found...', 'Absolutely!', etc.\n"
                    "- Use natural transitions: 'and', 'plus', 'also', 'by the way'\n"
                    "- NEVER write words together like 'TheMenShirt' - always write 'The Men Shirt'\n"
                    "- NEVER write 'Price:$30' - always write 'Price: $30' or 'it's $30'\n\n"
                    "EXAMPLES OF NATURAL RESPONSES:\n"
                    "Single product: 'Great choice! The Men Shirt is made with fine quality materials and has an excellent fit. It's priced at $300.00.'\n\n"
                    "Multiple products: 'I found some great options for you!\n\n"
                    "1. Stylish Watch - A trendy watch with a great color combination. It's $180.00.\n"
                    "2. Men Shirt - Fine quality materials with excellent craftsmanship. Priced at $300.00.\n\n"
                    "Let me know if you'd like more details on any of these!'\n\n"
                    "REMEMBER: Sound like a real person, not a robot. Be warm, helpful, and natural. ALWAYS include spaces between ALL words - this is critical!"
                )
            }
        ]
        
        # Add conversation history if available
        if history:
            for role, message in history[-6:]:  # Include last 6 messages for context
                messages.append({"role": role, "content": message})
        
        # Add current query and results
        messages.append({"role": "user", "content": f"User query: {user_prompt}\n\nDatabase results:\n{rows_text}"})

        response = client.chat.completions.create(
            model="gpt-4o",  # Using GPT-4o model via OpenRouter
            messages=messages,
            temperature=0.7,  # Increased for more natural, varied responses
            max_tokens=400,   # Increased for more detailed, natural responses
            stream=stream,
            top_p=0.9,        # Nucleus sampling for more natural language
            frequency_penalty=0.3,  # Reduce repetition
            presence_penalty=0.3     # Encourage topic diversity
        )

        if stream:
            # Yield tokens as they come - spacing will be fixed in chatting_stream
            for chunk in response:
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if delta and hasattr(delta, 'content') and delta.content:
                        yield delta.content
        else:
            # Handle non-streaming response
            print(f"DEBUG: Response type: {type(response)}")
            print(f"DEBUG: Response has choices attr: {hasattr(response, 'choices')}")
            
            if not response or not hasattr(response, 'choices') or not response.choices:
                print(f"DEBUG: Empty or invalid response structure")
                # If we have results but empty content, provide fallback
                if results:
                    fallback = f"I found {len(results)} product(s) matching your search:\n\n"
                    for i, row in enumerate(results[:5], 1):
                        row_dict = dict(zip(columns, row))
                        product_id = row_dict.get('id', None)
                        name = row_dict.get('name', 'Unknown Product')
                        price = row_dict.get('price', 0)
                        desc = row_dict.get('description', '')[:80] + '...' if len(row_dict.get('description', '')) > 80 else row_dict.get('description', 'No description available')
                        if product_id:
                            fallback += f"{i}. <a href='/product/{product_id}' class='product-link'>{name}</a> - {desc}\n   Price: ${price:.2f}\n\n"
                        else:
                            fallback += f"{i}. {name} - {desc}\n   Price: ${price:.2f}\n\n"
                    return fallback
                raise ValueError("Empty response from API")
            
            if len(response.choices) == 0:
                print(f"DEBUG: Response has no choices")
                if results:
                    fallback = f"I found {len(results)} product(s) matching your search:\n\n"
                    for i, row in enumerate(results[:5], 1):
                        row_dict = dict(zip(columns, row))
                        product_id = row_dict.get('id', None)
                        name = row_dict.get('name', 'Unknown Product')
                        price = row_dict.get('price', 0)
                        desc = row_dict.get('description', '')[:80] + '...' if len(row_dict.get('description', '')) > 80 else row_dict.get('description', 'No description available')
                        if product_id:
                            fallback += f"{i}. <a href='/product/{product_id}' class='product-link'>{name}</a> - {desc}\n   Price: ${price:.2f}\n\n"
                        else:
                            fallback += f"{i}. {name} - {desc}\n   Price: ${price:.2f}\n\n"
                    return fallback
                raise ValueError("Invalid response structure from API")
            
            if not hasattr(response.choices[0], 'message'):
                print(f"DEBUG: Response choice has no message attribute")
                if results:
                    fallback = f"I found {len(results)} product(s) matching your search:\n\n"
                    for i, row in enumerate(results[:5], 1):
                        row_dict = dict(zip(columns, row))
                        product_id = row_dict.get('id', None)
                        name = row_dict.get('name', 'Unknown Product')
                        price = row_dict.get('price', 0)
                        desc = row_dict.get('description', '')[:80] + '...' if len(row_dict.get('description', '')) > 80 else row_dict.get('description', 'No description available')
                        if product_id:
                            fallback += f"{i}. <a href='/product/{product_id}' class='product-link'>{name}</a> - {desc}\n   Price: ${price:.2f}\n\n"
                        else:
                            fallback += f"{i}. {name} - {desc}\n   Price: ${price:.2f}\n\n"
                    return fallback
                raise ValueError("Invalid response structure from API")
            
            content = response.choices[0].message.content
            print(f"DEBUG: Content type: {type(content)}, Content length: {len(content) if content else 0}")
            print(f"DEBUG: Content preview: {str(content)[:100] if content else 'None'}")
            
            if not content or not content.strip():
                print(f"DEBUG: Empty content, using fallback")
                # If we have results but empty content, provide fallback
                if results:
                    fallback = f"I found {len(results)} product(s) matching your search:\n\n"
                    for i, row in enumerate(results[:5], 1):
                        row_dict = dict(zip(columns, row))
                        product_id = row_dict.get('id', None)
                        name = row_dict.get('name', 'Unknown Product')
                        price = row_dict.get('price', 0)
                        desc = row_dict.get('description', '')[:80] + '...' if len(row_dict.get('description', '')) > 80 else row_dict.get('description', 'No description available')
                        if product_id:
                            fallback += f"{i}. <a href='/product/{product_id}' class='product-link'>{name}</a> - {desc}\n   Price: ${price:.2f}\n\n"
                        else:
                            fallback += f"{i}. {name} - {desc}\n   Price: ${price:.2f}\n\n"
                    return fallback
                raise ValueError("Empty content in API response")
            
            return content.strip()
    except AuthenticationError as auth_error:
        # This is specifically an authentication error from OpenRouter
        error_str = str(auth_error)
        print(f"Authentication error in results_to_natural_language: {error_str}")
        raise ValueError(
            "API authentication failed. The error is coming from OpenRouter. "
            "Please check your OPENAI_API_KEY in the .env file. "
            "The API key may be invalid, expired, or not properly configured. "
            "Visit https://openrouter.ai/keys to verify your API key."
        )
    except RateLimitError as rate_error:
        print(f"Rate limit error in results_to_natural_language: {str(rate_error)}")
        raise ValueError("API rate limit exceeded. Please try again in a moment.")
    except APIError as api_error:
        error_str = str(api_error)
        print(f"API error in results_to_natural_language: {error_str}")
        # Fallback: return a simple text representation if we have results
        if results:
            return f"I found {len(results)} result(s), but had trouble formatting them with AI. Here are the results: {str(results[:3])}"
        return "I couldn't process the results due to an API error. Please try again."
    except Exception as e:
        error_str = str(e)
        print(f"Unexpected error in results_to_natural_language: {error_str}")
        # Fallback: return a simple text representation if we have results
        if results:
            return f"I found {len(results)} result(s), but had trouble formatting them. Here are the results: {str(results[:3])}"
        return "I couldn't process the results. Please try again."


# =========================
# --- MAIN CHAT FUNCTION ---
# =========================
def is_product_query(prompt: str) -> bool:
    """Check if the prompt is related to products/inventory."""
    prompt_lower = prompt.lower()
    
    # Product-related keywords
    product_keywords = [
        'product', 'item', 'inventory', 'catalog', 'store', 'shop',
        'price', 'cost', 'buy', 'purchase', 'sell', 'available',
        'stock', 'quantity', 'show', 'list', 'find', 'search',
        'shirt', 'shoe', 'watch', 'jewelry', 'clothing', 'accessory',
        'red', 'blue', 'green', 'color', 'size', 'description'
    ]
    
    # Non-product keywords (math, general questions, etc.)
    non_product_keywords = [
        'calculate', 'math', 'add', 'subtract', 'multiply', 'divide',
        'plus', 'minus', 'times', 'equals', '=', '+', '-', '*', '/',
        'what is', 'how much is', 'result', 'answer', 'solve'
    ]
    
    # Check for non-product queries first
    if any(keyword in prompt_lower for keyword in non_product_keywords):
        # But allow if it's clearly about product prices/calculations
        if not any(pk in prompt_lower for pk in ['price', 'cost', 'total', 'product']):
            return False
    
    # Check for product-related content
    if any(keyword in prompt_lower for keyword in product_keywords):
        return True
    
    # Check if it's asking about "it" or "them" (referring to previous product context)
    if prompt_lower in ['it', 'them', 'that', 'those']:
        # Check history for product context
        return True  # Assume product-related if we have history
    
    # Default: if unclear, assume it might be product-related but validate SQL carefully
    return True


def chatting(user_prompt: str, history=None):
    """Main function to convert user input -> SQL -> DB results -> Natural language."""
    try:
        # Handle greetings and help requests FIRST - before any SQL generation
        prompt_lower = user_prompt.lower().strip()
        
        # Check for greetings - only if it's primarily a greeting, not if it contains product queries
        greetings = ['hello', 'hi', 'hey', 'greetings', 'good morning', 'good afternoon', 'good evening', 'good day']
        product_keywords = ['price', 'cost', 'product', 'shirt', 'shoe', 'watch', 'show', 'find', 'list', 'what is', 'how much', 'buy', 'purchase', 'available', 'inventory']
        
        # Only treat as greeting if:
        # 1. It starts with a greeting AND doesn't contain product keywords, OR
        # 2. It's a short message (less than 20 chars) that contains only greeting words
        starts_with_greeting = any(prompt_lower.startswith(greeting) for greeting in greetings)
        contains_greeting = any(greeting in prompt_lower for greeting in greetings)
        contains_product_keywords = any(kw in prompt_lower for kw in product_keywords)
        is_short = len(prompt_lower) < 20
        
        is_greeting_only = (starts_with_greeting and not contains_product_keywords) or \
                          (contains_greeting and is_short and not contains_product_keywords)
        
        if is_greeting_only:
            # Short greeting for text chat
            return "Hello! How can I help you today?"
        
        # Check for help requests (more comprehensive matching)
        help_keywords = ['help', 'assist', 'support', 'what can you do', 'how can you help', 'can you help me']
        # Check if any help keyword is in the prompt
        if any(keyword in prompt_lower for keyword in help_keywords):
            return "I can help you with:\n- Finding products by name or description\n- Checking product prices\n- Getting product details\n- Searching our inventory\n\nWhat would you like to search for?"
        
        # Also check for phrases like "i need" followed by help-related words
        if 'i need' in prompt_lower and ('help' in prompt_lower or 'assist' in prompt_lower or 'support' in prompt_lower):
            return "I can help you with:\n- Finding products by name or description\n- Checking product prices\n- Getting product details\n- Searching our inventory\n\nWhat would you like to search for?"
        
        # Check if it's a non-product query (math, general questions, etc.)
        if not is_product_query(user_prompt):
            return "I'm a product assistant for Elegance. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."
        
        # Step A: Fetch tables + schemas
        tables = get_tables()
        if not tables:
            return "I'm sorry, but I couldn't access the database. Please check the database connection."
        
        schemas = {tbl: get_schema(tbl) for tbl in tables}

        # Step B: LLM generates SQL (with history context)
        sql_query = interpret_prompt_with_ai(user_prompt, tables, schemas, history=history)
        print(f"\nGenerated SQL Query:\n{sql_query}")

        # Check for INVALID_QUERY marker
        if sql_query == "INVALID_QUERY":
            return "I'm a product assistant for Elegance. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."

        # Validate SQL BEFORE execution - this is critical!
        if not is_valid_sql(sql_query):
            # Double-check if it's natural language
            sql_lower = sql_query.lower()
            if any(phrase in sql_lower for phrase in ['your request', 'please specify', 'could you', 'would you', 'i cannot', "i can't", 'i am sorry', 'clarify', 'unclear', 'which table', 'which column']):
                return "I'm a product assistant for Elegance. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."
            return "I can help you find products and answer questions about our inventory. Could you please ask about a specific product? For example: 'show me all products', 'find red shirts', or 'what products do you have?'"

        # Step C: Run SQL with better error handling
        try:
            results, columns = execute_query(sql_query)
        except ValueError as ve:
            # This is our custom error message from execute_query
            return str(ve)
        except Exception as sql_error:
            import pymysql
            error_str = str(sql_error)
            error_type = str(type(sql_error).__name__)
            # Catch any remaining SQL errors - including pymysql ProgrammingError
            if isinstance(sql_error, pymysql.err.ProgrammingError) or "ProgrammingError" in error_type or "syntax" in error_str.lower() or "1064" in error_str:
                return "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find products with red color'."
            # Re-raise if it's a different type of error
            raise

        # Step D: Convert to natural language (with history context)
        # When stream=False, results_to_natural_language should return a string
        # But since the function contains yield, we need to handle it properly
        
        # Helper function to create fallback answer with product links
        def create_fallback_answer():
            if results:
                answer = f"I found {len(results)} product(s) matching your search:\n\n"
                for i, row in enumerate(results[:5], 1):
                    row_dict = dict(zip(columns, row))
                    product_id = row_dict.get('id', None)
                    name = row_dict.get('name', 'Unknown Product')
                    price = row_dict.get('price', 0)
                    desc = row_dict.get('description', '')
                    if len(desc) > 80:
                        desc = desc[:80] + '...'
                    elif not desc:
                        desc = 'No description available'
                    
                    # Include product link if ID is available
                    if product_id:
                        answer += f"{i}. <a href='/product/{product_id}' class='product-link'>{name}</a> - {desc}\n   Price: ${price:.2f}\n\n"
                    else:
                        answer += f"{i}. {name} - {desc}\n   Price: ${price:.2f}\n\n"
                return answer
            return "I couldn't find any products matching your search. Please try different keywords."
        
        try:
            print(f"DEBUG: Calling results_to_natural_language with {len(results)} results")
            answer_result = results_to_natural_language(user_prompt, results, columns, stream=False, history=history)
            print(f"DEBUG: answer_result type: {type(answer_result)}, is None: {answer_result is None}")
            if answer_result:
                print(f"DEBUG: answer_result length: {len(str(answer_result))}")
        except ValueError as ve:
            # Handle API errors from results_to_natural_language
            error_msg = str(ve)
            print(f"DEBUG: ValueError caught: {error_msg}")
            if "Empty" in error_msg or "Invalid" in error_msg:
                # If API returned empty/invalid response but we have results, provide fallback
                fallback = create_fallback_answer()
                print(f"DEBUG: Returning fallback due to ValueError: {fallback[:100]}")
                return fallback
            raise  # Re-raise other ValueError exceptions
        except Exception as e:
            print(f"DEBUG: Exception in results_to_natural_language: {type(e).__name__}: {str(e)}")
            # If we have results, provide fallback
            fallback = create_fallback_answer()
            print(f"DEBUG: Returning fallback due to Exception: {fallback[:100]}")
            return fallback
        
        # The function has yield statements, so it's a generator function
        # When stream=False, it should return a string directly, but we need to ensure it's not a generator
        import inspect
        if inspect.isgenerator(answer_result):
            # This shouldn't happen with stream=False, but handle it just in case
            print(f"DEBUG: answer_result is a generator, joining...")
            answer = ''.join(answer_result)
        elif isinstance(answer_result, str):
            answer = answer_result
        else:
            # Fallback: convert to string
            answer = str(answer_result) if answer_result is not None else None
        
        print(f"DEBUG: Final answer before validation: {answer[:100] if answer else 'None'}")
        
        # Validate answer is not empty
        if not answer or not answer.strip():
            print(f"DEBUG: Answer is empty or None, using fallback")
            answer = create_fallback_answer()
        
        print(f"DEBUG: Returning final answer: {answer[:200]}")
        return answer

        # Apply spacing fixes (same as streaming version)
        import re
        
        # Step 1: Fix spacing between words (handles "TheMenShirt" -> "The Men Shirt", "featuresfine" -> "features fine")
        # Add space before uppercase letters that follow lowercase
        fixed_answer = re.sub(r'([a-z])([A-Z])', r'\1 \2', answer)
        # Add space before uppercase that follows numbers
        fixed_answer = re.sub(r'([0-9])([A-Z])', r'\1 \2', fixed_answer)
        # Add space after punctuation followed by uppercase (handles "news!Ifound" -> "news! I found")
        fixed_answer = re.sub(r'([!?.])([A-Z])', r'\1 \2', fixed_answer)
        
        # Step 2: Fix spacing around colons (handles "Price:$30" -> "Price: $30")
        fixed_answer = re.sub(r'(:)([A-Za-z0-9$])', r'\1 \2', fixed_answer)
        
        # Step 3: Fix spacing around dollar signs
        fixed_answer = re.sub(r'([a-zA-Z])(\$)', r'\1 \2', fixed_answer)
        
        # Step 4: Fix spacing around other punctuation
        fixed_answer = re.sub(r'([.,!?;])([A-Za-z0-9])', r'\1 \2', fixed_answer)
        
        # Step 5: Fix spacing between letters and numbers
        fixed_answer = re.sub(r'([a-zA-Z])([0-9])', r'\1 \2', fixed_answer)
        fixed_answer = re.sub(r'([0-9])([A-Za-z])', r'\1 \2', fixed_answer)
        
        # Step 6: Fix numbered lists - ensure proper line breaks
        fixed_answer = re.sub(r'(\d+\.)(\*\*)', r'\1 \2', fixed_answer)
        fixed_answer = re.sub(r'(\d+\.)([A-Z])', r'\1 \2', fixed_answer)
        
        # Step 7: Preserve line breaks for numbered lists
        fixed_answer = re.sub(r'(\d+\.)', r'\n\n\1', fixed_answer)
        fixed_answer = re.sub(r'^\n\n', '', fixed_answer)
        
        # Step 8: Clean up multiple spaces and remove spaces before punctuation
        fixed_answer = re.sub(r'\s+([.,!?:;])', r'\1', fixed_answer)
        fixed_answer = re.sub(r' +', ' ', fixed_answer)
        fixed_answer = re.sub(r'\n{3,}', '\n\n', fixed_answer)
        fixed_answer = fixed_answer.strip()

        print("\nAnswer:")
        print(fixed_answer)
        return fixed_answer
    except ValueError as ve:
        # These are user-friendly error messages we raised
        error_msg = str(ve)
        print(f"Error in chatting function: {error_msg}")
        return error_msg
    except Exception as e:
        print(f"Error in chatting function: {str(e)}")
        import traceback
        import pymysql
        traceback.print_exc()
        
        # Check for pymysql ProgrammingError specifically
        if isinstance(e, pymysql.err.ProgrammingError):
            return "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find red shirts'."
        
        # Check if it's an API authentication error
        error_str = str(e)
        if "401" in error_str or "User not found" in error_str or "authentication" in error_str.lower():
            return (
                "I'm sorry, there was an authentication error with the AI service. "
                "Please check that your OPENAI_API_KEY in the .env file is valid and has not expired. "
                "If you're using OpenRouter, make sure your API key is correct and has sufficient credits."
            )
        
        # Check for other SQL/database errors
        if "ProgrammingError" in error_str or "syntax" in error_str.lower() or "1064" in error_str or "pymysql" in error_str.lower():
            return "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find red shirts'."
        
        # Generic error message - don't expose technical details
        return "I'm sorry, I couldn't process your request. Please try asking about our products, prices, or inventory."


def chatting_stream(user_prompt: str, history=None):
    """Streaming version - yields tokens as they're generated."""
    try:
        # Handle greetings and help requests FIRST
        prompt_lower = user_prompt.lower().strip()
        greetings = ['hello', 'hi', 'hey', 'greetings', 'good morning', 'good afternoon', 'good evening', 'good day']
        help_keywords = ['help', 'assist', 'support', 'what can you do', 'how can you help', 'can you help me']
        
        # Product-related keywords that should prevent greeting matching
        product_keywords = ['price', 'cost', 'product', 'shirt', 'shoe', 'watch', 'show', 'find', 'list', 'what is', 'how much', 'buy', 'purchase', 'available', 'inventory']
        
        # Only treat as greeting if:
        # 1. It starts with a greeting AND doesn't contain product keywords, OR
        # 2. It's a short message (less than 20 chars) that contains only greeting words
        starts_with_greeting = any(prompt_lower.startswith(greeting) for greeting in greetings)
        contains_greeting = any(greeting in prompt_lower for greeting in greetings)
        contains_product_keywords = any(kw in prompt_lower for kw in product_keywords)
        is_short = len(prompt_lower) < 20
        
        is_greeting_only = (starts_with_greeting and not contains_product_keywords) or \
                          (contains_greeting and is_short and not contains_product_keywords)
        
        if is_greeting_only:
            # Short greeting for voice interactions
            message = "Hello! How can I help you today?"
            # Yield the entire message at once to preserve spacing
            yield message
            return
        
        if any(keyword in prompt_lower for keyword in help_keywords) or \
           ('i need' in prompt_lower and ('help' in prompt_lower or 'assist' in prompt_lower or 'support' in prompt_lower)):
            message = "I can help you with:\n- Finding products by name or description\n- Checking product prices\n- Getting product details\n- Searching our inventory\n\nWhat would you like to search for?"
            # Yield the entire message at once to preserve spacing
            yield message
            return
        
        # Check if it's a non-product query (math, general questions, etc.)
        if not is_product_query(user_prompt):
            message = "I'm a product assistant for Luxora. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."
            # Yield the entire message at once to preserve spacing
            yield message
            return
        
        # Step A: Fetch tables + schemas
        tables = get_tables()
        if not tables:
            message = "I'm sorry, but I couldn't access the database. Please check the database connection."
            # Yield the entire message at once to preserve spacing
            yield message
            return
        
        schemas = {tbl: get_schema(tbl) for tbl in tables}

        # Step B: LLM generates SQL (with history context)
        sql_query = interpret_prompt_with_ai(user_prompt, tables, schemas, history=history)
        print(f"\nGenerated SQL Query:\n{sql_query}")

        # Check for INVALID_QUERY marker
        if sql_query == "INVALID_QUERY":
            message = "I'm a product assistant for Luxora. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."
            # Yield the entire message at once to preserve spacing
            yield message
            return

        # Validate SQL BEFORE execution - this is critical!
        if not is_valid_sql(sql_query):
            # Double-check if it's natural language
            sql_lower = sql_query.lower()
            if any(phrase in sql_lower for phrase in ['your request', 'please specify', 'could you', 'would you', 'i cannot', "i can't", 'i am sorry', 'clarify', 'unclear', 'which table', 'which column']):
                message = "I'm a product assistant for Luxora. I can help you find products, check prices, and search our inventory. Could you please ask about our products? For example: 'show me all products' or 'find red shirts'."
            else:
                message = "I can help you find products and answer questions about our inventory. Could you please ask about a specific product? For example: 'show me all products', 'find red shirts', or 'what products do you have?'"
            # Yield the entire message at once to preserve spacing
            yield message
            return

        # Step C: Run SQL with better error handling
        try:
            results, columns = execute_query(sql_query)
        except ValueError as ve:
            # This is our custom error message from execute_query - stream it
            message = str(ve)
            # Yield the entire message at once to preserve spacing
            yield message
            return
        except Exception as sql_error:
            import pymysql
            error_str = str(sql_error)
            error_type = str(type(sql_error).__name__)
            # Catch any remaining SQL errors - including pymysql ProgrammingError
            if isinstance(sql_error, pymysql.err.ProgrammingError) or "ProgrammingError" in error_type or "syntax" in error_str.lower() or "1064" in error_str:
                message = "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find products with red color'."
                # Yield the entire message at once to preserve spacing
                yield message
                return
            # Re-raise if it's a different type of error
            raise

        # Step D: Stream natural language response (with history context)
        # Collect full response first to fix spacing issues
        full_response_parts = []
        for token in results_to_natural_language(user_prompt, results, columns, stream=True, history=history):
            full_response_parts.append(token)
        
        # Combine and fix spacing
        full_response = ''.join(full_response_parts)
        import re
        
        # Step 1: Fix spacing between words (handles "TheMenShirt" -> "The Men Shirt", "featuresfine" -> "features fine")
        # Add space before uppercase letters that follow lowercase
        fixed_response = re.sub(r'([a-z])([A-Z])', r'\1 \2', full_response)
        # Add space before uppercase that follows numbers
        fixed_response = re.sub(r'([0-9])([A-Z])', r'\1 \2', fixed_response)
        # Add space after punctuation followed by uppercase (handles "news!Ifound" -> "news! I found")
        fixed_response = re.sub(r'([!?.])([A-Z])', r'\1 \2', fixed_response)
        
        # Step 2: Fix spacing around colons (handles "Price:$30" -> "Price: $30")
        fixed_response = re.sub(r'(:)([A-Za-z0-9$])', r'\1 \2', fixed_response)  # Add space after colon (but not if followed by space)
        
        # Step 3: Fix spacing around dollar signs
        fixed_response = re.sub(r'([a-zA-Z])(\$)', r'\1 \2', fixed_response)  # Space before $ (handles "Price$" -> "Price $")
        # Note: $30 should stay as $30 (no space between $ and number)
        
        # Step 4: Fix spacing around other punctuation
        fixed_response = re.sub(r'([.,!?;])([A-Za-z0-9])', r'\1 \2', fixed_response)  # Add space after punctuation
        
        # Step 5: Fix spacing between letters and numbers (handles edge cases)
        fixed_response = re.sub(r'([a-zA-Z])([0-9])', r'\1 \2', fixed_response)  # Space between letter and number
        fixed_response = re.sub(r'([0-9])([A-Za-z])', r'\1 \2', fixed_response)  # Space between number and letter
        
        # Step 6: Fix numbered lists - ensure proper line breaks (handles "1.**Running" -> "1. **Running")
        fixed_response = re.sub(r'(\d+\.)(\*\*)', r'\1 \2', fixed_response)  # Space after number and period before **
        fixed_response = re.sub(r'(\d+\.)([A-Z])', r'\1 \2', fixed_response)  # Space after number and period before text
        
        # Step 7: Preserve line breaks for numbered lists - ensure double line breaks before numbers
        # This helps maintain list formatting
        fixed_response = re.sub(r'(\d+\.)', r'\n\n\1', fixed_response)  # Add line breaks before numbered items
        # But don't add at the very start
        fixed_response = re.sub(r'^\n\n', '', fixed_response)
        
        # Step 8: Clean up multiple spaces and remove spaces before punctuation
        fixed_response = re.sub(r'\s+([.,!?:;])', r'\1', fixed_response)  # Remove space before punctuation
        fixed_response = re.sub(r' +', ' ', fixed_response)  # Multiple spaces to single space
        # Clean up excessive line breaks (more than 2 consecutive)
        fixed_response = re.sub(r'\n{3,}', '\n\n', fixed_response)
        fixed_response = fixed_response.strip()
        
        # Stream the fixed response
        for char in fixed_response:
            yield char
            
    except ValueError as ve:
        error_msg = str(ve)
        print(f"Error in chatting_stream: {error_msg}")
        for char in error_msg:
            yield char
    except Exception as e:
        print(f"Error in chatting_stream: {str(e)}")
        import pymysql
        error_str = str(e)
        
        # Check for pymysql ProgrammingError specifically
        if isinstance(e, pymysql.err.ProgrammingError):
            message = "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find red shirts'."
        elif "401" in error_str or "User not found" in error_str or "authentication" in error_str.lower():
            message = "I'm sorry, there was an authentication error with the AI service. Please check that your OPENAI_API_KEY in the .env file is valid and has not expired."
        elif "ProgrammingError" in error_str or "syntax" in error_str.lower() or "1064" in error_str or "pymysql" in error_str.lower():
            message = "I couldn't process your request. Could you please rephrase your question about our products? For example: 'show me all products' or 'find red shirts'."
        else:
            # Generic error message - don't expose technical details
            message = "I'm sorry, I couldn't process your request. Please try asking about our products, prices, or inventory."
        
        for char in message:
            yield char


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
