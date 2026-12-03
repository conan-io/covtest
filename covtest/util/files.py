import os
from contextlib import contextmanager


@contextmanager
def chdir(folder):
    current = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(current)


def load(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    return content


def save(filepath, content):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="\n") as f:
        f.write(content)
