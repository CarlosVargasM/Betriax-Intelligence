"""Independent corporate evidence graph. No external OSINT runtime."""
import sqlite3
import hashlib
import json
from datetime import datetime, timezone
from urllib.parse import urlparse

class Engine:
    def __init__(self, path=":memory:"):
        self.db=sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS entity(id TEXT PRIMARY KEY, name TEXT NOT NULL, jurisdiction TEXT NOT NULL, registry_id TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, entity_id TEXT NOT NULL REFERENCES entity(id), claim TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('unverified','verified','contradicted')));
        CREATE TABLE IF NOT EXISTS relation(id TEXT PRIMARY KEY, subject TEXT NOT NULL REFERENCES entity(id), object TEXT NOT NULL REFERENCES entity(id), kind TEXT NOT NULL, evidence_id TEXT NOT NULL REFERENCES evidence(id));
        """)
    @staticmethod
    def key(*parts):
        return hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()
    def company(self,name,jurisdiction,registry_id):
        name=name.strip()
        jurisdiction=jurisdiction.strip().upper()
        registry_id=registry_id.strip()
        if not all((name,jurisdiction,registry_id)):
            raise ValueError("Corporate registry identifier required")
        ident=self.key(jurisdiction,registry_id)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO entity VALUES(?,?,?,?)",(ident,name,jurisdiction,registry_id))
        return ident
    def evidence(self,entity,claim,source,status="unverified"):
        u=urlparse(source)
        if u.scheme!="https" or not u.hostname or u.username or u.password or not claim.strip():
            raise ValueError("Valid HTTPS source and claim required")
        ident=self.key(entity,claim,source,status)
        with self.db:
            self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(ident,entity,claim,source,datetime.now(timezone.utc).isoformat(),status))
        return ident
    def relate(self,subject,object,kind,evidence_id):
        if subject==object or not kind.strip():
            raise ValueError("Invalid relationship")
        row=self.db.execute("SELECT entity_id FROM evidence WHERE id=?",(evidence_id,)).fetchone()
        if not row or row[0]!=subject:
            raise ValueError("Evidence must belong to subject")
        ident=self.key(subject,object,kind,evidence_id)
        with self.db:
            self.db.execute("INSERT INTO relation VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING",(ident,subject,object,kind,evidence_id))
        return ident
    def graph(self):
        self.db.row_factory=sqlite3.Row
        return {k:[dict(r) for r in self.db.execute("SELECT * FROM "+t+" ORDER BY id")] for k,t in (("nodes","entity"),("evidence","evidence"),("edges","relation"))}
    def assessment(self,entity):
        rows=self.db.execute("SELECT status,COUNT(*) FROM evidence WHERE entity_id=? GROUP BY status",(entity,)).fetchall()
        counts=dict(rows)
        return {"entity":entity,"evidence_counts":counts,"decision":"manual_review","coverage":"unknown","risk_score":None}
    def close(self):
        self.db.close()
