from ...retrieval.search import search_pool


class Retrieve:
    def __init__(self, store, ai, corpus):
        self.store, self.ai, self.corpus = store, ai, corpus

    def __call__(self, state):
        events = []
        pool = search_pool(
            self.store, self.ai, self.corpus, state["queries"], state["code"], events
        )
        return dict(candidates=pool, _events=events)
