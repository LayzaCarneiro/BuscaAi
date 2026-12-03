"""Camada consultiva de IA do BuscaAI: RAG Técnico de Produto, Function Calling e Explicador Ancorado."""

from buscai.advisor.agent_tools import (
    ToolRoutingDecision,
    compare_product_groups,
    generate_grounded_ranking_summary,
    resolve_product_reference,
    route_turn_deterministic,
    route_turn_with_function_calling,
)
from buscai.advisor.rag_qa import (
    ProductQAResult,
    ProductRAGContext,
    answer_product_question,
    answer_product_question_deterministic,
    build_product_rag_context,
)

__all__ = [
    "ProductQAResult",
    "ProductRAGContext",
    "ToolRoutingDecision",
    "answer_product_question",
    "answer_product_question_deterministic",
    "build_product_rag_context",
    "compare_product_groups",
    "generate_grounded_ranking_summary",
    "resolve_product_reference",
    "route_turn_deterministic",
    "route_turn_with_function_calling",
]
