from base64 import b64encode


class Drafts:
    def __init__(self, db, initialize):
        self.db = db
        if initialize:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS case_drafts(
            id TEXT PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
            filename TEXT NOT NULL, content BLOB NOT NULL);
            CREATE INDEX IF NOT EXISTS draft_run ON case_drafts(run_id);
            """)

    def save(self, run_id, files):
        self.db.executemany(
            "INSERT INTO case_drafts VALUES(?,?,?,?)",
            ((m["id"], run_id, m["filename"], raw) for m, raw in files),
        )

    def list(self, case):
        rows = self.db.execute(
            """SELECT d.id,d.filename,r.id AS run_id,r.created
            FROM case_drafts d JOIN runs r ON r.id=d.run_id
            WHERE r.dialog=? ORDER BY r.id DESC,d.rowid""",
            (case,),
        )
        return list(map(dict, rows))

    def download(self, case, key):
        row = self.db.execute(
            """SELECT d.filename,d.content FROM case_drafts d
            JOIN runs r ON r.id=d.run_id WHERE d.id=? AND r.dialog=?""",
            (key, case),
        ).fetchone()
        if not row:
            raise ValueError("Черновик не найден в деле")
        return dict(filename=row["filename"], content=b64encode(row["content"]).decode("ascii"))
