import os
from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()
TOP_K = int(os.getenv("TOP_K", "8"))
MAX_CHUNK_CHARS = int(os.getenv("MAX_CHUNK_CHARS", "3500"))
NOT_FOUND = "Information not found in the provided document"
