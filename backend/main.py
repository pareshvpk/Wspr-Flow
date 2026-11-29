import os
import re
import sqlite3
import hashlib
import hmac
import secrets
import unicodedata
from contextlib import contextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool

DB_PATH = os.environ.get("SKILLVAULT_DB", str(Path(__file__).with_name("skillvault.db")))
app = FastAPI(title="SkillVault")


@app.middleware("http")
async def review_no_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/api/review/", "/api/sessions/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@contextmanager
def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize():
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS contributors (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, profession TEXT NOT NULL,
            experience TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY, contributor_id INTEGER NOT NULL REFERENCES contributors(id),
            language TEXT NOT NULL, consent INTEGER NOT NULL CHECK(consent = 1)
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id),
            text TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id),
            title TEXT NOT NULL, content TEXT NOT NULL, profession TEXT NOT NULL,
            language TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            safety_restricted INTEGER NOT NULL DEFAULT 0
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(title, content, profession, language);
        CREATE TABLE IF NOT EXISTS knowledge_metadata (
            knowledge_id INTEGER PRIMARY KEY REFERENCES knowledge(id), category TEXT NOT NULL,
            source_transcript TEXT NOT NULL, problem TEXT NOT NULL, symptoms TEXT NOT NULL,
            observations TEXT NOT NULL, possible_causes TEXT NOT NULL, tools TEXT NOT NULL,
            procedures TEXT NOT NULL, precautions TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS message_corrections (
            id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id),
            message_id INTEGER NOT NULL REFERENCES messages(id), message_index INTEGER NOT NULL,
            previous_text TEXT NOT NULL, text TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS reviewers (
            username TEXT PRIMARY KEY, salt BLOB NOT NULL, secret_hash BLOB NOT NULL,
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1))
        );
        CREATE TABLE IF NOT EXISTS safety_reviews (
            id INTEGER PRIMARY KEY, knowledge_id INTEGER NOT NULL REFERENCES knowledge(id),
            decision TEXT NOT NULL CHECK(decision IN ('approve', 'restrict')),
            reviewer TEXT NOT NULL, rationale TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """)
        if "token_hash" not in {row[1] for row in connection.execute("PRAGMA table_info(sessions)")}:
            connection.execute("ALTER TABLE sessions ADD COLUMN token_hash TEXT")
        if not connection.execute("SELECT 1 FROM contributors WHERE name=?", ("SkillVault demo",)).fetchone():
            contributor = connection.execute("INSERT INTO contributors(name,profession,experience) VALUES ('SkillVault demo','Demonstration','Sample data')").lastrowid
            session = connection.execute("INSERT INTO sessions(contributor_id,language,consent) VALUES (?,'English',1)", (contributor,)).lastrowid
            item = connection.execute("INSERT INTO knowledge(session_id,title,content,profession,language,status,safety_restricted) VALUES (?,'Sample observation','This is a sample observation.','Demonstration','English','approved',0)", (session,)).lastrowid
            connection.execute("INSERT INTO knowledge_fts(rowid,title,content,profession,language) VALUES (?,'Sample observation','This is a sample observation.','Demonstration','English')", (item,))


@app.on_event("startup")
def startup():
    initialize()


class Contributor(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    profession: str = Field(min_length=1, max_length=200)
    experience: str = Field(min_length=1, max_length=2000)
    consent: StrictBool


class Session(BaseModel):
    contributor_id: int
    language: str = Field(min_length=1, max_length=100)
    consent: bool


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    external_ai_consent: bool = False


class Correction(Message):
    message_index: int = Field(ge=0)


class Draft(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=30000)
    profession: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=1, max_length=100)
    safety_restricted: bool = False
    observation_only: bool = False
    category: str = ""
    problem: str = ""
    symptoms: str = ""
    observations: str = ""
    possible_causes: str = ""
    tools: str = ""
    procedures: str = ""
    precautions: str = ""


class Publication(BaseModel):
    draft: Draft
    approved: bool


class LearnerQuery(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    language: str = ""
    external_ai_consent: bool = False


class ReviewDecision(BaseModel):
    rationale: str = Field(min_length=1, max_length=2000)


class TranslationRequest(BaseModel):
    knowledge_id: int
    target_language: str
    external_ai_consent: StrictBool


class TranslationApproval(BaseModel):
    approved: StrictBool


def require_reviewer(x_review_user: str | None = Header(default=None), x_review_token: str | None = Header(default=None)):
    from backend import review
    if not review.authenticate(x_review_user or "", x_review_token or ""):
        raise HTTPException(403, "Invalid reviewer credentials")
    return x_review_user


@app.get("/api/review/{knowledge_id}")
def review_record(knowledge_id: int, reviewer: str = Depends(require_reviewer)):
    from backend import review
    try:
        return review.show(knowledge_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/review/{knowledge_id}/{decision}")
def review_decision(knowledge_id: int, decision: str, body: ReviewDecision, reviewer: str = Depends(require_reviewer)):
    from backend import review
    if decision not in ("approve", "restrict") or not body.rationale.strip():
        raise HTTPException(400, "A valid decision and rationale are required")
    try:
        review.decide(knowledge_id, decision, reviewer, body.rationale)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"status": "recorded"}


def require_session(connection, session_id, token):
    row = connection.execute("SELECT s.*, c.profession FROM sessions s JOIN contributors c ON c.id=s.contributor_id WHERE s.id=?", (session_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Session not found")
    supplied = hashlib.sha256((token or "").encode()).hexdigest()
    if not row["token_hash"] or not hmac.compare_digest(row["token_hash"], supplied):
        raise HTTPException(403, "Invalid session token")
    return row


@app.post("/api/sessions/{session_id}/translations")
def create_translation(session_id: int, body: TranslationRequest, x_session_token: str | None = Header(default=None)):
    with db() as connection:
        require_session(connection, session_id, x_session_token)
        source = connection.execute("SELECT 1 FROM knowledge WHERE id=? AND session_id=? AND status='approved' AND safety_restricted=0", (body.knowledge_id, session_id)).fetchone()
        if not source:
            raise HTTPException(404, "Reviewed contribution not found")
    if not body.external_ai_consent or body.target_language not in ("English", "Hindi", "Tamil"):
        raise HTTPException(400, "Explicit sharing consent and a supported language are required")
    from backend.translation import generate
    return generate(body.knowledge_id, body.target_language, True)


@app.post("/api/sessions/{session_id}/translations/{candidate_id}/approve")
def approve_translation(session_id: int, candidate_id: int, body: TranslationApproval, x_session_token: str | None = Header(default=None)):
    with db() as connection:
        require_session(connection, session_id, x_session_token)
    if not body.approved:
        raise HTTPException(400, "Explicit approval is required")
    from backend.translation import approve_contributor
    if not approve_contributor(candidate_id, session_id):
        raise HTTPException(404, "Translation not found")
    return {"status": "awaiting_review"}


@app.get("/api/review/translation/{candidate_id}/inspect")
def inspect_translation(candidate_id: int, reviewer: str = Depends(require_reviewer)):
    from backend.translation import get_candidate
    result = get_candidate(candidate_id)
    if result is None:
        raise HTTPException(404, "Translation not found")
    return result


@app.post("/api/review/translation/{candidate_id}/approve")
def review_translation(candidate_id: int, body: ReviewDecision, reviewer: str = Depends(require_reviewer)):
    from backend.translation import approve_reviewer
    if not approve_reviewer(candidate_id, reviewer, body.rationale):
        raise HTTPException(404, "Translation not found or invalid review")
    return {"status": "recorded"}


@app.get("/api/translations/{candidate_id}")
def public_translation(candidate_id: int):
    from backend.translation import get_public
    result = get_public(candidate_id)
    if result is None:
        raise HTTPException(404, "Translation not found")
    return result


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    from backend.provider import enabled
    return {"mode": "keyless", "provider_configured": enabled(), "speech_recognition": False}


@app.post("/api/contributors")
def create_contributor(contributor: Contributor):
    if not contributor.consent:
        raise HTTPException(400, "Consent is required before capture")
    data = contributor.model_dump(exclude={"consent"})
    with db() as connection:
        cursor = connection.execute("INSERT INTO contributors(name, profession, experience) VALUES (:name, :profession, :experience)", data)
        return {"id": cursor.lastrowid, **data}


@app.post("/api/sessions")
def create_session(session: Session):
    if not session.consent:
        raise HTTPException(400, "Consent is required before capture")
    with db() as connection:
        if not connection.execute("SELECT 1 FROM contributors WHERE id=?", (session.contributor_id,)).fetchone():
            raise HTTPException(404, "Contributor not found")
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        cursor = connection.execute("INSERT INTO sessions(contributor_id, language, consent, token_hash) VALUES (?, ?, 1, ?)", (session.contributor_id, session.language, token_hash))
        return {"id": cursor.lastrowid, **session.model_dump(), "token": token}


@app.post("/api/sessions/{session_id}/messages")
def add_message(session_id: int, message: Message, x_session_token: str | None = Header(default=None)):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = require_session(connection, session_id, x_session_token if isinstance(x_session_token, str) else None)
        previous = [row[0] for row in connection.execute("SELECT text FROM messages WHERE session_id=? ORDER BY id", (session_id,))]
        if len("\n\n".join(previous + [message.text])) > 30000:
            raise HTTPException(400, "Session transcript exceeds 30000 characters")
        connection.execute("INSERT INTO messages(session_id, text) VALUES (?, ?)", (session_id, message.text))
        messages = [row[0] for row in connection.execute("SELECT text FROM messages WHERE session_id=? ORDER BY id", (session_id,))]
        from backend.interview import respond, ALTERNATIVES, _language
        result = respond(messages, session["language"], session["profession"])
        draft = result.get("draft")
        if draft:
            connection.execute("DELETE FROM knowledge WHERE session_id=? AND status='draft'", (session_id,))
            connection.execute("INSERT INTO knowledge(session_id,title,content,profession,language,status,safety_restricted) VALUES (?,?,?,?,?,'draft',?)", (session_id, draft["title"], draft["content"], session["profession"], session["language"], draft.get("safety_restricted", False)))
    if result["state"] == "interviewing" and message.external_ai_consent:
        from backend.provider import select_follow_up
        choices = [result["reply"], ALTERNATIVES[_language(session["language"])][len(messages) - 1]]
        chosen = select_follow_up(messages, choices, True)
        result["mode"] = "enhanced" if chosen else "fallback"
        result["reply"] = chosen or result["reply"]
    return result


@app.post("/api/sessions/{session_id}/corrections")
def correct_message(session_id: int, correction: Correction, x_session_token: str | None = Header(default=None)):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = require_session(connection, session_id, x_session_token if isinstance(x_session_token, str) else None)
        rows = connection.execute("SELECT id, text FROM messages WHERE session_id=? ORDER BY id", (session_id,)).fetchall()
        if correction.message_index >= len(rows):
            raise HTTPException(404, "Message not found")
        messages = [row["text"] for row in rows]
        old = rows[correction.message_index]
        messages[correction.message_index] = correction.text
        if len("\n\n".join(messages)) > 30000:
            raise HTTPException(400, "Session transcript exceeds 30000 characters")
        connection.execute("INSERT INTO message_corrections(session_id,message_id,message_index,previous_text,text) VALUES (?,?,?,?,?)", (session_id, old["id"], correction.message_index, old["text"], correction.text))
        connection.execute("UPDATE messages SET text=? WHERE id=?", (correction.text, old["id"]))
        from backend.translation import invalidate_source
        for row in connection.execute("SELECT id FROM knowledge WHERE session_id=? AND status='approved'", (session_id,)).fetchall():
            invalidate_source(connection, row["id"])
        connection.execute("UPDATE knowledge SET status='superseded' WHERE session_id=? AND status='approved'", (session_id,))
        connection.execute("DELETE FROM knowledge WHERE session_id=? AND status='draft'", (session_id,))
        from backend.interview import respond
        result = respond(messages, session["language"], session["profession"])
        draft = result.get("draft")
        if draft:
            connection.execute("INSERT INTO knowledge(session_id,title,content,profession,language,status,safety_restricted) VALUES (?,?,?,?,?,'draft',?)", (session_id, draft["title"], draft["content"], session["profession"], session["language"], draft.get("safety_restricted", False)))
        return result


@app.get("/api/sessions/{session_id}/corrections")
def correction_history(session_id: int, x_session_token: str | None = Header(default=None)):
    with db() as connection:
        require_session(connection, session_id, x_session_token if isinstance(x_session_token, str) else None)
        rows = connection.execute("SELECT message_index, previous_text, text, created_at FROM message_corrections WHERE session_id=? ORDER BY id", (session_id,))
        return {"items": [dict(row) for row in rows]}


@app.post("/api/sessions/{session_id}/publish")
def publish(session_id: int, publication: Publication, x_session_token: str | None = Header(default=None)):
    if not publication.approved:
        raise HTTPException(400, "Explicit contributor approval is required")
    draft = publication.draft.model_dump()
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        session = require_session(connection, session_id, x_session_token if isinstance(x_session_token, str) else None)
        messages = [row[0] for row in connection.execute("SELECT text FROM messages WHERE session_id=? ORDER BY id", (session_id,))]
        transcript = "\n\n".join(messages)
        if not transcript:
            raise HTTPException(400, "Capture a contribution before publishing")
        from backend.interview import respond
        expected = respond(messages, session["language"], session["profession"]).get("draft")
        if not expected or draft["content"] != transcript or draft["title"] != expected["title"]:
            raise HTTPException(400, "Draft must use the captured transcript; send corrections as messages")
        fields = ("category", "problem", "symptoms", "observations", "possible_causes", "tools", "procedures", "precautions")
        if any(draft[field] and draft[field] not in transcript for field in fields):
            raise HTTPException(400, "Structured fields must come from the captured transcript")
        if len(messages) > 7:
            for field in fields:
                draft[field] = ""
        if draft["profession"] != session["profession"] or draft["language"] != session["language"]:
            raise HTTPException(400, "Draft must match the session")
        connection.execute("DELETE FROM knowledge WHERE session_id=? AND status='draft'", (session_id,))
        # Contributor approval and local safety review are separate decisions.
        restricted = True
        cursor = connection.execute("INSERT INTO knowledge(session_id,title,content,profession,language,status,safety_restricted) VALUES (?,?,?,?,?,'approved',?)", (session_id, draft["title"], draft["content"], draft["profession"], draft["language"], restricted))
        connection.execute("INSERT INTO knowledge_metadata(knowledge_id,category,source_transcript,problem,symptoms,observations,possible_causes,tools,procedures,precautions) VALUES (?,?,?,?,?,?,?,?,?,?)", (cursor.lastrowid, draft["category"], transcript, *(draft[field] for field in fields[1:])))
        connection.execute("INSERT INTO knowledge_fts(rowid,title,content,profession,language) VALUES (?,?,?,?,?)", (cursor.lastrowid, draft["title"], draft["content"], draft["profession"], draft["language"]))
        row = connection.execute("SELECT k.*, c.name AS contributor_name FROM knowledge k JOIN sessions s ON s.id=k.session_id JOIN contributors c ON c.id=s.contributor_id WHERE k.id=?", (cursor.lastrowid,)).fetchone()
        return dict(row)


PUBLIC_FIELDS = ("k.id,k.title,k.content,k.profession,k.language,c.name AS contributor_name,"
                 "COALESCE(m.category, '') AS category, COALESCE(m.source_transcript, '') AS source_transcript,"
                 "COALESCE(m.problem, '') AS problem, COALESCE(m.symptoms, '') AS symptoms,"
                 "COALESCE(m.observations, '') AS observations, COALESCE(m.possible_causes, '') AS possible_causes,"
                 "COALESCE(m.tools, '') AS tools, COALESCE(m.procedures, '') AS procedures,"
                 "COALESCE(m.precautions, '') AS precautions, m.created_at AS published_at")
PUBLIC_FROM = (" FROM knowledge k JOIN sessions s ON s.id=k.session_id "
               "JOIN contributors c ON c.id=s.contributor_id LEFT JOIN knowledge_metadata m ON m.knowledge_id=k.id ")


def search(connection, q="", profession="", language="", category=""):
    params = []
    clauses = ["k.status='approved'", "k.safety_restricted=0", "s.consent=1"]
    join = ""
    words = re.findall(r"\w+", q, flags=re.UNICODE)
    if q and not words:
        return []
    if words:
        join = "JOIN knowledge_fts f ON f.rowid=k.id"
        clauses.append("knowledge_fts MATCH ?")
        params.append(" OR ".join('"' + word + '"' for word in words))
        # FTS unicode61 splits Indic combining marks; retain an exact term check.
        indic_terms = [term.strip('.,?!:;') for term in q.split()
                       if any(unicodedata.category(ch).startswith('M') for ch in term)]
        if indic_terms:
            clauses.append("(" + " OR ".join("instr(k.title || ' ' || k.content || ' ' || k.profession, ?) > 0" for _ in indic_terms) + ")")
            params.extend(indic_terms)
    if profession:
        clauses.append("k.profession = ? COLLATE NOCASE")
        params.append(profession)
    if language:
        clauses.append("k.language = ? COLLATE NOCASE")
        params.append(language)
    if category:
        clauses.append("m.category = ? COLLATE NOCASE")
        params.append(category)
    sql = "SELECT " + PUBLIC_FIELDS + PUBLIC_FROM + join + " WHERE " + " AND ".join(clauses) + " ORDER BY k.id DESC LIMIT 50"
    return [dict(row) for row in connection.execute(sql, params)]


@app.get("/api/knowledge")
def list_knowledge(q: str = "", profession: str = "", language: str = "", category: str = ""):
    with db() as connection:
        return {"items": search(connection, q, profession, language, category)}


@app.get("/api/knowledge/{knowledge_id}")
def knowledge_detail(knowledge_id: int):
    with db() as connection:
        row = connection.execute("SELECT " + PUBLIC_FIELDS + PUBLIC_FROM + "WHERE k.id=? AND k.status='approved' AND k.safety_restricted=0 AND s.consent=1", (knowledge_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Knowledge not found")
        return dict(row)


@app.post("/api/learner/query")
def learner_query(query: LearnerQuery):
    from backend.translation import search_public
    translations = search_public(query.question, query.language)
    with db() as connection:
        items = search(connection, query.question, language=query.language)
    if translations:
        text = "\n\n".join(f'{item["title"]}\n{item["content"]}\n\nOriginal ({item["source"]["language"]}):\n{item["source"]["title"]}\n{item["source"]["content"]}' for item in translations)
        if items:
            text += "\n\n" + "\n\n".join(f'{item["title"]}\n{item["content"]}' for item in items)
        return {"answer": text, "sources": translations + items, "mode": "keyless", "reason": "Reviewed translations and original sources"}
    with db() as connection:
        from backend.provider import enabled
        candidates = search(connection, language=query.language) if query.external_ai_consent and enabled() else items
    from backend.interview import answer
    from backend.provider import enhance_answer
    result = enhance_answer(query.question, candidates, query.external_ai_consent)
    sources = [candidates[index] for index in result["indices"]] if result["status"] == "enhanced" else items
    return {"answer": result["answer"] or answer(query.question, items, query.language), "sources": sources,
            "mode": result["status"], "reason": result["reason"]}
