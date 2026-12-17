"""Explicit shopping criteria that can be recovered from authentic chat text."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from typing import Literal

from userintent.schema import PriceConstraint, UserIntent

Kind = Literal["requirement", "preference", "exclusion", "waiver"]


@dataclass(frozen=True)
class Criterion:
    key: str
    value: str | Decimal | None
    kind: Kind = "requirement"
    inclusive: bool = True


def normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )


_CATEGORIES = {
    "notebook": r"notebooks?|laptops?|macbooks?|thinkpad|ideapad|ultrabook",
    "smartphone": r"smartphones?|celulares|celular|iphone|galaxy",
    "monitor": r"monitores|monitor",
    "fone de ouvido": r"fones?(?: de ouvido)?|headphones?|headset|earbuds|airpods",
    "gta 6": r"gta (?:6|vi)|grand theft auto(?: vi)?",
}
_CATEGORY = re.compile(
    r"\b(?:" + "|".join(f"(?P<c{i}>{pattern})" for i, pattern in enumerate(_CATEGORIES.values())) + r")\b"
)
@cache
def _open_category_pattern() -> re.Pattern[str]:
    # The planner imports the intent package while initializing.
    from buscai.search.query_builder import OPEN_CATEGORY_EN_MAP

    aliases = sorted(OPEN_CATEGORY_EN_MAP, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(map(re.escape, aliases)) + r")\b")


_NON_PRICE_UNIT = r"(?:gb|tb|hz|dias?|horas?|meses|anos?|polegadas|kg|g|cm|mm|dolares|usd)"
_AMOUNT = (
    r"(?:r\$\s*)?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
    r"(?![\d.,]\d|\w|\s*" + _NON_PRICE_UNIT + r"\b)"
)
_CEILING = re.compile(r"\b(ate|no maximo|menos de|abaixo de|orcamento(?: de)?|teto(?: de)?)\s+" + _AMOUNT)
_FLOOR = re.compile(r"\b(a partir de|pelo menos|no minimo|acima de|mais de)\s+" + _AMOUNT)
_RANGE = re.compile(r"\bentre\s+" + _AMOUNT + r"\s+e\s+" + _AMOUNT)
_FOREIGN = re.compile(r"€|us\$|\b(?:euros?|eur|dolar(?:es)?|usd|libras?|gbp)\b")
_BRL_FALLBACK = re.compile(r"r\$\s*" + _AMOUNT + r"|" + _AMOUNT + r"\s*reais\b")
_USE = re.compile(
    r"\b(estudar|estudos|programar|programacao|trabalhar|trabalho|jogar|jogos|uso diario|dia a dia)\b"
)
_PRICE_PREFIX = r"\b(?:idealmente|preferencialmente|de preferencia|se possivel)\s+(?:(?:por|com|de)\s+)?"
_FLEXIBLE = re.compile(_PRICE_PREFIX + "$")
_PROFILES = {
    "custo-beneficio": "best_value",
    "custo beneficio": "best_value",
    "desempenho": "best_performance",
    "menor preco": "lowest_price",
    "uso profissional": "professional_use",
    "estudos": "study",
    "dia a dia": "everyday_use",
    "automatico": None,
}
_PROFILE = re.compile(r"\b(?:perfil(?: de)?|prioriz[eo])\s+(" + "|".join(_PROFILES) + r")\b")
_BRANDS = (
    "lenovo|dell|asus|acer|apple|hp|samsung|motorola|xiaomi|lg|aoc|sony|jbl|anker|bose|"
    "logitech|keychron|delonghi|breville|canon|nintendo|valve|asics|nike|adidas|columbia|seiko"
)
_RAM = r"\d+\s*gb(?:\s*(?:de\s+)?ram)?"
_SSD = r"(?:ssd\s+\d+\s*(?:gb|tb)|\d+\s*(?:gb|tb)\s+(?:de\s+)?ssd)"
_FEATURE = _SSD + "|" + _RAM + r"|anc|thunderbolt|bluetooth|oled|ips|4k|\d+\s*hz|ssd"
_WAIVER = (
    r"(?:nao precis[ao](?: mais)?(?: (?:ser|vir|ter|de))?|nao faco questao de|dispenso|abro mao de|"
    r"nao (?:exijo|tenho exigencia(?: de)?|tem que ter))"
)
_TARGET = re.compile(r"\b(" + _BRANDS + "|" + _FEATURE + r")\b")
_BRAND = re.compile(_BRANDS)
_QUANTITY_LINK = re.compile(
    r"\b(?:(?:tela|painel) de )?(?:no minimo|pelo menos|a partir de|acima de|mais de|ate|no maximo)$"
)
_BRAND_LINK = re.compile(r"\b(?:(?:da|do|a|o|um|uma) )?marca$|\b(?:da|do|um|uma|a|o)$")
_FEATURE_LINK = re.compile(r"\bcom(?: tela| painel)?$")
_DISPLAY = re.compile(r"\b(?:tela|painel)$")
_NEW_FEATURE = re.compile(r"(?:e )?com(?: tela| painel)?")
_DETERMINER_AT_END = re.compile(r"\b(?:um|uma|o|a|esse|essa|este|esta)\s*$")
_EXCLUSION = r"(?:nao (?:quero|aceito)|sem(?: (?:tela|painel))?|exceto|exclu[ao]|menos)"
_PREFERENCE = r"(?:prefiro|de preferencia|idealmente|preferencialmente|gostaria de)"
_NEGATED_PREFERENCE = re.compile(r"\b(?:nao\s+" + _PREFERENCE + "|" + _PREFERENCE + r"\s+nao)\b")
_NON_REQUIRED = re.compile(
    r"\b(?:" + _WAIVER + "|" + _EXCLUSION + "|" + _PREFERENCE + r"|nao faco questao|abro mao)\b"
)
_REQUIREMENT = re.compile(
    r"\b(?:(?:tem que|precisa) (?:ter|vir|ser)|exijo(?: que (?:tenha|venha|seja))?|"
    r"exigencia(?: de)?|(?:somente|so|apenas)(?: quero)?)$"
)
_REQUIRED_SUFFIX = re.compile(r"(?:e )?(?:obrigatori[oa]s?|indispensavel)\b")
_GENERAL_BRAND_RELEASE = (
    r"sem marca definida|sem marca(?=$|[.,!?])|(?:troque|mude) (?:so |apenas )?a marca|"
    r"(?:qualquer )?outra marca|(?:libere|dispenso|tanto faz) a marca|(?<!nao )abro mao da marca"
)
_BRAND_WAIVER = re.compile(
    r"\b(?:(?:nao tenho|sem) (?:nenhuma )?preferencia (?:nenhuma |alguma |especifica )?"
    r"(?:de|por|pela|quanto a|em relacao a|sobre) (?:a |uma |nenhuma )?marca|qualquer marca|" + _GENERAL_BRAND_RELEASE + r")\b"
)
_BRAND_REFUSAL = re.compile(
    r"(?:nao,? )?(?:(?:outra|qualquer) marca,? nao|"
    r"nao (?:(?:quero|aceito|pode ser)(?: de)? (?:outra|qualquer) marca|"
    r"(?:troque|mude|libere|quero mudar|quero trocar) a marca|abro mao da marca))"
)


def refuses_brand_change(message: str) -> bool:
    return bool(_BRAND_REFUSAL.fullmatch(normalize(message).strip(" .!?")))


_JOINT_WAIVER = _BRAND_WAIVER.pattern + r" (?:e )?nem (?:(?:de|por|do|pelo) )?"
_BUDGET_WAIVER = re.compile(
    r"\b(?:(?P<full_budget>sem orcamento|" + _JOINT_WAIVER + r"orcamento|"
    r"nao tenho (?:(?:um|nenhum) )?(?:limite(?: fixo)? de )?orcamento)|"
    r"(?:" + _JOINT_WAIVER + r"|(?:sem|nao tenho) )(?:(?:um|nenhum) )?"
    r"(?:limite|teto)(?: fixo)?(?: de (?:preco|orcamento))?)\b"
)
_DESCRIPTION = re.compile(
    r"\b(?:sem fios?|(?:pelo menos|menos de)\s+\d+(?:[.,]\d+)?\s*" + _NON_PRICE_UNIT + r")\b"
)
_PRICE_OPERATOR = re.compile(
    r"(?:" + _NON_REQUIRED.pattern + r"|\bnao\b)"
    r"(?:\s+(?:nao|mais|de|por|com|que|seja|pagar|gastar|custar|custe|investir|desembolsar))*"
    r"(?:\s+(?:nada|(?:um |o )?(?:valor|preco)(?: de)?))?\s*$"
)
_NEGATION = re.compile(r"\b(?:nao|nunca|jamais|nem)\b")
# Only a complete intransitive predicate or a predicate with its own object
# can end before a new target. Unknown predicates retain their negation.
_CLOSED_RELATIVE = re.compile(
    r"\bque (?P<negative>nao) (?:trav[ae]|esquent[ae]|faz barulho|da problema|deixa na mao)\b"
)
_PRICE_TRANSITION = re.compile(r"(?:(?:e )?(?:que )?(?:cust[ae]|fique|saia|seja)|e)?")
_TARGET_TRANSITION = re.compile(r"(?:(?:e )?" + _PREFERENCE + r"|e)?")
_NEGATIVE_PRICE_LINK = re.compile(
    # A negative infinitive still governs the bound. A completed product
    # description ("sem travar") has its own predicate.
    r"\bsem (?!travar$)(?:\w*(?:ar|er|ir)|que)\b"
)
_WAIVER_END = re.compile(r"\b" + _WAIVER + "$")
_EXCLUSION_END = re.compile(r"\b(?:" + _EXCLUSION + "|sem marca)$")
_SCOPED_PRICE = (
    r"(?:" + _PRICE_PREFIX + r"|\b(?:por|com)\s+)?"
    r"(?:" + "|".join(p.pattern for p in (_RANGE, _FLOOR, _CEILING, _BRL_FALLBACK)) + r")(?:\s+reais\b)?"
)
_BOUNDARY = re.compile(_BUDGET_WAIVER.pattern + "|" + _BRAND_WAIVER.pattern + "|" + _SCOPED_PRICE)


def _without_product_suffix(text: str) -> str:
    for pattern in (_CATEGORY, _open_category_pattern()):
        for match in pattern.finditer(text):
            if match.end() == len(text):
                return _DETERMINER_AT_END.sub("", text[:match.start()]).rstrip()
    return text
_RESTRICTION = re.compile(
    r"\b(?:obrigatori[oa]s?|indispensavel|exijo|exigencia|exclu[ao]|exceto|"
    r"(?:so|somente|apenas)(?! (?:ajuste|atualize|mude|para|ate|no maximo)\b)|"
    r"tem que|precisa (?:ter|ser)|nao quero|nao aceito|abro mao|dispenso|nao faco questao|nao precis[ao]|"
    r"sem (?:windows|bateria|carregador|marca))\b"
)


def _amount(text: str) -> Decimal:
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        text = text.replace(".", "")
    return Decimal(text)


def _has_open_negation(prefix: str, transition: re.Pattern[str]) -> bool:
    closed = {
        predicate.span("negative")
        for predicate in _CLOSED_RELATIVE.finditer(prefix)
        if transition.fullmatch(prefix[predicate.end():].strip())
    }
    return any(marker.span() not in closed for marker in _NEGATION.finditer(prefix))


def _unresolved_before_price(prefix: str) -> bool:
    # A comparison cannot decide polarity by itself, even without a cost verb.
    prefix = " ".join(prefix.split())
    return bool(
        _has_open_negation(prefix, _PRICE_TRANSITION)
        or _NEGATIVE_PRICE_LINK.search(prefix)
        or _PRICE_OPERATOR.search(prefix)
    )


def _targets(text: str, *, notebook: bool) -> list[Criterion]:
    # Scan the original clause. Keep price/waiver spans as grammatical boundaries
    # so a verb cannot jump over a price and bind to the next feature.
    boundaries = list(_BOUNDARY.finditer(text))
    pending = [marker.span() for marker in _RESTRICTION.finditer(text)]

    def discharge(start: int, end: int) -> None:
        pending[:] = [(a, b) for a, b in pending if a < start or b > end]

    last_end = 0
    scope_start = 0
    seen_target = False
    for boundary in boundaries:
        for prior in _TARGET.finditer(text, last_end, boundary.start()):
            last_end = prior.end()
            seen_target = True
        if _unresolved_before_price(text[last_end:boundary.start()]):
            return [Criterion("unsupported", text.strip())]
        last_end = boundary.end()
        if not seen_target:
            # The completed product request must not qualify a later feature.
            scope_start = last_end

    def context(start: int, end: int) -> str:
        words = []
        for boundary in boundaries:
            if start <= boundary.start() and boundary.end() <= end:
                # A standalone "de" between a target and its price is a link.
                # Keep it in the earlier polarity check ("gostaria de ...").
                segment = text[start:boundary.start()].split()
                if segment != ["de"]:
                    words.extend(segment)
                start = boundary.end()
        words.extend(text[start:end].split())
        return " ".join(words)

    result = []
    previous_target_end = 0
    can_start_feature = False
    for match in _TARGET.finditer(text):
        target = match.group()
        before = text[:match.start()].rstrip()
        after = text[match.end():].lstrip()
        brand = bool(_BRAND.fullmatch(target))
        if not brand and (ram := re.fullmatch(r"(\d+)\s*gb(?:\s*(?:de\s+)?ram)?", target)):
            typical_notebook_ram = ram[1] in {"4", "8", "12", "16", "24", "32", "48", "64", "96", "128"} and (
                notebook or bool(re.search(r"\b(?:notebooks?|laptops?|ram)\b", text))
            )
            if not target.endswith("ram") and (
                re.search(r"\b(?:ssd|armazenamento)$", before)
                or re.match(r"(?:ssd|de armazenamento)\b", after)
                or (not typical_notebook_ram and not re.match(r"(?:e )?obrigatori", after))
            ):
                continue
            target = f"{ram.group(1)}GB RAM"
        operator = context(scope_start, match.start())
        feature_link = None
        suffix = _REQUIRED_SUFFIX.match(after)
        required_suffix = suffix is not None
        optional_suffix = bool(re.match(r"(?:e )?(?:preferivel|opcional|se possivel)\b", after))
        if brand:
            if not re.search(r"\bsem marca$", operator):
                operator = _BRAND_LINK.sub("", operator).rstrip()
            # Strip only a linking preposition, never part of "exigencia de",
            # "gostaria de" or "abro mao de".
            if operator.endswith(" de") and not (
                _REQUIREMENT.search(operator) or re.search(r"\b(?:" + _WAIVER + "|" + _PREFERENCE + ")$", operator)
            ):
                operator = operator[:-3]
        else:
            between = context(previous_target_end, match.start())
            if target[0].isdigit():
                if re.search(r"\b(?:menos de|abaixo de|entre \d+ e)$", operator):
                    return [Criterion("unsupported", text.strip())]
                operator = _QUANTITY_LINK.sub("", operator).rstrip()
                between = _QUANTITY_LINK.sub("", between).rstrip()
            # Only a local "sem X" or positive brand choice ends at a fresh
            # connector. A verbal operator may still govern the whole list.
            if previous_target_end and can_start_feature and (
                _NEW_FEATURE.fullmatch(between)
                or (target.endswith("GB RAM") and re.fullmatch(
                    r"e (?:pelo menos|no minimo)", context(previous_target_end, match.start())
                ))
                or ((required_suffix or optional_suffix) and re.fullmatch(r"e(?: tela| painel)?", between))
            ):
                scope_start = previous_target_end
                operator = between
            feature_link = _FEATURE_LINK.search(operator)
            relative_link = feature_link or _DISPLAY.search(operator)
            if relative_link:
                operator = operator[:relative_link.start()].rstrip()
                if feature_link and not (_REQUIREMENT.search(operator) or _WAIVER_END.search(operator)):
                    operator = re.sub(r"\b(?:ser|vir)$", "", operator).rstrip()
        operator = _without_product_suffix(operator)

        requirement = _REQUIREMENT.search(operator)
        waiver = _WAIVER_END.search(operator)
        exclusion = _EXCLUSION_END.search(operator)
        explicit_requirement = bool(required_suffix or requirement)
        implicit_requirement = feature_link is not None or target.endswith("GB RAM")
        kind: Kind
        resolved = waiver or exclusion or requirement
        head = operator[:resolved.start()] if resolved else operator
        negated = _has_open_negation(head, _TARGET_TRANSITION)
        if negated or _NEGATED_PREFERENCE.search(operator) or (required_suffix and (waiver or exclusion)):
            return [Criterion("unsupported", text.strip())]
        product = re.sub(r"^(?:quero|preciso de|procuro) (?:comprar )?(?:um |uma )?", "", before)
        if waiver:
            kind = "waiver"
        elif exclusion:
            kind = "exclusion"
        elif re.search(r"\b" + _PREFERENCE + r"\s*$", operator):
            kind = "preference"
        elif _NON_REQUIRED.search(_DESCRIPTION.sub(" ", operator)):
            # An unresolved operator must not fall through to an implicit requirement.
            return [Criterion("unsupported", text.strip())]
        elif optional_suffix:
            kind = "preference"
        elif (
            brand and (_open_category_pattern().match(product) or _CATEGORY.match(product))
            and not _BRAND.search(before) and not re.match(r"ou (?:a |da )?(?:" + _BRANDS + r")\b", after)
        ):
            kind = "requirement"
        elif explicit_requirement or implicit_requirement:
            kind = "requirement"
        else:
            continue
        # Discharge only markers inside the actual operator and suffix.
        # A later target cannot resolve a restriction across a price.
        if resolved:
            start = max(previous_target_end, scope_start)
            for boundary in boundaries:
                if start <= boundary.end() <= match.start():
                    start = boundary.end()
            phrase = re.compile(r"\b" + r"\s+".join(resolved.group().split()) + r"\b")
            occurrences = list(phrase.finditer(text, start, match.start()))
            if occurrences:
                bound = occurrences[-1]
                discharge(*bound.span())
        if suffix:
            suffix_start = len(text) - len(after)
            discharge(suffix_start, suffix_start + suffix.end())
        previous_target_end = match.end()
        can_start_feature = (brand and kind in {"preference", "requirement"}) or (
            not brand and kind == "exclusion" and bool(re.search(r"\bsem$", operator))
        )
        key = "ram" if target.endswith("GB RAM") else target.casefold()
        if re.fullmatch(_SSD, target):
            capacity = re.search(r"(\d+)\s*(gb|tb)", target)
            assert capacity is not None
            key, target = "ssd", f"{capacity[1]}{capacity[2].upper()} SSD"
        result.append(Criterion(f"{'brand' if brand else 'feature'}:{key}", target, kind))
    return [Criterion("unsupported", text.strip())] if pending else result


POLITE_SEARCH = re.compile(
    r"^se (?:voce )?(?:puder|pode|possivel),? (?:me )?(?:buscar|procurar|pesquisar|mostrar|encontrar)\b\s*"
)


def read_criteria(message: str, *, prior_category: str | None = None) -> tuple[Criterion, ...]:
    if refuses_brand_change(message):
        return ()
    text = POLITE_SEARCH.sub("procuro ", normalize(message))
    text = re.sub(r"\bnao quero gastar mais de\b", "ate", text)
    changes: list[Criterion] = []
    categories = {tuple(_CATEGORIES)[int(match.lastgroup[1:])] for match in _CATEGORY.finditer(text) if match.lastgroup}
    open_category = _open_category_pattern().search(text)
    if open_category and re.match(r"\s+para\b", text[open_category.end():]):
        changes.append(Criterion("category", open_category.group()))
    elif len(categories) == 1:
        changes.append(Criterion("category", categories.pop()))
    elif categories:
        changes.append(Criterion("ambiguous", None))
    elif open_category:
        changes.append(Criterion("category", open_category.group()))

    budget_waivers = list(_BUDGET_WAIVER.finditer(text))
    for key, pattern in (("ceiling", _CEILING), ("floor", _FLOOR)):
        amounts = {
            (
                _amount(m[2]),
                m[1] not in {"menos de", "abaixo de", "acima de", "mais de"},
                "preference" if _FLEXIBLE.search(text[:m.start()]) else "requirement",
            )
            for m in pattern.finditer(text)
        }
        if len(amounts) == 1:
            amount, inclusive, kind = amounts.pop()
            if amount > 0:
                changes.append(Criterion(key, amount, inclusive=inclusive))
                if kind == "preference":
                    changes[-1] = Criterion(key, amount, "preference", inclusive)
        elif amounts:
            changes.append(Criterion("ambiguous", None))
    if _FOREIGN.search(text):
        changes.append(Criterion("unsupported", "orçamento em moeda estrangeira"))
    elif range_match := _RANGE.search(text):
        range_kind: Kind = "preference" if _FLEXIBLE.search(text[:range_match.start()]) else "requirement"
        changes.extend((
            Criterion("floor", _amount(range_match[1]), range_kind),
            Criterion("ceiling", _amount(range_match[2]), range_kind),
        ))
    elif budget_waivers:
        changes.append(Criterion("ceiling", None, "waiver"))
        if any(m["full_budget"] for m in budget_waivers) and not any(
            item.key == "floor" for item in changes
        ):
            changes.append(Criterion("floor", None, "waiver"))
    elif not any(item.key in {"ceiling", "floor"} for item in changes):
        amounts_brl = {
            (_amount(m[1] or m[2]), bool(_FLEXIBLE.search(text[:m.start()])))
            for m in _BRL_FALLBACK.finditer(text)
        }
        if len(amounts_brl) == 1 and (budget := amounts_brl.pop())[0] > 0:
            changes.append(Criterion("ceiling", budget[0], "preference" if budget[1] else "requirement"))
        elif amounts_brl:
            changes.append(Criterion("unsupported", "faixa de orçamento"))
    waiver = _BRAND_WAIVER.search(text)
    if waiver:
        # A postposed negation belongs to the proposal, not a new waiver.
        if re.match(r"\s*,?\s*nao\s*(?:$|[.,;!?])", text[waiver.end():]):
            return (Criterion("unsupported", "mudança de marca"),)
        text = re.sub(r"\b(?:" + _GENERAL_BRAND_RELEASE + r")\b", "qualquer marca", text)
    if profile := _PROFILE.search(text):
        value = _PROFILES[profile[1]]
        changes.append(Criterion("profile", value, "preference" if value else "waiver"))
    if (use := _USE.search(text)) and not (profile and use.start() >= profile.start() and use.end() <= profile.end()):
        changes.append(Criterion("use", use.group(), "preference"))
    if condition := re.search(r"\b(" + _WAIVER + r"|so|apenas|somente)\s+(nov[oa]s?|usad[oa]s?|recondicionad[oa]s?)\b", text):
        waived = bool(re.fullmatch(_WAIVER, condition[1]))
        value = condition[2].rstrip("s")[:-1] + "o"
        changes.append(Criterion("condition", None if waived else value, "waiver" if waived else "requirement"))
        text = text[:condition.start()] + text[condition.end():]
    category = next((item.value for item in changes if item.key == "category"), prior_category)
    text = re.sub(r"\bnao abro mao d(?:e|os?|as?) (?=(?:tela )?(?:" + _FEATURE + r")\b)", "exijo ", text)
    for clause in re.split(r"[;!?]|(?<!\d)[,.]|[,.](?!\d)|\be\s+(?=(?:nao|prefiro|exceto|preciso de|mantenha)\b)", text):
        changes.extend(_targets(clause, notebook=category == "notebook"))
    if waiver and not any(item.key in {"unsupported", "ambiguous"} for item in changes):
        if any(item.key.startswith("brand:") and item.kind in {"requirement", "preference"} for item in changes):
            return (Criterion("ambiguous", "marca"),)
        changes.append(Criterion("brand:*", None, "waiver"))
    return tuple(changes)


def mentions_brand(message: str, brand: str | None) -> bool:
    """Detect an old mention that can reintroduce a brand despite a correction."""
    return bool(re.search(r"\b(?:" + (re.escape(brand) if brand else _BRANDS) + r")\b", normalize(message)))


def brand_mentions(message: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\b(?:" + _BRANDS + r")\b", normalize(message)))


def collect_chat_criteria(
    message: str,
    history: Sequence[Mapping[str, str]] | None,
) -> tuple[dict[str, Criterion], dict[str, Criterion]]:
    """Replay user turns in order, returning active and retired criteria."""
    texts = [turn["content"] for turn in history or () if turn.get("role") == "user"]
    changes: dict[str, Criterion] = {}
    retired: dict[str, Criterion] = {}
    for text in (*texts, message):
        prior = changes.get("category")
        items = read_criteria(text, prior_category=str(prior.value) if prior else None)
        category = next((item for item in items if item.key == "category"), None)
        if category and "category" in changes and changes["category"] != category:
            retired.update(changes)
            changes.clear()
        for item in items:
            if item.key == "brand:*":
                changes = {
                    key: prior for key, prior in changes.items()
                    if not key.startswith("brand:") or prior.kind == "exclusion"
                }
            elif item.key.startswith("brand:") and item.kind in {"requirement", "preference"}:
                changes.pop("brand:*", None)
            changes[item.key] = item
    return changes, retired


def apply_explicit_chat_criteria(
    intent: UserIntent,
    message: str,
    history: Sequence[Mapping[str, str]] | None,
) -> UserIntent:
    """Apply the supported explicit grammar before the planner and its existing budget merge."""
    changes, retired = collect_chat_criteria(message, history)
    updates: dict[str, object] = {}
    category = changes.get("category")
    if category and intent.category != category.value:
        updates.update(category=category.value, search_query_en=None)
    condition = changes.get("condition")
    if condition:
        updates["condition"] = condition.value
    brand_changes = [item for key, item in changes.items() if key.startswith("brand:")]
    feature_changes = [item for key, item in changes.items() if key.startswith("feature:")]
    brand_waived = "brand:*" in changes
    # A new choice ends the waiver, but must not revive an earlier brand
    # inferred by the model. Keep explicit names outside the local vocabulary.
    user_text = [turn["content"] for turn in history or () if turn.get("role") == "user"] + [message]
    last_waiver = next((
        i for i in reversed(range(len(user_text)))
        if _BRAND_WAIVER.search(normalize(user_text[i]))
        and any(item.key == "brand:*" for item in read_criteria(user_text[i]))
    ), -1)
    after_waiver = normalize(" ".join(user_text[last_waiver + 1:])) if last_waiver >= 0 else None
    removed_brands = {
        normalize(brand) for brand in intent.brands
        if after_waiver is not None and not mentions_brand(after_waiver, normalize(brand))
    }

    def stale_brand(field: str, value: str) -> bool:
        if field not in {"brands", "preferred_features"} or after_waiver is None:
            return False
        name = normalize(value)
        if field == "preferred_features" and not _BRAND.fullmatch(name) and name not in removed_brands:
            return False
        return brand_waived or not mentions_brand(after_waiver, name)

    # A generated English query may still hard-code a retired or optional brand.
    # Let the planner translate the category and compose the active criteria.
    if query := intent.search_query_en:
        stale_query = after_waiver is not None and mentions_brand(query, None)
        if brand_waived or removed_brands or stale_query or any(
            item.kind != "requirement" and mentions_brand(query, str(item.value)) for item in brand_changes
        ):
            updates["search_query_en"] = None
    for field, criteria, kind in (
        ("brands", brand_changes, "requirement"),
        ("excluded_brands", brand_changes, "exclusion"),
        ("required_features", feature_changes, "requirement"),
        ("preferred_features", [*feature_changes, *brand_changes], "preference"),
        ("excluded_features", feature_changes, "exclusion"),
    ):
        old = [
            item for key, item in retired.items()
            if key.startswith("brand:" if field in {"brands", "excluded_brands"} else "feature:")
            or (field == "preferred_features" and key.startswith("brand:"))
        ]
        if not criteria and not old:
            continue
        names = {_identity(str(item.value)) for item in (*criteria, *old) if item.value}
        remaining = [
            value for value in getattr(intent, field)
            if _identity(value) not in names
            and not stale_brand(field, value)
        ]
        updates[field] = UserIntent.clean_list([
            *remaining, *(str(item.value) for item in criteria if item.kind == kind and item.value)
        ])
    if retired or "ceiling" in changes or "floor" in changes:
        price = intent.price.model_dump()
        for key, field in (("ceiling", "max"), ("floor", "min")):
            if bound := changes.get(key):
                price[f"{field}_price"] = float(bound.value) if isinstance(bound.value, Decimal) else None
                price[f"{field}_inclusive"] = bound.inclusive
            elif (old_bound := retired.get(key)) and isinstance(old_bound.value, Decimal) and (
                price[f"{field}_price"] == float(old_bound.value)
            ):
                price[f"{field}_price"] = None
        if "floor" in changes and "ceiling" not in changes and price["max_price"] is not None and (
            price["min_price"] > price["max_price"]
            or (price["min_price"] == price["max_price"] and not price["min_inclusive"])
        ):
            price.update(max_price=None, max_inclusive=True)
        if price["min_price"] is None or price["max_price"] is None or price["min_price"] <= price["max_price"]:
            if "ceiling" in changes or "floor" in changes:
                price.update(currency="BRL", is_hard_constraint=any(
                item.kind == "requirement" for key, item in changes.items() if key in {"ceiling", "floor"}
                ))
            updates["price"] = PriceConstraint.model_validate(price)
    return intent.model_copy(update=updates)


def _identity(value: str) -> str:
    text = normalize(value)
    if re.search(r"\b(?:ram|memoria)\b", text) and (amount := re.search(r"\b(\d+)\s*gb\b", text)):
        return f"{amount[1]}gbram"
    return "".join(text.split())
