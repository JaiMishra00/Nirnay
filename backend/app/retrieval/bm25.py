import json
import re
from unicodedata import normalize

from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from rank_bm25 import BM25Plus

from app.cases.schemas import Fact


MAX_FACTS = 4
EVIDENCE_CHAR_LIMIT = 4_000
STOP_WORDS = frozenset(
    "a an and are as at be been by can could did do does for from had has have how i if "
    "in is it me my of on or our s should so t tell than that the their them then there "
    "these they this those to us was we were what when where which who why will with would "
    "you your about".split()
)


def terms(text: str) -> list[str]:
    return [
        word for word in re.findall(r"[^\W_]+", normalize("NFKC", text).casefold())
        if word not in STOP_WORDS
    ]


def rank_evidence(question: str, facts: list[Fact]) -> list[Document]:
    query = terms(question)
    if not query:
        return []

    documents = []
    for fact in sorted(facts, key=lambda fact: fact.id):
        searchable = " ".join([fact.title, fact.text, *fact.keywords])
        if terms(searchable):
            documents.append(Document(
                page_content=searchable,
                metadata={
                    "id": fact.id,
                    "title": fact.title,
                    "text": fact.text,
                    "source": fact.source.model_dump(mode="json", exclude_none=True),
                },
            ))
    if not documents:
        return []

    # BM25+ keeps common query terms useful even in a small stakeholder corpus.
    retriever = BM25Retriever(
        docs=documents,
        vectorizer=BM25Plus([terms(document.page_content) for document in documents]),
        preprocess_func=terms,
    )
    # Sort the scores directly to keep fact-ID order on ties, including at the cutoff.
    scores = retriever.vectorizer.get_scores(query)
    ranked = sorted(zip(scores, documents), key=lambda pair: -pair[0])
    query_words = set(query)
    selected = []
    for _, document in ranked:
        if query_words.isdisjoint(terms(document.page_content)):
            continue
        candidate = [*selected, document]
        if len(json.dumps([doc.metadata for doc in candidate], ensure_ascii=False)) <= EVIDENCE_CHAR_LIMIT:
            selected = candidate
        if len(selected) == MAX_FACTS:
            break
    return selected
