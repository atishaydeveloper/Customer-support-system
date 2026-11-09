import re
import sys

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