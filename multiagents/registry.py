from typing import List, Dict, Any, Callable, Optional
import os
import re
import ast
import math
import operator
import smtplib
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.message import EmailMessage
import requests
import feedparser
from deep_translator import GoogleTranslator
from spotipy import Spotify
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyClientCredentials
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.tools import tool


# 10 Mocked Tools
def _map_mood_to_genres(mood_text: str) -> List[str]:
    normalized_mood = mood_text.strip()
    if not normalized_mood:
        raise ValueError("Mood text must not be empty.")

    model = _get_summarization_model()
    system_prompt = (
        "You map mood descriptions to music genres for recommendation engines. "
        "Return concise genre names only."
    )
    user_prompt = (
        "Map the mood below to 3 suitable music genres.\n"
        "Return only a comma-separated list of genres, no explanation.\n\n"
        f"Mood: {normalized_mood}"
    )

    try:
        response = model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
    except Exception as error:
        raise RuntimeError("Mood-to-genre mapping failed.") from error

    genre_text = _extract_text_content(getattr(response, "content", response))
    genres = [genre.strip() for genre in re.split(r",|\n|;", genre_text) if genre.strip()]
    if not genres:
        raise RuntimeError("No genres generated from mood.")
    return genres[:3]


def _get_spotify_client() -> Spotify:
    client_id = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Missing Spotify credentials.")
    auth_manager = SpotifyClientCredentials(client_id=client_id, client_secret=client_secret)
    return Spotify(auth_manager=auth_manager)


def _fetch_spotify_songs_by_genres(genres: List[str], limit: int = 3) -> List[Dict[str, str]]:
    spotify_client = _get_spotify_client()
    songs: List[Dict[str, str]] = []
    seen_track_ids = set()

    for genre in genres:
        if len(songs) >= limit:
            break
        try:
            result = spotify_client.search(q=f'genre:"{genre}"', type="track", limit=10)
        except SpotifyException as error:
            raise RuntimeError("Spotify API request failed.") from error
        except Exception as error:
            raise RuntimeError("Spotify API request failed.") from error

        tracks = (result.get("tracks") or {}).get("items") or []
        for track in tracks:
            if len(songs) >= limit:
                break
            track_id = (track.get("id") or "").strip()
            if not track_id or track_id in seen_track_ids:
                continue
            seen_track_ids.add(track_id)

            title = str(track.get("name") or "").strip()
            artists = track.get("artists") or []
            artist = str((artists[0].get("name") if artists else "") or "").strip()
            if not title or not artist:
                continue

            songs.append(
                {
                    "title": title,
                    "artist": artist,
                    "genre": genre,
                }
            )

    return songs[:limit]


def get_mood_music_recommendations_wrapper(mood_text: str) -> Dict[str, Any]:
    normalized_mood = mood_text.strip() if isinstance(mood_text, str) else ""
    if not normalized_mood:
        return {"status": "error", "songs": []}

    try:
        genres = _map_mood_to_genres(normalized_mood)
        songs = _fetch_spotify_songs_by_genres(genres, limit=3)
        if not songs:
            return {"status": "error", "songs": []}
        return {"status": "success", "songs": songs}
    except Exception:
        return {"status": "error", "songs": []}


@tool("get_mood_music_recommendations")
def get_mood_music_recommendations(mood_text: str) -> Dict[str, Any]:
    """
    Recommend songs that match a user mood using LLM genre mapping and Spotify retrieval.

    Input:
    - mood_text: Free-form mood description used to infer suitable music genres.

    Output:
    - Structured result with status and a song list containing title, artist, and genre.
    """
    return get_mood_music_recommendations_wrapper(mood_text)








def evaluate_math_expression(expression: str) -> float:
    operators: Dict[type, Callable[[float, float], float]] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    unary_operators: Dict[type, Callable[[float], float]] = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }
    allowed_functions: Dict[str, Callable[..., float]] = {
        "sqrt": math.sqrt,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "asin": math.asin,
        "acos": math.acos,
        "atan": math.atan,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "floor": math.floor,
        "ceil": math.ceil,
        "fabs": math.fabs,
    }
    allowed_constants: Dict[str, float] = {
        "pi": math.pi,
        "e": math.e,
        "tau": math.tau,
    }

    if not expression or not expression.strip():
        raise ValueError("Expression cannot be empty.")

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as error:
        raise ValueError("Invalid mathematical expression.") from error

    def _evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in allowed_constants:
                return float(allowed_constants[node.id])
            raise ValueError(f"Unsupported symbol: {node.id}")
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            left = _evaluate(node.left)
            right = _evaluate(node.right)
            return float(operators[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in unary_operators:
            operand = _evaluate(node.operand)
            return float(unary_operators[type(node.op)](operand))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise ValueError("Function access is not allowed.")
            if node.func.id not in allowed_functions:
                raise ValueError(f"Unsupported function: {node.func.id}")
            if node.keywords:
                raise ValueError("Keyword arguments are not supported.")
            args = [_evaluate(arg) for arg in node.args]
            return float(allowed_functions[node.func.id](*args))
        raise ValueError("Unsupported expression.")

    try:
        return float(_evaluate(tree))
    except ZeroDivisionError as error:
        raise ValueError("Division by zero is not allowed.") from error
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"Math evaluation error: {error}") from error


@tool
def calculate_math(expression: str) -> Dict[str, Any]:
    """
    Safely evaluate a mathematical expression and return a structured calculation result.

    Input:
    - expression: Mathematical expression string with supported operators and functions.

    Output:
    - Structured result including expression, computed value or error message, and status.
    """
    normalized_expression = expression.strip()
    try:
        result = evaluate_math_expression(normalized_expression)
        return {
            "expression": normalized_expression,
            "result": result,
            "status": "success",
        }
    except ValueError as error:
        return {
            "expression": normalized_expression,
            "result": str(error),
            "status": "error",
        }







@tool
def get_stock_price(ticker: str) -> str:
    """
    Fetch the latest market price details for a stock ticker symbol.

    Input:
    - ticker: Stock symbol to query (for example AAPL or TSLA).

    Output:
    - Human-readable stock summary with price, previous close, and percentage change.
    """
    normalized_ticker = ticker.strip()
    request_ticker = normalized_ticker.upper()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{request_ticker}?interval=1d&range=1d"
    headers = {"User-Agent": "Mozilla/5.0"}

    currency_symbols = {
        "USD": "$",
        "EUR": "€",
        "TRY": "₺",
        "GBP": "£",
        "JPY": "¥",
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        meta = data["chart"]["result"][0]["meta"]

        price = meta.get("regularMarketPrice")
        if price is None:
            return f"'{normalized_ticker}' için şu an fiyat bilgisi mevcut değil."

        previous_close = meta.get("previousClose")
        if previous_close is None:
            previous_close = meta.get("chartPreviousClose")

        if previous_close in (None, 0):
            previous_close = price
            change_percentage = 0.0
        else:
            change_percentage = ((price - previous_close) / previous_close) * 100

        currency = meta.get("currency", "")
        exchange_name = meta.get("exchangeName", "Unknown Exchange")
        market_state = (meta.get("marketState") or "").upper()
        symbol = currency_symbols.get(currency, f"{currency} " if currency else "")

        status_suffix = ""
        if market_state.startswith("CLOSED"):
            status_suffix = " [CLOSED]"
        elif market_state.startswith("PRE"):
            status_suffix = " [PRE]"
        elif market_state.startswith("POST"):
            status_suffix = " [POST]"

        sign = "+" if change_percentage >= 0 else ""

        return (
            f"{request_ticker} ({exchange_name}): {symbol}{price:.2f} | "
            f"Önceki kapanış: {symbol}{previous_close:.2f} | "
            f"Değişim: {sign}{change_percentage:.2f}%{status_suffix}"
        )
    except (KeyError, IndexError, TypeError):
        return f"'{normalized_ticker}' bulunamadı. Doğru borsa kodu kullanın."
    except requests.RequestException:
        return f"[OFFLINE] '{normalized_ticker}' fiyatı alınamadı."
    
    
    
    
    
    
    

def translate_text(text: str, target_language: str) -> str:
    normalized_text = text.strip() if isinstance(text, str) else ""
    normalized_target = target_language.strip().lower() if isinstance(target_language, str) else ""

    if not normalized_text:
        raise ValueError("Input text must not be empty.")
    if not normalized_target:
        raise ValueError("Target language must not be empty.")

    try:
        supported_languages = GoogleTranslator().get_supported_languages(as_dict=True)
        target_code = supported_languages.get(normalized_target, normalized_target)
        if target_code not in supported_languages.values():
            raise ValueError("Invalid target language.")

        translated_text = GoogleTranslator(source="auto", target=target_code).translate(normalized_text)
        if not translated_text or not translated_text.strip():
            raise RuntimeError("Translation failed.")
        return translated_text
    except ValueError:
        raise
    except requests.RequestException as error:
        raise ConnectionError("Translation service is unavailable.") from error
    except Exception as error:
        message = str(error).lower()
        if "language" in message and ("invalid" in message or "not supported" in message):
            raise ValueError("Invalid target language.") from error
        if "connection" in message or "network" in message or "timed out" in message:
            raise ConnectionError("Translation service is unavailable.") from error
        raise RuntimeError("Translation failed.") from error


@tool("translate_text")
def translate_text_tool(text: str, target_language: str) -> Dict[str, str]:
    """
    Translate input text into a target language and return structured translation data.

    Input:
    - text: Source text to translate.
    - target_language: Target language name or language code.

    Output:
    - Structured result with input text, target language, translated text or error, and status.
    """
    input_text = text if isinstance(text, str) else str(text)
    normalized_target = target_language.strip().lower() if isinstance(target_language, str) else ""
    try:
        translated_text = translate_text(input_text, target_language)
        return {
            "input_text": input_text,
            "target_language": normalized_target,
            "translated_text": translated_text,
            "status": "success",
        }
    except Exception as error:
        return {
            "input_text": input_text,
            "target_language": normalized_target,
            "translated_text": str(error),
            "status": "error",
        }





@tool
def search_arxiv_papers(topic: str, number_of_papers: int = 3) -> Dict[str, Any]:
    """
    Retrieve recent arXiv papers for a topic using the arXiv API feed.

    Input:
    - topic: Search topic or keyword for paper discovery.
    - number_of_papers: Maximum number of papers to return.

    Output:
    - Structured result with status, paper list, and a summary message.
    """
    if not isinstance(topic, str) or not topic.strip():
        return {
            "status": "error",
            "data": [],
            "message": "Invalid topic provided. Please provide a non-empty string.",
        }
    if not isinstance(number_of_papers, int) or number_of_papers <= 0:
        return {
            "status": "error",
            "data": [],
            "message": "Invalid number_of_papers provided. Please provide a positive integer.",
        }

    encoded_query = urllib.parse.quote(f"all:{topic.strip()}")
    url = (
        "https://export.arxiv.org/api/query?"
        f"search_query={encoded_query}&start=0&max_results={number_of_papers}"
        "&sortBy=submittedDate&sortOrder=descending"
    )

    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            raw_data = response.read()

        root = ET.fromstring(raw_data)
        papers: List[Dict[str, Any]] = []

        for entry in root.findall(".//{*}entry"):
            full_id = entry.findtext("{*}id")
            arxiv_id = full_id.split("/")[-1] if full_id else None
            title = (entry.findtext("{*}title") or "").strip()
            published = entry.findtext("{*}published")
            authors = [
                (author.findtext("{*}name") or "").strip()
                for author in entry.findall("{*}author")
                if (author.findtext("{*}name") or "").strip()
            ]
            pdf_link = next(
                (
                    link.get("href")
                    for link in entry.findall("{*}link")
                    if link.get("type") == "application/pdf"
                ),
                None,
            )

            papers.append(
                {
                    "arxiv_id": arxiv_id,
                    "title": title,
                    "authors": authors,
                    "published": published,
                    "pdf_link": pdf_link,
                }
            )

        return {
            "status": "success",
            "data": papers,
            "message": f"Fetched {len(papers)} papers successfully.",
        }
    except ET.ParseError:
        return {
            "status": "error",
            "data": [],
            "message": "Failed to parse arXiv response.",
        }
    except Exception as error:
        return {
            "status": "error",
            "data": [],
            "message": f"An error occurred: {error}",
        }





def rewrite_prompt_with_llm(prompt: str) -> str:
    normalized_prompt = prompt.strip()
    if not normalized_prompt:
        raise ValueError("Prompt must not be empty.")

    model = _get_summarization_model()
    system_prompt = (
        "You improve prompts for LLM usage. "
        "Preserve the original intent and meaning while making the prompt clearer, "
        "more specific, more actionable, and better structured."
    )
    user_prompt = (
        "Rewrite the prompt below.\n"
        "Rules:\n"
        "- Preserve original meaning and intent exactly\n"
        "- Remove ambiguity\n"
        "- Make instructions direct and actionable\n"
        "- Add structure when useful (steps, constraints, expected output)\n"
        "- Keep concise and clean\n"
        "- Return only the improved prompt text\n\n"
        f"Original prompt:\n{normalized_prompt}"
    )

    try:
        response = model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
    except Exception as error:
        raise RuntimeError("Prompt improvement failed.") from error

    improved_prompt = _extract_text_content(getattr(response, "content", response))
    if not improved_prompt:
        raise RuntimeError("Prompt improvement returned empty output.")
    return improved_prompt.strip()


def improve_prompt_wrapper(prompt: str) -> Dict[str, str]:
    normalized_prompt = prompt.strip() if isinstance(prompt, str) else ""
    if not normalized_prompt:
        return {
            "original_prompt": normalized_prompt,
            "improved_prompt": "Prompt must not be empty.",
            "status": "error",
        }

    try:
        improved_prompt = rewrite_prompt_with_llm(normalized_prompt)
        return {
            "original_prompt": normalized_prompt,
            "improved_prompt": improved_prompt,
            "status": "success",
        }
    except Exception as error:
        return {
            "original_prompt": normalized_prompt,
            "improved_prompt": str(error),
            "status": "error",
        }


@tool("improve_prompt")
def improve_prompt(prompt: str) -> Dict[str, str]:
    """
    Rewrite a prompt to be clearer, more actionable, and better structured while preserving intent.

    Input:
    - prompt: Original prompt text to improve.

    Output:
    - Structured result containing original prompt, improved prompt or error, and status.
    """
    return improve_prompt_wrapper(prompt)





_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_CURRENCY_CODE_PATTERN = re.compile(r"^[A-Z]{3}$")

def _generate_email_body(intent: str, context: str) -> str:
    normalized_intent = intent.strip()
    normalized_context = context.strip()
    if not normalized_intent:
        raise ValueError("Intent must not be empty.")
    if not normalized_context:
        raise ValueError("Context must not be empty.")

    model = _get_summarization_model()
    system_prompt = (
        "You are a professional business email writer. "
        "Write clear, concise, and professional email text only."
    )
    user_prompt = (
        "Generate an email body based on the intent and context below.\n"
        "Adapt tone to intent (rejection, approval, meeting request, info email).\n"
        "Return only the email text, with no explanations, labels, or markdown.\n\n"
        f"Intent: {normalized_intent}\n"
        f"Context: {normalized_context}"
    )

    try:
        response = model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
    except Exception as error:
        raise RuntimeError("Email generation failed.") from error

    body = _extract_text_content(getattr(response, "content", response))
    if not body:
        raise RuntimeError("Email generation returned empty content.")
    return body.strip()


def _build_email_subject(intent: str) -> str:
    normalized_intent = " ".join(intent.strip().split())
    return f"{normalized_intent[:80].title()}" if normalized_intent else "Notification"


def _send_email_via_smtp(recipient_email: str, subject: str, body: str) -> None:
    email_user = os.getenv("SMTP_USER", "").strip()
    email_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port_raw = os.getenv("SMTP_PORT", "").strip()

    if not email_user or not email_pass or not smtp_host or not smtp_port_raw:
        raise RuntimeError("Missing SMTP environment variables.")

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError as error:
        raise RuntimeError("Invalid SMTP_PORT value.") from error

    message = EmailMessage()
    message["From"] = email_user
    message["To"] = recipient_email
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(email_user, email_pass)
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as error:
        raise RuntimeError("SMTP send failed.") from error


def send_email_automation(recipient_email: str, intent: str, context: str) -> Dict[str, str]:
    normalized_email = recipient_email.strip() if isinstance(recipient_email, str) else ""
    normalized_intent = intent.strip() if isinstance(intent, str) else ""
    normalized_context = context.strip() if isinstance(context, str) else ""

    if not normalized_email or not _EMAIL_PATTERN.fullmatch(normalized_email):
        return {
            "to": normalized_email,
            "intent": normalized_intent,
            "status": "error",
            "generated_preview": "Invalid recipient email format.",
        }
    if not normalized_intent:
        return {
            "to": normalized_email,
            "intent": normalized_intent,
            "status": "error",
            "generated_preview": "Intent must not be empty.",
        }
    if not normalized_context:
        return {
            "to": normalized_email,
            "intent": normalized_intent,
            "status": "error",
            "generated_preview": "Context must not be empty.",
        }

    try:
        generated_body = _generate_email_body(normalized_intent, normalized_context)
        subject = _build_email_subject(normalized_intent)
        _send_email_via_smtp(normalized_email, subject, generated_body)
        preview = generated_body.replace("\n", " ").strip()[:200]
        return {
            "to": normalized_email,
            "intent": normalized_intent,
            "status": "success",
            "generated_preview": preview,
        }
    except Exception as error:
        return {
            "to": normalized_email,
            "intent": normalized_intent,
            "status": "error",
            "generated_preview": str(error),
        }

@tool("send_email")
def send_email(recipient_email: str, intent: str, context: str) -> Dict[str, str]:
    """
    Generate a professional email with LLM guidance and send it through SMTP.

    Input:
    - recipient_email: Recipient email address.
    - intent: Communication intent that sets email tone and objective.
    - context: Supporting context used to compose email content.

    Output:
    - Structured result with recipient, intent, generated preview or error, and status.
    """
    return send_email_automation(recipient_email=recipient_email, intent=intent, context=context)

@tool
def convert_currency(amount: float, from_curr: str, to_curr: str) -> Dict[str, Any]:
    """
    Convert a monetary amount between currencies using live forex rates.

    Input:
    - amount: Numeric amount to convert.
    - from_curr: Source currency code in ISO format.
    - to_curr: Target currency code in ISO format.

    Output:
    - Structured result with input amount, currencies, converted amount, exchange rate, and status.
    """
    normalized_from = from_curr.strip().upper() if isinstance(from_curr, str) else ""
    normalized_to = to_curr.strip().upper() if isinstance(to_curr, str) else ""

    try:
        normalized_amount = float(amount)
    except (TypeError, ValueError):
        normalized_amount = 0.0

    def _error_result() -> Dict[str, Any]:
        return {
            "amount": normalized_amount,
            "from": normalized_from,
            "to": normalized_to,
            "converted_amount": 0.0,
            "rate": 0.0,
            "status": "error",
        }

    if normalized_amount <= 0:
        return _error_result()
    if not _CURRENCY_CODE_PATTERN.fullmatch(normalized_from):
        return _error_result()
    if not _CURRENCY_CODE_PATTERN.fullmatch(normalized_to):
        return _error_result()

    if normalized_from == normalized_to:
        return {
            "amount": normalized_amount,
            "from": normalized_from,
            "to": normalized_to,
            "converted_amount": round(normalized_amount, 6),
            "rate": 1.0,
            "status": "success",
        }

    try:
        response = requests.get(
            f"https://api.exchangerate-api.com/v4/latest/{normalized_from}",
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        rate = float(data["rates"][normalized_to])
        converted_amount_value = normalized_amount * rate
        return {
            "amount": normalized_amount,
            "from": normalized_from,
            "to": normalized_to,
            "converted_amount": round(converted_amount_value, 6),
            "rate": round(rate, 8),
            "status": "success",
        }
    except (requests.RequestException, ValueError, TypeError, KeyError, LookupError):
        return _error_result()
    except Exception:
        return _error_result()




@tool("news_summary")
def news_summary(
    source_url: str = "https://feeds.bbci.co.uk/news/rss.xml",
    limit: int = 5,
) -> List[Dict[str, str]]:
    """
    Fetch latest news items from an RSS feed and return clean article summaries.

    Input:
    - source_url: RSS feed URL to read news entries from.
    - limit: Maximum number of news items to return.

    Output:
    - List of news items, each with title, summary, and link.
    """
    normalized_url = source_url.strip() if isinstance(source_url, str) else ""
    if not normalized_url:
        raise ValueError("source_url must not be empty.")

    normalized_limit = limit if isinstance(limit, int) else 5
    if normalized_limit <= 0:
        normalized_limit = 5
    normalized_limit = min(normalized_limit, 50)

    feed = feedparser.parse(normalized_url)
    if getattr(feed, "bozo", False) and not getattr(feed, "entries", []):
        raise RuntimeError("Failed to parse RSS feed.")

    entries = getattr(feed, "entries", [])
    news: List[Dict[str, str]] = []

    for entry in entries[:normalized_limit]:
        title = str(getattr(entry, "title", "") or "").strip()
        summary = str(getattr(entry, "summary", "") or "").strip()
        link = str(getattr(entry, "link", "") or "").strip()

        news.append(
            {
                "title": title,
                "summary": summary,
                "link": link,
            }
        )

    return news








_SUMMARY_MODEL: Optional[Any] = None
_MAX_INPUT_CHARS = 50000


def _extract_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text_value = item.get("text")
                if isinstance(text_value, str):
                    parts.append(text_value)
        return "\n".join(part for part in parts if part).strip()
    return str(content).strip()


def _get_summarization_model() -> Any:
    global _SUMMARY_MODEL
    if _SUMMARY_MODEL is not None:
        return _SUMMARY_MODEL

    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()

    try:
        if provider == "ollama":
            from langchain_ollama import ChatOllama

            _SUMMARY_MODEL = ChatOllama(
                model=os.getenv("LLM_MODEL", "qwen3:4b"),
                temperature=0.2,
            )
        elif provider == "openai":
            from langchain_openai import ChatOpenAI

            _SUMMARY_MODEL = ChatOpenAI(
                model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
                temperature=0.2,
            )
        elif provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            _SUMMARY_MODEL = ChatGoogleGenerativeAI(
                model=os.getenv("LLM_MODEL", "gemini-1.5-flash"),
                temperature=0.2,
            )
        else:
            raise RuntimeError(f"Unsupported LLM_PROVIDER: {provider}")
    except ImportError as error:
        raise RuntimeError("LLM provider package is not installed.") from error
    except RuntimeError:
        raise
    except Exception as error:
        raise RuntimeError("Failed to initialize summarization model.") from error

    return _SUMMARY_MODEL


def _summarize_once(text: str, target_chars: Optional[int] = None) -> str:
    model = _get_summarization_model()
    desired_length = target_chars if target_chars is not None else max(1, int(len(text) * 0.2))

    system_prompt = (
        "You are a professional summarization system. "
        "Preserve core meaning and important points while compressing aggressively."
    )
    user_prompt = (
        "Summarize the text below to approximately 20% of the original length.\n"
        "Preserve key meaning and important points.\n"
        "Return only the summary text with no extra commentary.\n"
        f"Target summary length: around {desired_length} characters.\n\n"
        f"Text:\n{text}"
    )

    try:
        response = model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
    except Exception as error:
        raise RuntimeError("Summarization model invocation failed.") from error

    summary = _extract_text_content(getattr(response, "content", response))
    if not summary:
        raise RuntimeError("Summarization returned empty output.")
    return summary


def summarize_text_with_llm(text: str) -> str:
    normalized_text = text.strip()
    if not normalized_text:
        raise ValueError("Input text must not be empty.")

    source_text = normalized_text[:_MAX_INPUT_CHARS]
    target_chars = max(1, int(len(source_text) * 0.2))
    summary = _summarize_once(source_text, target_chars=target_chars)

    if len(summary) > int(target_chars * 1.35):
        summary = _summarize_once(summary, target_chars=target_chars)

    return summary.strip()


@tool("summarize_text")
def summarize_text(text: str) -> Dict[str, Any]:
    """
    Summarize long text with an LLM while preserving key meaning and main points.

    Input:
    - text: Source text to summarize.

    Output:
    - Structured result with original length, summary length, compression ratio, summary text, and status.
    """
    normalized_text = text.strip() if isinstance(text, str) else ""
    original_length = len(normalized_text)

    if not normalized_text:
        return {
            "original_length": 0,
            "summary_length": 0,
            "compression_ratio": 0.0,
            "summary": "Input text must not be empty.",
            "status": "error",
        }

    try:
        summary = summarize_text_with_llm(normalized_text)
        summary_length = len(summary)
        compression_ratio = summary_length / original_length if original_length else 0.0
        return {
            "original_length": original_length,
            "summary_length": summary_length,
            "compression_ratio": round(compression_ratio, 4),
            "summary": summary,
            "status": "success",
        }
    except Exception as error:
        return {
            "original_length": original_length,
            "summary_length": 0,
            "compression_ratio": 0.0,
            "summary": str(error),
            "status": "error",
        }
        
        
        
        

class ToolRegistry:
    def __init__(self):
        # Store all tools
        self.tools = [
            get_mood_music_recommendations, calculate_math, get_stock_price, translate_text_tool,
            improve_prompt, search_arxiv_papers,
            send_email,
            convert_currency, news_summary, summarize_text
        ]
        self.tools_by_name = {t.name: t for t in self.tools}

    def get_tool(self, name: str):
        return self.tools_by_name.get(name)

    def search_tools(self, intent: str) -> List[Dict[str, Any]]:
        """
        Search for tools based on a semantic intent.
        Returns a list of matching tool metadata.
        """
        INTENT_TO_TOOLS = {
            "music": ["get_mood_music_recommendations"], 
            "math": ["calculate_math"], 
            "data": ["get_stock_price", "convert_currency"], 
            "translation": ["translate_text"], 
            "search": ["improve_prompt", "news_summary", "search_arxiv_papers"], 
            "communication": ["send_email"], 
            "document": ["summarize_text"]
        }
        
        results = []
        target_tools = INTENT_TO_TOOLS.get(intent.lower(), [])
        
        for tool_name in target_tools:
            tool = self.get_tool(tool_name)
            if tool:
                results.append({
                    "name": tool.name,
                    "description": tool.description
                })
        
        return results

registry = ToolRegistry()
