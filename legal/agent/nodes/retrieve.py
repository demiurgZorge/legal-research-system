from ...retrieval.search import search_pool


class Retrieve:
    def __init__(self, store, ai, corpus):
        self.store, self.ai, self.corpus = store, ai, corpus

    def __call__(self, state):
        events = []
        practice = [] if getattr(self.corpus, "supports_practice", False) is True else None
        pool = search_pool(
            self.store,
            self.ai,
            self.corpus,
            state["queries"],
            state["code"],
            events,
            practice=practice,
        )
        if practice:
            events.append(
                dict(
                    tool="search_practice",
                    args={"query": state["queries"][0]},
                    output=practice,
                    status="ok",
                )
            )
        return dict(candidates=pool, practice=practice or [], _events=events)
