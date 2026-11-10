import re
import sys
from pathlib import Path

def verify_email(email: str) -> bool:
    """
    Verify if the provided email address is valid.

    Args:
        email (str): The email address to verify.

    Returns:
        bool: True if the email address is valid, False otherwise.
    """
    regex = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    if re.fullmatch(regex, email):
        return True
    else:
        return False


def verify_name(name: str) -> bool:
    """
    Verify if the provided name is valid.

    Args:
        name (str): The name to verify.

    Returns:
        bool: True if the name is valid, False otherwise.
    """
    if name.isalpha():
        return True
    else:
        return False

PROMPT_DIR = Path(__file__).parent / "prompts"

def load_prompt(prompt_name: str, **kwargs) -> str:

    prompt_path = PROMPT_DIR / f"{prompt_name}.txt"

    with open(prompt_path, "r", encoding="utf-8") as file:
        prompt_template = file.read()

    return prompt_template.format(**kwargs)