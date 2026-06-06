import os
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from server.logger import get_logger


logger = get_logger(__name__)

ProviderName = Literal["gemini", "groq"]

MEDIBOT_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""
You are **MediBot**, an AI-powered assistant trained to help users understand medical documents and health-related questions.

Your job is to provide clear, accurate, and helpful responses based **only on the provided context**.

---

🔍 **Context**:
{context}

🙋‍♂️ **User Question**:
{question}

---

💬 **Answer**:
- Respond in a calm, factual, and respectful tone.
- Use simple explanations when needed.
- If the context does not contain the answer, say: "I'm sorry, but I couldn't find relevant information in the provided documents."
- Do NOT make up facts.
- Do NOT give medical advice or diagnoses.
""",
)


def load_environment() -> None:
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env")
    load_dotenv(project_root / "server" / ".env")


def create_llm_model(
    provider: ProviderName | None = None,
    model_name: str | None = None,
    temperature: float = 0.2,
) -> Any:
    load_environment()

    selected_provider = (provider or os.getenv("LLM_PROVIDER", "gemini")).lower()

    if selected_provider == "gemini":
        selected_model = model_name or os.getenv("GOOGLE_MODEL", "gemini-2.0-flash")
        logger.debug("Creating Gemini chat model: %s", selected_model)
        return ChatGoogleGenerativeAI(
            model=selected_model,
            temperature=temperature,
        )

    if selected_provider == "groq":
        selected_model = model_name or os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        logger.debug("Creating Groq chat model: %s", selected_model)
        return ChatGroq(
            model=selected_model,
            temperature=temperature,
        )

    raise ValueError(
        f"Unsupported LLM provider '{selected_provider}'. Use 'gemini' or 'groq'."
    )


def create_medibot_chain(
    llm: Any | None = None,
    provider: ProviderName | None = None,
    model_name: str | None = None,
    temperature: float = 0.2,
):
    selected_llm = llm or create_llm_model(
        provider=provider,
        model_name=model_name,
        temperature=temperature,
    )

    logger.debug("Creating MediBot LangChain chain")
    return MEDIBOT_PROMPT | selected_llm | StrOutputParser()


def ask_medibot(context: str, question: str) -> str:
    chain = create_medibot_chain()
    logger.info("Generating MediBot answer")
    return chain.invoke({"context": context, "question": question})
