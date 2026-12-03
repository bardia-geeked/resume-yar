try:
    import langchain

    if not hasattr(langchain, "debug"):
        langchain.debug = False
except ImportError:
    pass

from app.agent.ingest import ingest_graph

__all__ = ["ingest_graph"]
