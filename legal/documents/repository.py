from ..values import digest, now


class Documents:
    def __init__(self, db, initialize=True):
        self.db = db
        if not initialize:
            return
        db.executescript("""
        CREATE TABLE IF NOT EXISTS case_files(
          id INTEGER PRIMARY KEY, dialog TEXT, name TEXT, hash TEXT, original BLOB,
          created TEXT, total INTEGER, active INTEGER, UNIQUE(dialog,name,hash));
        CREATE INDEX IF NOT EXISTS case_active ON case_files(dialog,active,name);
        CREATE TABLE IF NOT EXISTS case_parts(
          file_id INTEGER, num INTEGER, label TEXT, body TEXT, folded TEXT,
          PRIMARY KEY(file_id,num));
        CREATE TABLE IF NOT EXISTS case_notes(
          file_id INTEGER PRIMARY KEY, summary TEXT, model TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS case_briefs(
          dialog TEXT PRIMARY KEY, snapshot TEXT, summary TEXT, model TEXT, created TEXT);
        """)

    def existing(self, case, name, key):
        row = self.db.execute(
            "SELECT id,active FROM case_files WHERE dialog=? AND name=? AND hash=?",
            (case, name, key),
        ).fetchone()
        if row and not row["active"]:
            with self.db:
                self.activate(case, name, row["id"])
        return bool(row)

    def activate(self, case, name, doc):
        self.db.execute(
            "UPDATE case_files SET active=(id=?) WHERE dialog=? AND name=?", (doc, case, name)
        )

    def insert(self, case, name, key, raw, parts):
        with self.db:
            doc = self.db.execute(
                "INSERT INTO case_files(dialog,name,hash,original,created,total,active) VALUES(?,?,?,?,?,?,1)",
                (case, name, key, raw, now(), len(parts)),
            ).lastrowid
            self.db.executemany(
                "INSERT INTO case_parts VALUES(?,?,?,?,?)",
                (
                    (doc, i, label, text, (label + " " + text).casefold())
                    for i, (label, text) in enumerate(parts, 1)
                ),
            )
            self.activate(case, name, doc)

    def files(self, case):
        return [
            dict(r)
            for r in self.db.execute(
                """
            SELECT f.id,f.name,f.total,f.created,n.summary,n.model,n.created AS studied
            FROM case_files f LEFT JOIN case_notes n ON n.file_id=f.id
            WHERE f.dialog=? AND f.active=1 ORDER BY f.id""",
                (case,),
            )
        ]

    def outline(self, case):
        files = self.files(case)
        row = self.db.execute("SELECT * FROM case_briefs WHERE dialog=?", (case,)).fetchone()
        stale = bool(row and row["snapshot"] != digest(files))
        return dict(files=files, stale=stale, summary=row["summary"] if row and not stale else "")

    def parts(self, case, document_id=None, start=1, query="", limit=10, offset=0):
        sql = """SELECT f.id AS document_id,f.name,p.num,p.label,p.body FROM case_files f
               JOIN case_parts p ON p.file_id=f.id WHERE f.dialog=? AND f.active=1 AND p.num>=?"""
        args = [case, start]
        if document_id is not None:
            sql += " AND f.id=?"
            args.append(document_id)
        if query:
            sql += " AND instr(p.folded,?)>0"
            args.append(query.casefold())
        rows = self.db.execute(
            sql + " ORDER BY f.id,p.num LIMIT ? OFFSET ?", (*args, limit, offset)
        )
        return [dict(r) for r in rows]

    def note(self, doc, summary, model):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO case_notes VALUES(?,?,?,?)", (doc, summary, model, now())
            )

    def brief(self, case, files, summary, model):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO case_briefs VALUES(?,?,?,?,?)",
                (case, digest(files), summary, model, now()),
            )
