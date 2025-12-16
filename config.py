"""
Production configuration and utilities.
"""
import os
from functools import wraps
from time import time
from collections import defaultdict
from threading import Lock
from flask import request, jsonify
import logging

logger = logging.getLogger(__name__)

# Rate limiting configuration
RATE_LIMIT_ENABLED = os.getenv('RATE_LIMIT_ENABLED', 'True').lower() == 'true'
RATE_LIMIT_REQUESTS = int(os.getenv('RATE_LIMIT_REQUESTS', '30'))  # requests per window
RATE_LIMIT_WINDOW = int(os.getenv('RATE_LIMIT_WINDOW', '60'))  # seconds

# Request tracking for rate limiting
rate_limit_store = defaultdict(list)
rate_limit_lock = Lock()


def rate_limit(max_requests=RATE_LIMIT_REQUESTS, window=RATE_LIMIT_WINDOW):
    """Rate limiting decorator for Flask routes."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not RATE_LIMIT_ENABLED:
                return f(*args, **kwargs)
            
            # Get client identifier (IP address)
            client_id = request.remote_addr or 'unknown'
            current_time = time()
            
            with rate_limit_lock:
                # Clean old requests outside the window
                rate_limit_store[client_id] = [
                    req_time for req_time in rate_limit_store[client_id]
                    if current_time - req_time < window
                ]
                
                # Check if limit exceeded
                if len(rate_limit_store[client_id]) >= max_requests:
                    logger.warning(f"Rate limit exceeded for {client_id}")
                    return jsonify({
                        "error": "Rate limit exceeded. Please try again in a moment."
                    }), 429
                
                # Add current request
                rate_limit_store[client_id].append(current_time)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def sanitize_input(text: str, max_length: int = 1000) -> str:
    """Sanitize user input to prevent injection attacks."""
    if not isinstance(text, str):
        return ""
    
    # Remove null bytes
    text = text.replace('\x00', '')
    
    # Limit length
    if len(text) > max_length:
        text = text[:max_length]
        logger.warning(f"Input truncated to {max_length} characters")
    
    # Remove control characters except newlines and tabs
    text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
    
    # Strip whitespace
    text = text.strip()
    
    return text


def validate_message(message: str) -> tuple[bool, str]:
    """Validate chat message input."""
    if not message:
        return False, "Message cannot be empty"
    
    if len(message) > 1000:
        return False, "Message is too long (max 1000 characters)"
    
    # Check for suspicious patterns (basic SQL injection attempt detection)
    suspicious_patterns = [
        ';', '--', '/*', '*/', 'xp_', 'sp_', 'exec', 'execute',
        'union select', 'drop table', 'delete from', 'insert into',
        'update set', 'alter table', 'create table'
    ]
    
    message_lower = message.lower()
    for pattern in suspicious_patterns:
        if pattern in message_lower:
            logger.warning(f"Suspicious pattern detected: {pattern}")
            return False, "Invalid input detected"
    
    return True, ""

