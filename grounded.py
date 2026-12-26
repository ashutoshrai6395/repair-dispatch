"""Optional CPU inference. The model cannot change a price or book a visit."""

import os
from functools import lru_cache
from typing import Any, Literal

from langchain_core.language_models.llms import LLM
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import PromptTemplate
from langsmith import traceable
from pydantic import BaseModel

from language import retrieve


class Choice(BaseModel):
    answer: Literal["yes", "no"]


class LocalChat(LLM):
    engine: Any

    @property
    def _llm_type(self):
        return "local-gguf"

    def _call(self, prompt, stop=None, run_manager=None, **kwargs):
        response = self.engine.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=30,
            response_format={
                "type": "json_object",
                "schema": Choice.model_json_schema(),
            },
        )
        return response["choices"][0]["message"]["content"]


@lru_cache(maxsize=1)
def chain(path):
    from llama_cpp import Llama

    engine = Llama(model_path=path, n_ctx=1024, n_threads=3, verbose=False)
    return (
        PromptTemplate.from_template(
            "Read this question: {question}\nHere is a possible answer: {answer}\nDoes this answer address the question? Respond yes or no."
        )
        | LocalChat(engine=engine)
        | PydanticOutputParser(pydantic_object=Choice)
    )


@traceable(name="grounded-answer")
def answer(question):
    sources = retrieve(question)
    if not sources:
        return []
    source = sources[0]
    if path := os.getenv("FAQ_GGUF"):
        try:
            choice = chain(path).invoke(
                dict(question=question, answer=source["answer"])
            )
        except Exception:
            return []
        if choice.answer != "yes":
            return []
        source["mode"] = "local-gguf"
    else:
        source["mode"] = "extractive"
    return sources
