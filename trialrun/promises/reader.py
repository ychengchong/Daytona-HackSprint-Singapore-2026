"""Reads the promises on a screen, using a Qwen vision model hosted on Nosana.

The AI only READS. It never says whether a promise was kept: judge.py decides that
from the saved data. Anything the AI returns that is not really on the screen is dropped.
"""

import base64
import json
import os
import re
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

PROMPT = """This is the screen where a customer of "{app}" makes a choice.

WORDS ON THE SCREEN:
{text}

CONTROLS the customer can use:
{controls}

DATABASE TABLES the app can write to (table: columns):
{tables}

Find every promise on this screen that something will NOT be saved, created or signed up unless the
customer chooses it. Ignore prices, delivery, headings and button labels.

Return one object per promise:
- "quote": the promise, copied exactly from WORDS ON THE SCREEN, shortest complete sentence
- "meaning": what the app must not do, in plain English, at most 12 words
- "relying": controls used, in order, by a customer who relies on the promise. Never include the control
  that opts in. End with the button that moves forward.
- "opposite": controls used, in order, by a customer who opts in instead. If a checkbox opts in, tick it
  first and then press the same forward button as in "relying".
- "table": the one table where a broken promise would show up as a new row

Use control labels exactly as listed. Reply with only a JSON array."""


def squash(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def problem(item, screen, tables):
    """Why a promise from the AI cannot be trusted, or None if it checks out against the real screen."""
    if not isinstance(item, dict):
        return "it was not an object"
    if not squash(item.get("quote", "")) or squash(item["quote"]) not in squash(screen["text"]):
        return "those words are not on the screen"
    kinds = {c["label"]: c["kind"] for c in screen["controls"]}
    for side in ("relying", "opposite"):
        labels = item.get(side)
        if not isinstance(labels, list) or not labels:
            return f'"{side}" lists no controls'
        unknown = [label for label in labels if label not in kinds]
        if unknown:
            return f"there is no control called {unknown[0]!r}"
        if kinds[labels[-1]] != "button" or any(kinds[label] == "button" for label in labels[:-1]):
            return f'"{side}" must end with its only button'
    if item["relying"] == item["opposite"]:
        return "both customers would do the same thing"
    if item.get("table") not in tables:
        return f"there is no table called {item.get('table')!r}"
    return None


def change_one_thing(item):
    """If a checkbox is what differs, both customers must press the same button. Otherwise a difference
    in the saved data could come from the button instead of the checkbox."""
    ticks = item["opposite"][:-1]
    if ticks and ticks != item["relying"][:-1]:
        item["opposite"] = ticks + item["relying"][-1:]
    return item


def parse(reply):
    found = re.search(r"\[.*\]", reply or "", re.DOTALL)
    if not found:
        raise ValueError("the model did not return a JSON array")
    return json.loads(found.group(0))


def first_reply(ask, patience=7, limit=30):
    """Ask, and ask a second time if there is no answer soon. One slow reply should not stall a check."""
    pool = ThreadPoolExecutor(2)
    try:
        asked = [pool.submit(ask)]
        if not wait(asked, timeout=patience).done:
            asked.append(pool.submit(ask))
        done = wait(asked, timeout=limit, return_when=FIRST_COMPLETED).done
        if not done:
            raise TimeoutError("no reply from the model")
        return done.pop().result()
    finally:
        pool.shutdown(wait=False)


def read_promises(app, screen, tables, png, attempts=3):
    """Return (promises, dropped, info). Raises if no usable promise is found."""
    from openai import OpenAI, OpenAIError

    model = os.environ["NOSANA_MODEL"]
    client = OpenAI(
        api_key=os.environ["NOSANA_API_KEY"],
        timeout=25,
        max_retries=0,
        base_url=os.getenv("NOSANA_BASE_URL") or "https://inference.nosana.com/v1",
    )
    prompt = PROMPT.format(
        app=app,
        text=screen["text"],
        controls=json.dumps(screen["controls"]),
        tables=json.dumps({name: t["columns"] for name, t in tables.items()}),
    )
    image = "data:image/png;base64," + base64.b64encode(png).decode()
    began, dropped, trouble = time.time(), [], "no promise was found"
    for attempt in range(1, attempts + 1):
        note = (
            "" if attempt == 1 else f"\n\nYour last answer could not be used: {trouble}. Try again."
        )
        try:
            reply = first_reply(
                lambda note=note: client.chat.completions.create(
                    model=model,
                    temperature=0,
                    max_tokens=1200,
                    extra_body={
                        "chat_template_kwargs": {"enable_thinking": False}
                    },  # 2-3 s instead of about a minute
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt + note},
                                {"type": "image_url", "image_url": {"url": image}},
                            ],
                        }
                    ],
                )
            )
            items = parse(reply.choices[0].message.content)
        except (
            OpenAIError,
            TimeoutError,
            ValueError,
            TypeError,
            IndexError,
            AttributeError,
        ) as error:
            trouble = type(error).__name__
            continue
        promises, dropped = [], []
        for item in items:
            why = problem(item, screen, tables)
            if why:
                dropped.append(
                    {
                        "quote": str(item.get("quote", "?") if isinstance(item, dict) else item)[
                            :120
                        ],
                        "why": why,
                    }
                )
            elif squash(item["quote"]) not in [squash(p["quote"]) for p in promises]:
                change_one_thing(item)
                promises.append(
                    {k: item[k] for k in ("quote", "relying", "opposite", "table")}
                    | {"meaning": str(item.get("meaning", ""))[:120]}
                )
        if promises:
            return (
                promises,
                dropped,
                {"model": model, "seconds": round(time.time() - began, 1), "attempts": attempt},
            )
        trouble = dropped[0]["why"] if dropped else "no promise was found"
    raise RuntimeError(f"Could not read any promise from the screen ({trouble})")
