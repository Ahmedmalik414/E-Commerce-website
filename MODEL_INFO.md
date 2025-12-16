# Model Information

## Current Model Configuration

**Model:** GPT-4o  
**Provider:** OpenRouter (https://openrouter.ai)  
**Base URL:** https://openrouter.ai/api/v1

## Model Details

- **Model Name:** `gpt-4o`
- **Temperature:** 
  - SQL Generation: 0 (deterministic)
  - Natural Language Response: 0.3 (slightly creative)
- **Max Tokens:**
  - SQL Generation: 200 tokens
  - Natural Language Response: 300 tokens

## Usage

The model is used for:
1. **SQL Query Generation** - Converts natural language product queries into MySQL SELECT statements
2. **Response Formatting** - Converts database results into customer-friendly natural language responses

## Configuration

Model configuration is set in `chatbot.py`:
- Line 123: SQL generation model
- Line 256: Natural language response model

Both use the same GPT-4o model but with different temperature settings for different purposes.

