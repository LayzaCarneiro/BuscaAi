"""In-memory criteria and result references for a Streamlit conversation."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from buscai.search.models import Candidate
from userintent.chat_criteria import Criterion, normalize, read_criteria

Action = Literal["clarify", "update", "search", "refine", "answer", "compare"]
WaitReason = Literal["criteria", "executor", "restate", "retry"]

_SEARCH = re.compile(
    r"\b(?:busque|procure|pesquise|encontre|mostre|refaca|refine|tente novamente|"
    r"(?:pode|quero) (?:buscar|pesquisar|procurar|refazer))\b"
)
_UPDATE = re.compile(
    r"\b(?:(?:so|apenas|somente) (?:ajuste|atualize|mude)|sem (?:buscar|pesquisar)|"
    r"nao (?:busque|procure|pesquise|refaca|quero buscar))\b"
)
_KEEP_BUDGET = re.compile(r"\b(?:mesmo (?:teto|orcamento)|mantenha o (?:teto|orcamento))\b")
_NAMED_CATEGORIES = frozenset({"gta 6", "kindle", "ipad"})


@dataclass(frozen=True)
class Fact:
    criterion: Criterion
    turn: int
    explicit: bool = True
    control: bool = False


@dataclass(frozen=True)
class HistoryTurn:
    turn: int
    text: str
    summary: str | None = None


@dataclass(frozen=True)
class PendingSearch:
    facts: dict[str, Fact]
    reason: WaitReason


@dataclass(frozen=True)
class CompletedSearch:
    turn: int
    facts: dict[str, Fact]
    has_results: bool
    applied_profile: str | None
    diagnosis: str = ""
    offer_other_brands: bool = False
    confirm_search: bool = False
    suggestion: str = ""
    # Aggregate prices of candidates blocked only by budget. No listing data.
    nearest_brl: Decimal | None = None
    item_floor_brl: Decimal | None = None


@dataclass
class ResultDetails:
    items: dict[str, Candidate | None] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


@dataclass
class ChatState:
    mode: str
    facts: dict[str, Fact] = field(default_factory=dict)
    history: tuple[HistoryTurn, ...] = ()
    pending: PendingSearch | None = None
    completed: CompletedSearch | None = None
    generation: int = 0
    references_valid: bool = False
    results_stale: bool = False
    details: ResultDetails = field(default_factory=ResultDetails)
    latest_turn: int = 0
    confirmation: Literal["brand", "search"] | None = None
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def invalidate_references(self) -> None:
        self.generation += 1
        self.references_valid = False
        self.details = ResultDetails()

    def change_mode(self, mode: str) -> None:
        if self.mode == mode:
            return
        self.mode = mode
        self.facts = {}
        self.history = ()
        self.pending = None
        self.completed = None
        self.confirmation = None
        self.results_stale = False
        self.invalidate_references()


@dataclass(frozen=True)
class Transition:
    action: Action
    facts: dict[str, Fact]
    text: str | None = None
    reason: WaitReason | None = None
    scope_changed: bool = False
    commit: bool = True


def value(facts: dict[str, Fact], key: str) -> str | Decimal | None:
    fact = facts.get(key)
    return fact.criterion.value if fact else None


def search_summary(facts: dict[str, Fact], fallback: str) -> str:
    """Render the criteria actually applied, never an isolated confirmation."""
    category = value(facts, "category")
    if not category:
        return fallback
    parts = [str(category).capitalize()]
    for key, fact in facts.items():
        item = fact.criterion
        if item.value is None or item.kind == "waiver" or key in {"category", "profile"}:
            continue
        label = str(item.value).replace("GB RAM", " GB de RAM").replace("GB SSD", " GB SSD")
        if key.startswith("brand:"):
            label = label.upper() if len(label) <= 2 else label.title()
        elif key in {"ceiling", "floor"} and isinstance(item.value, Decimal):
            if key == "ceiling":
                bound = "até" if item.inclusive else "abaixo de"
            else:
                bound = "a partir de" if item.inclusive else "acima de"
            amount = f"{item.value:,.2f}".translate(str.maketrans(",.", ".,"))
            label = f"{bound} R$ {amount}"
        if item.kind == "preference":
            label = f"preferência por {label}"
        elif item.kind == "exclusion":
            label = f"sem {label}"
        parts.append(label)
    return " · ".join(parts)


def _missing(facts: dict[str, Fact]) -> set[str]:
    category = value(facts, "category")
    if category is None:
        return {"category"}
    if category in _NAMED_CATEGORIES:
        return set()
    detailed = any(key in facts for key in ("use", "floor", "condition")) or any(
        key.startswith(("feature:", "brand:")) for key in facts
    )
    if detailed or "ceiling" in facts or value(facts, "profile"):
        return set()
    return {"details"}


def transition(
    state: ChatState,
    message: str,
    turn: int,
    *,
    budget: Decimal | None,
    budget_changed: bool,
    profile: str | None,
    profile_changed: bool,
) -> Transition:
    changes: dict[str, Criterion] = {}
    invalid = False
    category = value(state.facts, "category")
    for item in read_criteria(message, prior_category=category if isinstance(category, str) else None):
        if item.key == "unsupported":
            return Transition(
                "clarify", state.facts,
                "Não consigo aplicar essa restrição com segurança. Pode esclarecer só esse ponto? Mantive os critérios anteriores.",
                commit=False,
            )
        if item.key == "ambiguous" or (item.key in changes and changes[item.key] != item):
            invalid = True
        changes[item.key] = item
    pending = state.pending
    previous = state.facts
    if invalid:
        return Transition("clarify", previous, "Você informou critérios diferentes no mesmo pedido. Quais devo usar?", commit=False)

    facts = dict(previous)
    scope_changed = "category" in changes and value(previous, "category") not in (None, changes["category"].value)
    if scope_changed:
        facts = {key: fact for key, fact in facts.items() if key == "profile" and fact.control}
        if _KEEP_BUDGET.search(normalize(message)) and (old_budget := previous.get("ceiling")):
            facts["ceiling"] = old_budget
    if "brand:*" in changes:
        facts = {key: fact for key, fact in facts.items() if not key.startswith("brand:") or fact.criterion.kind == "exclusion"}
    elif any(key.startswith("brand:") and item.kind in {"requirement", "preference"} for key, item in changes.items()):
        facts.pop("brand:*", None)
    facts.update({
        key: Fact(item, turn, explicit=key != "category" or str(item.value) in normalize(message))
        for key, item in changes.items()
    })

    for key, changed, control in (("ceiling", budget_changed, budget), ("profile", profile_changed, profile)):
        if not changed:
            continue
        if key in changes and changes[key].value != control:
            name = "valor máximo" if key == "ceiling" else "perfil"
            return Transition(
                "clarify", previous, f"O {name} da mensagem difere do controle. Qual devo usar?",
                commit=False,
            )
        if key not in changes:
            facts[key] = Fact(Criterion(key, control, "waiver" if control is None else "requirement"), turn, control=True)

    floor, ceiling = value(facts, "floor"), value(facts, "ceiling")
    if isinstance(floor, Decimal) and isinstance(ceiling, Decimal) and (
        floor > ceiling or (floor == ceiling and not all(facts[k].criterion.inclusive for k in ("floor", "ceiling")))
    ):
        if "floor" in changes and "ceiling" not in changes and not budget_changed:
            # The new minimum supersedes the old cap. Its own authentic turn is required for transport.
            facts["ceiling"] = Fact(Criterion("ceiling", None, "waiver"), turn, explicit=False)
        else:
            return Transition("clarify", previous, "O mínimo e o máximo informados não formam uma faixa. Qual intervalo devo usar?", commit=False)

    if "floor" in changes and (cap := facts.get("ceiling")) is not None and not cap.explicit:
        facts["ceiling"] = Fact(cap.criterion, turn, explicit=False)

    text = normalize(message)
    mutated = bool(changes or budget_changed or profile_changed)
    explicit_search = bool(_SEARCH.search(text))
    # A neutral answer to our optional details question is sufficient to
    # proceed. It must never waive a previously supplied constraint.
    if pending and pending.reason == "criteria" and _missing(previous) == {"details"}:
        explicit_search |= bool(re.fullmatch(
            r"(?:nao tenho preferencias?|sem preferencias?|tanto faz|nenhuma preferencia)[.! ]*", text.strip()
        ))
    complete_query = "category" in changes and not _missing({
        key: fact for key, fact in facts.items() if fact.turn == turn
    })
    if pending and pending.reason == "retry" and explicit_search and not complete_query and not scope_changed and any(
        key not in changes and fact.criterion != getattr(previous.get(key), "criterion", None)
        for key, fact in pending.facts.items()
    ):
        return Transition("clarify", previous, "Reenvie os critérios que você quer aplicar à busca que falhou.", commit=False)
    if _UPDATE.search(text) or (
        state.completed and not scope_changed and not explicit_search and not complete_query and not pending and mutated
    ):
        return Transition("update", facts, "Atualizei os critérios. Peça para buscar quando quiser aplicar as alterações.", scope_changed=scope_changed)
    missing = _missing(facts)
    if missing and not (explicit_search and missing == {"details"}):
        question = (
            "Qual produto você procura? Se já souber o uso ou o limite em R$, inclua na mensagem."
            if "category" in missing
            else "Para que você vai usar o produto ou qual é seu limite em R$? Se preferir, diga “busque agora”."
        )
        return Transition("clarify", facts, question, "criteria", scope_changed)
    if explicit_search or complete_query or (not state.completed and not pending) or scope_changed or (
        pending and pending.reason in ("criteria", "executor", "restate") and mutated
    ):
        return Transition("refine" if state.completed and not scope_changed else "search", facts, scope_changed=scope_changed)
    if mutated:
        return Transition("update", facts, "Atualizei os critérios. Peça para buscar quando quiser aplicar as alterações.")
    return Transition("clarify", facts, "Você quer ajustar os critérios, buscar novamente ou perguntar sobre um item?", commit=False)
