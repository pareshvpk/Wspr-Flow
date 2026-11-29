import sqlite3

from backend.main import search


def test_indic_queries_use_sqlite_tokenizer():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE contributors (id INTEGER, name TEXT);
        CREATE TABLE sessions (id INTEGER, contributor_id INTEGER, consent INTEGER);
        CREATE TABLE knowledge (id INTEGER, session_id INTEGER, title TEXT, content TEXT,
            profession TEXT, language TEXT, status TEXT, safety_restricted INTEGER);
        CREATE TABLE knowledge_metadata (knowledge_id INTEGER, category TEXT, source_transcript TEXT,
            problem TEXT, symptoms TEXT, observations TEXT, possible_causes TEXT, tools TEXT,
            procedures TEXT, precautions TEXT, created_at TEXT);
        CREATE VIRTUAL TABLE knowledge_fts USING fts5(title,content,profession,language);
        INSERT INTO contributors VALUES (1,'Test');
        INSERT INTO sessions VALUES (1,1,1);
    """)
    text = "மோட்டார் பேரிங்"
    connection.execute("INSERT INTO knowledge VALUES (1,1,?,?,'Mechanic','Tamil','approved',0)", (text, text))
    connection.execute("INSERT INTO knowledge_fts(rowid,title,content,profession,language) VALUES (1,?,?,'Mechanic','Tamil')", (text, text))
    assert [row["id"] for row in search(connection, "மோட்டார்")] == [1]
    assert search(connection, "மற்றவை") == []
    assert search(connection, "முட்டை") == []
