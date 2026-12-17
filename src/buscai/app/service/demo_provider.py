"""Provedores sintéticos determinísticos para o modo Demo Offline da interface Streamlit.

Permite exercitar 100% do pipeline real do BuscaAI (QueryBuilder -> Deduplicação
Semântica -> Validação por Evidências -> Relaxamento -> Reranking Multicritério
-> Explicabilidade PT-BR) sem consumir cotas externas nem exigir chaves de API.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from decimal import Decimal

from buscai.catalog_registry import load_default_registry
from buscai.orchestration import OrchestrationDependencies, SearchOrchestrator
from buscai.pricing import CurrencyConverter, FixedEnvExchangeRateProvider
from buscai.ranking.pipeline import RankingPipeline
from buscai.search.models import Candidate, SearchQuery, SearchResponse, SellerInfo, ShippingInfo
from buscai.search.query_builder import OPEN_CATEGORY_EN_MAP, QueryBuilder, translate_open_category_en
from buscai.search.quota import QuotaGuard, RequestCallBudget
from buscai.semantic.embeddings import DeterministicStubEmbeddingProvider, EmbeddingService
from buscai.semantic.pipeline import SemanticSearchProcessor
from buscai.validation.pipeline import ValidationPipeline
from userintent.chat_criteria import apply_explicit_chat_criteria
from userintent.schema import PriceConstraint, UserIntent

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("notebook", ("notebook", "notebooks", "laptop", "laptops", "macbook", "thinkpad", "ideapad", "ultrabook")),
    ("smartphone", ("smartphone", "smartphones", "celular", "celulares", "iphone", "galaxy", "motorola", "xiaomi")),
    ("monitor", ("monitor", "monitores", "tela ips", "ultrawide", "144hz", "165hz", "display 4k")),
    ("fone de ouvido", ("fone", "fones", "headphone", "headphones", "headset", "earbuds", "bluetooth anc", "airpods")),
)

_KNOWN_BRANDS: tuple[str, ...] = (
    "Lenovo",
    "Dell",
    "ASUS",
    "Acer",
    "Apple",
    "HP",
    "Samsung",
    "Motorola",
    "Xiaomi",
    "LG",
    "AOC",
    "Sony",
    "JBL",
    "Anker",
    "Bose",
    "Logitech",
    "Keychron",
    "DeLonghi",
    "Breville",
    "Canon",
    "Nintendo",
    "Valve",
    "ASICS",
    "Nike",
    "Adidas",
    "Columbia",
    "Seiko",
)

_FEATURE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("32GB RAM", re.compile(r"\b32\s*gb(?:\s*de)?\s*ram\b", re.IGNORECASE)),
    ("16GB RAM", re.compile(r"\b16\s*gb(?:\s*de)?\s*ram\b", re.IGNORECASE)),
    ("8GB RAM", re.compile(r"\b8\s*gb(?:\s*de)?\s*ram\b", re.IGNORECASE)),
    ("1TB SSD", re.compile(r"\b1\s*tb(?:\s*de)?\s*(?:ssd)?\b", re.IGNORECASE)),
    ("512GB SSD", re.compile(r"\b512\s*gb(?:\s*de)?\s*(?:ssd)?\b", re.IGNORECASE)),
    ("256GB", re.compile(r"\b256\s*gb\b", re.IGNORECASE)),
    ("ANC", re.compile(r"\b(?:anc|cancelamento\s+de\s+ru[ií]do)\b", re.IGNORECASE)),
    ("Bluetooth", re.compile(r"\bbluetooth\b", re.IGNORECASE)),
    ("144Hz", re.compile(r"\b(?:144|165)\s*hz\b", re.IGNORECASE)),
    ("4K", re.compile(r"\b4k\b", re.IGNORECASE)),
    ("IPS", re.compile(r"\bips\b", re.IGNORECASE)),
    ("OLED", re.compile(r"\boled\b", re.IGNORECASE)),
    ("5G", re.compile(r"\b5g\b", re.IGNORECASE)),
)

_USE_CASE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("modelagem 3D", re.compile(r"\b(?:modelagem\s*3d|renderiza[çc][aã]o|blender|autocad|arquitetura)\b", re.IGNORECASE)),
    ("edição de vídeo", re.compile(r"\b(?:edi[çc][aã]o\s+de\s+v[ií]deo|premiere|davinci)\b", re.IGNORECASE)),
    ("programação", re.compile(r"\b(?:programar|programa[çc][aã]o|dev|desenvolvimento|computa[çc][aã]o)\b", re.IGNORECASE)),
    ("estudos", re.compile(r"\b(?:estudar|estudo|estudos|faculdade|universidade)\b", re.IGNORECASE)),
    ("ambiente barulhento", re.compile(r"\b(?:barulh\w*|avi[aã]o|foco|concentra[çc][aã]o)\b", re.IGNORECASE)),
    ("trabalho", re.compile(r"\b(?:trabalho|trabalhar|escrit[oó]rio|home\s*office|profissional|reuni[oõ]es)\b", re.IGNORECASE)),
    ("jogos", re.compile(r"\b(?:jogar|jogo|jogos|gamer|gaming)\b", re.IGNORECASE)),
    ("uso diário", re.compile(r"\b(?:dia\s+a\s+dia|cotidiano|uso\s+di[aá]rio)\b", re.IGNORECASE)),
)

_PROFILE_CONTEXT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("estudante de computação", re.compile(r"\bestudante\s+de\s+(?:computa[çc][aã]o|sistemas|engenharia|ti)\b", re.IGNORECASE)),
    ("estudante", re.compile(r"\bestudante\b", re.IGNORECASE)),
    ("designer", re.compile(r"\bdesigner\b", re.IGNORECASE)),
    ("programador", re.compile(r"\b(?:programador\w*|desenvolvedor\w*)\b", re.IGNORECASE)),
)

_BUDGET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:at[eé]|no\s+m[aá]ximo|abaixo\s+de|menos\s+de|or[çc]amento(?:\s+de)?|teto(?:\s+de)?)\s*"
        r"(?:r\$\s*)?(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d{1,2})?)",
        re.IGNORECASE,
    ),
    re.compile(r"r\$\s*(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d{1,2})?)", re.IGNORECASE),
    re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)\s*reais\b", re.IGNORECASE),
)


def _parse_brl_amount(raw: str) -> float | None:
    cleaned = raw.strip()
    if "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        cleaned = cleaned.replace(".", "")
    try:
        val = float(cleaned)
    except ValueError:
        return None
    return val if val > 0 else None


class DemoIntentExtractor:
    """Extrator determinístico offline compatível com o protocolo de IntentExtractor."""

    def extract(
        self,
        user_text: str,
        *,
        conversation_history: Sequence[Mapping[str, str]] | None = None,
        request_id: str | None = None,
    ) -> UserIntent:
        user_turns: list[str] = []
        if conversation_history:
            for turn in conversation_history:
                if turn.get("role") == "user" and turn.get("content"):
                    user_turns.append(str(turn["content"]).strip())
        user_turns.append(user_text.strip())
        combined = " ".join(t for t in user_turns if t)
        lowered = combined.casefold()
        norm_lowered = "".join(
            ch for ch in unicodedata.normalize("NFKD", lowered) if not unicodedata.combining(ch)
        )

        detected_category: str | None = None
        open_query_en: str | None = None
        for category, keywords in _CATEGORY_KEYWORDS:
            if any(kw in lowered for kw in keywords):
                detected_category = category
                break

        if detected_category is None:
            for alias_pt, term_en in sorted(OPEN_CATEGORY_EN_MAP.items(), key=lambda kv: -len(kv[0])):
                if re.search(rf"\b{re.escape(alias_pt)}\b", norm_lowered):
                    detected_category = alias_pt
                    open_query_en = term_en
                    break

        if detected_category is None:
            return UserIntent(
                category=None,
                clarification_needed=True,
                clarification_question=(
                    "Qual produto você procura (ex.: notebook, smartphone, cafeteira expresso, câmera, teclado...) "
                    "e qual é o seu orçamento aproximado em R$?"
                ),
                query=user_text.strip(),
            )

        # Se o usuário mandou apenas o nome da categoria no 1º turno sem detalhes nem orçamento, pede refinamento.
        word_count = len(combined.split())
        max_price: float | None = None
        for pattern in _BUDGET_PATTERNS:
            matches = list(pattern.finditer(combined))
            if matches:
                # Usa a menção mais recente de orçamento (suporta refinamento multi-turn).
                parsed = _parse_brl_amount(matches[-1].group(1))
                if parsed is not None:
                    max_price = parsed
                    break

        features = [label for label, pat in _FEATURE_PATTERNS if pat.search(combined)]
        use_cases = [label for label, pat in _USE_CASE_PATTERNS if pat.search(combined)]
        profile_ctx = [label for label, pat in _PROFILE_CONTEXT_PATTERNS if pat.search(combined)]
        brands: list[str] = []
        excluded_brands: list[str] = []
        for brand in _KNOWN_BRANDS:
            b_low = brand.casefold()
            if re.search(rf"\b(?:sem|exceto|menos|n[aã]o\s+quero)\s+{re.escape(b_low)}\b", lowered):
                excluded_brands.append(brand)
            elif re.search(rf"\b{re.escape(b_low)}\b", lowered):
                brands.append(brand)

        specific_named_title = detected_category in {"gta 6", "gta vi", "grand theft auto", "kindle", "ipad"}
        if (
            not conversation_history
            and not specific_named_title
            and word_count <= 2
            and max_price is None
            and not features
            and not use_cases
            and not brands
        ):
            return UserIntent(
                category=detected_category,
                clarification_needed=True,
                clarification_question=(
                    f"Ótimo! Para buscar o melhor {detected_category}, qual é o seu orçamento máximo em R$ "
                    "e para qual finalidade pretende usar?"
                ),
                query=combined,
            )

        condition: str | None = None
        if re.search(r"\bnovo[s]?\b", lowered):
            condition = "novo"
        elif re.search(r"\b(?:recondicionado|refurbished)\b", lowered):
            condition = "recondicionado"

        price_constraint = (
            PriceConstraint(max_price=max_price, currency="BRL", is_hard_constraint=True)
            if max_price is not None
            else PriceConstraint()
        )
        if open_query_en is None:
            open_query_en = translate_open_category_en(detected_category)

        intent = UserIntent(
            category=detected_category,
            price=price_constraint,
            brands=brands,
            excluded_brands=excluded_brands,
            use_cases=use_cases,
            profile_context=profile_ctx,
            required_features=features,
            condition=condition,
            query=combined[:300],
            search_query_en=open_query_en,
        )
        if conversation_history is None:
            return intent
        return apply_explicit_chat_criteria(intent, user_text, conversation_history)


def _demo_catalog() -> dict[str, tuple[Candidate, ...]]:
    return {
        "notebook": (
            Candidate(
                item_id="demo-nb-101",
                source="demo_ebay",
                title="Lenovo IdeaPad Slim 5 14 Ryzen 7 16GB RAM 512GB SSD IPS Laptop",
                price=Decimal("689.00"),
                currency="USD",
                condition="New",
                brand="Lenovo",
                model="IdeaPad Slim 5",
                categories=("Laptops & Netbooks", "notebook"),
                short_description=(
                    "Chassi de alumínio leve (1,46 kg), slot SSD M.2 2242/2280 PCIe 4.0 substituível (permite upgrade de SSD até 1 TB), "
                    "memória LPDDR5 soldada, bateria interna integrada de 56,6 Wh (não removível) com recarga rápida USB-C 65W."
                ),
                aspects={
                    "Brand": ("Lenovo",),
                    "RAM Size": ("16 GB LPDDR5 (soldada)",),
                    "SSD Capacity": ("512 GB M.2 NVMe (substituível / permite upgrade)",),
                    "Screen Size": ("14 in",),
                    "Processor": ("AMD Ryzen 7 7730U",),
                    "Battery": ("56.6 Wh integrada (não removível)",),
                    "Ports": ("2x USB-C, 2x USB-A 3.2, HDMI 1.4, leitor MicroSD",),
                    "Manufacturer Warranty": ("1 ano Lenovo limitada",),
                },
                item_web_url="https://www.ebay.com/itm/110000000101",
                seller=SellerInfo(username="tech_direct_us", feedback_percentage=Decimal("99.4"), feedback_score=4820),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-nb-102",
                source="demo_ebay",
                title="Lenovo IdeaPad Slim 5 14in AMD Ryzen 7 16GB 512GB SSD Notebook",
                price=Decimal("715.00"),
                currency="USD",
                condition="New",
                brand="Lenovo",
                model="IdeaPad Slim 5",
                categories=("Laptops & Netbooks", "notebook"),
                short_description=(
                    "Chassi de alumínio leve (1,46 kg), slot SSD M.2 2242/2280 PCIe 4.0 substituível (permite upgrade de SSD até 1 TB), "
                    "memória LPDDR5 soldada, bateria interna integrada de 56,6 Wh (não removível) com recarga rápida USB-C 65W."
                ),
                aspects={
                    "Brand": ("Lenovo",),
                    "RAM Size": ("16 GB LPDDR5 (soldada)",),
                    "SSD Capacity": ("512 GB M.2 NVMe (substituível / permite upgrade)",),
                    "Screen Size": ("14 in",),
                    "Processor": ("AMD Ryzen 7 7730U",),
                    "Battery": ("56.6 Wh integrada (não removível)",),
                    "Ports": ("2x USB-C, 2x USB-A 3.2, HDMI 1.4, leitor MicroSD",),
                    "Manufacturer Warranty": ("1 ano Lenovo limitada",),
                },
                item_web_url="https://www.ebay.com/itm/110000000102",
                seller=SellerInfo(username="laptop_outlet_ny", feedback_percentage=Decimal("98.6"), feedback_score=1950),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-nb-103",
                source="demo_ebay",
                title="Dell Inspiron 15 3530 Intel Core i7 16GB RAM 512GB SSD FHD",
                price=Decimal("645.00"),
                currency="USD",
                condition="New",
                brand="Dell",
                model="Inspiron 15 3530",
                categories=("Laptops & Netbooks", "notebook"),
                short_description=(
                    "Permite upgrade tanto de memória RAM (2 slots SO-DIMM até 32 GB) quanto de SSD M.2 NVMe. "
                    "Bateria interna de 41 Wh não removível pelo usuário externo, teclado numérico completo."
                ),
                aspects={
                    "Brand": ("Dell",),
                    "RAM Size": ("16 GB DDR4 (2 slots SO-DIMM expansível)",),
                    "SSD Capacity": ("512 GB M.2 PCIe NVMe (permite upgrade)",),
                    "Screen Size": ("15.6 in",),
                    "Processor": ("Intel Core i7-1355U",),
                    "Battery": ("41 Wh interna (não removível)",),
                    "Ports": ("USB-C, 2x USB-A, HDMI 1.4, leitor SD",),
                    "Manufacturer Warranty": ("1 ano Dell",),
                },
                item_web_url="https://www.ebay.com/itm/110000000103",
                seller=SellerInfo(username="dell_authorized_reseller", feedback_percentage=Decimal("99.1"), feedback_score=9100),
                shipping=ShippingInfo(free_shipping=False, cost=Decimal("22.00"), currency="USD", estimated_max_days=7),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-nb-104",
                source="demo_ebay",
                title="Acer Aspire 5 15.6 Core i5 8GB RAM 512GB SSD Windows 11",
                price=Decimal("449.00"),
                currency="USD",
                condition="New",
                brand="Acer",
                model="Aspire 5",
                categories=("Laptops & Netbooks", "notebook"),
                aspects={
                    "Brand": ("Acer",),
                    "RAM Size": ("8 GB",),
                    "SSD Capacity": ("512 GB",),
                    "Screen Size": ("15.6 in",),
                },
                item_web_url="https://www.ebay.com/itm/110000000104",
                seller=SellerInfo(username="value_pc_store", feedback_percentage=Decimal("98.9"), feedback_score=2300),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-nb-105",
                source="demo_ebay",
                title="ASUS Zenbook 14 OLED Intel Core Ultra 7 32GB RAM 1TB SSD",
                price=Decimal("1080.00"),
                currency="USD",
                condition="New",
                brand="ASUS",
                model="Zenbook 14 OLED",
                categories=("Laptops & Netbooks", "notebook"),
                aspects={
                    "Brand": ("ASUS",),
                    "RAM Size": ("32 GB",),
                    "SSD Capacity": ("1 TB",),
                    "Screen Size": ("14 in",),
                    "Features": ("OLED",),
                },
                item_web_url="https://www.ebay.com/itm/110000000105",
                seller=SellerInfo(username="pro_computing_hub", feedback_percentage=Decimal("99.7"), feedback_score=6400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-nb-106",
                source="demo_ebay",
                title="Lenovo LOQ 15 Ryzen 7 NVIDIA GeForce RTX 4050 16GB RAM 512GB SSD 144Hz Gaming Laptop",
                price=Decimal("899.00"),
                currency="USD",
                condition="New",
                brand="Lenovo",
                model="LOQ 15 RTX 4050",
                categories=("Laptops & Netbooks", "notebook"),
                aspects={
                    "Brand": ("Lenovo",),
                    "RAM Size": ("16 GB",),
                    "SSD Capacity": ("512 GB",),
                    "GPU": ("NVIDIA GeForce RTX 4050",),
                    "Graphics Processing Type": ("Dedicated Graphics",),
                    "Screen Size": ("15.6 in",),
                },
                item_web_url="https://www.ebay.com/itm/110000000106",
                seller=SellerInfo(username="creator_workstations_us", feedback_percentage=Decimal("99.5"), feedback_score=7200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
        ),
        "smartphone": (
            Candidate(
                item_id="demo-sp-201",
                source="demo_ebay",
                title="Samsung Galaxy S24 5G 256GB Unlocked Smartphone Marble Gray",
                price=Decimal("599.00"),
                currency="USD",
                condition="New",
                brand="Samsung",
                model="Galaxy S24",
                categories=("Cell Phones & Smartphones", "smartphone"),
                aspects={
                    "Brand": ("Samsung",),
                    "Storage Capacity": ("256 GB",),
                    "RAM": ("8 GB",),
                    "Connectivity": ("5G", "Bluetooth", "NFC"),
                    "Lock Status": ("Factory Unlocked",),
                },
                item_web_url="https://www.ebay.com/itm/110000000201",
                seller=SellerInfo(username="mobile_world_usa", feedback_percentage=Decimal("99.3"), feedback_score=11200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-sp-202",
                source="demo_ebay",
                title="Motorola Edge 50 Fusion 5G 256GB 12GB RAM Dual SIM Unlocked",
                price=Decimal("369.00"),
                currency="USD",
                condition="New",
                brand="Motorola",
                model="Edge 50 Fusion",
                categories=("Cell Phones & Smartphones", "smartphone"),
                aspects={
                    "Brand": ("Motorola",),
                    "Storage Capacity": ("256 GB",),
                    "RAM": ("12 GB",),
                    "Connectivity": ("5G", "Bluetooth"),
                    "Lock Status": ("Factory Unlocked",),
                },
                item_web_url="https://www.ebay.com/itm/110000000202",
                seller=SellerInfo(username="smart_wireless_deals", feedback_percentage=Decimal("98.8"), feedback_score=3400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-sp-203",
                source="demo_ebay",
                title="Apple iPhone 15 5G 256GB Unlocked Black",
                price=Decimal("749.00"),
                currency="USD",
                condition="New",
                brand="Apple",
                model="iPhone 15",
                categories=("Cell Phones & Smartphones", "smartphone"),
                aspects={
                    "Brand": ("Apple",),
                    "Storage Capacity": ("256 GB",),
                    "Connectivity": ("5G", "Bluetooth", "NFC"),
                    "Lock Status": ("Factory Unlocked",),
                },
                item_web_url="https://www.ebay.com/itm/110000000203",
                seller=SellerInfo(username="apple_certified_depot", feedback_percentage=Decimal("99.6"), feedback_score=8700),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
        ),
        "monitor": (
            Candidate(
                item_id="demo-mn-301",
                source="demo_ebay",
                title="LG UltraGear 27GP850-B 27in QHD IPS 165Hz 144Hz 1ms Gaming Monitor",
                price=Decimal("279.00"),
                currency="USD",
                condition="New",
                brand="LG",
                model="27GP850-B",
                categories=("Monitors", "monitor"),
                aspects={
                    "Brand": ("LG",),
                    "Screen Size": ("27 in",),
                    "Refresh Rate": ("165 Hz", "144 Hz"),
                    "Display Type": ("IPS LED",),
                    "Maximum Resolution": ("2560 x 1440",),
                },
                item_web_url="https://www.ebay.com/itm/110000000301",
                seller=SellerInfo(username="display_masters", feedback_percentage=Decimal("99.5"), feedback_score=5300),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-mn-302",
                source="demo_ebay",
                title="Dell UltraSharp U2723QE 27in 4K UHD IPS USB-C Hub Monitor",
                price=Decimal("469.00"),
                currency="USD",
                condition="New",
                brand="Dell",
                model="U2723QE",
                categories=("Monitors", "monitor"),
                aspects={
                    "Brand": ("Dell",),
                    "Screen Size": ("27 in",),
                    "Refresh Rate": ("60 Hz",),
                    "Display Type": ("IPS Black",),
                    "Maximum Resolution": ("3840 x 2160 (4K)",),
                },
                item_web_url="https://www.ebay.com/itm/110000000302",
                seller=SellerInfo(username="office_pro_displays", feedback_percentage=Decimal("99.2"), feedback_score=4100),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
        ),
        "fone de ouvido": (
            Candidate(
                item_id="demo-hp-401",
                source="demo_ebay",
                title="Sony WH-1000XM5 Wireless Noise Canceling ANC Bluetooth Headphones",
                price=Decimal("298.00"),
                currency="USD",
                condition="New",
                brand="Sony",
                model="WH-1000XM5",
                categories=("Headphones", "fone de ouvido"),
                aspects={
                    "Brand": ("Sony",),
                    "Connectivity": ("Bluetooth", "USB-C"),
                    "Features": ("Active Noise Cancellation", "ANC", "Built-in Microphone"),
                    "Form Factor": ("Headband",),
                },
                item_web_url="https://www.ebay.com/itm/110000000401",
                seller=SellerInfo(username="audio_avenue_official", feedback_percentage=Decimal("99.6"), feedback_score=14200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-hp-402",
                source="demo_ebay",
                title="Anker Soundcore Space Q45 Adaptive ANC Wireless Bluetooth Headphones",
                price=Decimal("119.00"),
                currency="USD",
                condition="New",
                brand="Anker",
                model="Space Q45",
                categories=("Headphones", "fone de ouvido"),
                aspects={
                    "Brand": ("Anker",),
                    "Connectivity": ("Bluetooth",),
                    "Features": ("Active Noise Cancellation", "ANC", "Multipoint"),
                    "Form Factor": ("Over-Ear",),
                },
                item_web_url="https://www.ebay.com/itm/110000000402",
                seller=SellerInfo(username="anker_outlet_us", feedback_percentage=Decimal("99.4"), feedback_score=9800),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-hp-403",
                source="demo_ebay",
                title="JBL Tune 770NC Adaptive Noise Cancelling Wireless Bluetooth Over-Ear",
                price=Decimal("99.00"),
                currency="USD",
                condition="New",
                brand="JBL",
                model="Tune 770NC",
                categories=("Headphones", "fone de ouvido"),
                aspects={
                    "Brand": ("JBL",),
                    "Connectivity": ("Bluetooth",),
                    "Features": ("Active Noise Cancellation", "ANC"),
                    "Form Factor": ("Over-Ear",),
                },
                item_web_url="https://www.ebay.com/itm/110000000403",
                seller=SellerInfo(username="sound_gear_express", feedback_percentage=Decimal("98.7"), feedback_score=3100),
                shipping=ShippingInfo(free_shipping=False, cost=Decimal("12.00"), currency="USD", estimated_max_days=7),
                details_loaded=True,
            ),
        ),
        "espresso": (
            Candidate(
                item_id="demo-es-601",
                source="demo_ebay",
                title="DeLonghi Dedica Arte EC885M Manual Espresso Machine Stainless Steel",
                price=Decimal("219.00"),
                currency="USD",
                condition="New",
                brand="DeLonghi",
                model="Dedica Arte EC885M",
                categories=("Coffee, Tea & Espresso Makers", "Espresso Machines"),
                aspects={"Material": ("Stainless Steel",), "Pressure": ("15 bar",)},
                item_web_url="https://www.ebay.com/itm/110000000601",
                seller=SellerInfo(username="kitchen_italia_us", feedback_percentage=Decimal("99.5"), feedback_score=7400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-es-602",
                source="demo_ebay",
                title="Breville Bambino BES450BSS Brushed Stainless Steel Espresso Coffee Maker",
                price=Decimal("269.00"),
                currency="USD",
                condition="New",
                brand="Breville",
                model="Bambino BES450BSS",
                categories=("Coffee, Tea & Espresso Makers", "Espresso Machines"),
                aspects={"Material": ("Stainless Steel",)},
                item_web_url="https://www.ebay.com/itm/110000000602",
                seller=SellerInfo(username="home_barista_depot", feedback_percentage=Decimal("99.3"), feedback_score=5100),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
        ),
        "keyboard": (
            Candidate(
                item_id="demo-kb-701",
                source="demo_ebay",
                title="Logitech G915 TKL Lightspeed Wireless RGB Mechanical Gaming Keyboard",
                price=Decimal("129.00"),
                currency="USD",
                condition="New",
                brand="Logitech",
                model="G915 TKL",
                categories=("Computer Keyboards, Mice & Pointers", "Keyboards & Keypads"),
                aspects={"Connectivity": ("Wireless", "Bluetooth"), "Keyboard Type": ("Mechanical",)},
                item_web_url="https://www.ebay.com/itm/110000000701",
                seller=SellerInfo(username="peripherals_direct", feedback_percentage=Decimal("99.4"), feedback_score=8900),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-kb-702",
                source="demo_ebay",
                title="Logitech MX Mechanical Mini Wireless Illuminated Performance Keyboard",
                price=Decimal("109.00"),
                currency="USD",
                condition="New",
                brand="Logitech",
                model="MX Mechanical Mini",
                categories=("Computer Keyboards, Mice & Pointers", "Keyboards & Keypads"),
                aspects={"Connectivity": ("Wireless", "Bluetooth", "USB-C"), "Keyboard Type": ("Mechanical",)},
                item_web_url="https://www.ebay.com/itm/110000000702",
                seller=SellerInfo(username="office_tech_plus", feedback_percentage=Decimal("99.1"), feedback_score=4300),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
        ),
        "camera": (
            Candidate(
                item_id="demo-cm-801",
                source="demo_ebay",
                title="Sony Alpha ZV-E10 Mirrorless 4K Vlog Digital Camera w/ 16-50mm Lens",
                price=Decimal("648.00"),
                currency="USD",
                condition="New",
                brand="Sony",
                model="ZV-E10",
                categories=("Cameras & Photo", "Digital Cameras"),
                aspects={"Maximum Resolution": ("4K",), "Type": ("Mirrorless Interchangeable Lens",)},
                item_web_url="https://www.ebay.com/itm/110000000801",
                seller=SellerInfo(username="camera_street_ny", feedback_percentage=Decimal("99.7"), feedback_score=15600),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-cm-802",
                source="demo_ebay",
                title="Canon EOS R50 Mirrorless 4K Digital Camera RF-S 18-45mm Kit Black",
                price=Decimal("629.00"),
                currency="USD",
                condition="New",
                brand="Canon",
                model="EOS R50",
                categories=("Cameras & Photo", "Digital Cameras"),
                aspects={"Maximum Resolution": ("4K",), "Type": ("Mirrorless",)},
                item_web_url="https://www.ebay.com/itm/110000000802",
                seller=SellerInfo(username="photo_pro_usa", feedback_percentage=Decimal("99.5"), feedback_score=11200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
        ),
        "book": (
            Candidate(
                item_id="demo-bk-901",
                source="demo_ebay",
                title="Clean Code: A Handbook of Agile Software Craftsmanship Robert C. Martin Book",
                price=Decimal("36.90"),
                currency="USD",
                condition="New",
                brand="Pearson",
                model="Clean Code",
                categories=("Books & Magazines", "Textbooks, Education & Reference"),
                aspects={"Format": ("Paperback",), "Topic": ("Software Engineering", "Programming")},
                item_web_url="https://www.ebay.com/itm/110000000901",
                seller=SellerInfo(username="academic_books_us", feedback_percentage=Decimal("99.6"), feedback_score=18400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-bk-902",
                source="demo_ebay",
                title="Designing Data-Intensive Applications Martin Kleppmann O'Reilly Book",
                price=Decimal("44.50"),
                currency="USD",
                condition="New",
                brand="O'Reilly",
                model="Designing Data-Intensive Applications",
                categories=("Books & Magazines", "Textbooks, Education & Reference"),
                aspects={"Format": ("Paperback",), "Topic": ("Distributed Systems", "Architecture")},
                item_web_url="https://www.ebay.com/itm/110000000902",
                seller=SellerInfo(username="tech_press_direct", feedback_percentage=Decimal("99.4"), feedback_score=9300),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-bk-903",
                source="demo_ebay",
                title="The Pragmatic Programmer 20th Anniversary Edition Hardcover Book",
                price=Decimal("41.00"),
                currency="USD",
                condition="New",
                brand="Addison-Wesley",
                model="The Pragmatic Programmer",
                categories=("Books & Magazines", "Textbooks, Education & Reference"),
                aspects={"Format": ("Hardcover",), "Topic": ("Software Development",)},
                item_web_url="https://www.ebay.com/itm/110000000903",
                seller=SellerInfo(username="campus_bookstore_ny", feedback_percentage=Decimal("99.1"), feedback_score=6200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=7),
                details_loaded=True,
            ),
        ),
        "running_shoes": (
            Candidate(
                item_id="demo-sp-911",
                source="demo_ebay",
                title="ASICS Novablast 4 Men's Road Running Shoes Breathable Cushioning",
                price=Decimal("124.00"),
                currency="USD",
                condition="New",
                brand="ASICS",
                model="Novablast 4",
                categories=("Sporting Goods", "Athletic Shoes", "Running Shoes"),
                aspects={"Brand": ("ASICS",), "Performance/Activity": ("Running & Jogging",)},
                item_web_url="https://www.ebay.com/itm/110000000911",
                seller=SellerInfo(username="runners_pro_outlet", feedback_percentage=Decimal("99.5"), feedback_score=10800),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-sp-912",
                source="demo_ebay",
                title="Nike Air Zoom Pegasus 41 Road Running Shoes Cushioning Black/White",
                price=Decimal("118.00"),
                currency="USD",
                condition="New",
                brand="Nike",
                model="Pegasus 41",
                categories=("Sporting Goods", "Athletic Shoes", "Running Shoes"),
                aspects={"Brand": ("Nike",), "Performance/Activity": ("Running & Jogging",)},
                item_web_url="https://www.ebay.com/itm/110000000912",
                seller=SellerInfo(username="athletic_vault_us", feedback_percentage=Decimal("99.2"), feedback_score=7600),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
        ),
        "jacket": (
            Candidate(
                item_id="demo-md-921",
                source="demo_ebay",
                title="Columbia Watertight II Waterproof Breathable Hooded Rain Jacket",
                price=Decimal("69.00"),
                currency="USD",
                condition="New",
                brand="Columbia",
                model="Watertight II",
                categories=("Clothing, Shoes & Accessories", "Coats, Jackets & Vests"),
                aspects={"Brand": ("Columbia",), "Features": ("Waterproof", "Packable", "Breathable")},
                item_web_url="https://www.ebay.com/itm/110000000921",
                seller=SellerInfo(username="outdoor_apparel_co", feedback_percentage=Decimal("99.6"), feedback_score=13400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-md-922",
                source="demo_ebay",
                title="The North Face Venture 2 DryVent Waterproof Windbreaker Jacket",
                price=Decimal("98.00"),
                currency="USD",
                condition="New",
                brand="The North Face",
                model="Venture 2",
                categories=("Clothing, Shoes & Accessories", "Coats, Jackets & Vests"),
                aspects={"Features": ("Waterproof", "Windproof")},
                item_web_url="https://www.ebay.com/itm/110000000922",
                seller=SellerInfo(username="summit_gear_direct", feedback_percentage=Decimal("99.3"), feedback_score=8200),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
        ),
        "console": (
            Candidate(
                item_id="demo-gm-931",
                source="demo_ebay",
                title="Nintendo Switch OLED Model 64GB White Portable Video Game Console",
                price=Decimal("319.00"),
                currency="USD",
                condition="New",
                brand="Nintendo",
                model="Switch OLED",
                categories=("Video Games & Consoles", "Video Game Consoles"),
                aspects={"Brand": ("Nintendo",), "Storage Capacity": ("64 GB",), "Features": ("OLED", "Portable")},
                item_web_url="https://www.ebay.com/itm/110000000931",
                seller=SellerInfo(username="gaming_central_usa", feedback_percentage=Decimal("99.7"), feedback_score=19500),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-gm-932",
                source="demo_ebay",
                title="Valve Steam Deck OLED 512GB Handheld Portable Gaming Console",
                price=Decimal("549.00"),
                currency="USD",
                condition="New",
                brand="Valve",
                model="Steam Deck OLED",
                categories=("Video Games & Consoles", "Video Game Consoles"),
                aspects={"Brand": ("Valve",), "Storage Capacity": ("512 GB",), "Features": ("OLED", "Portable")},
                item_web_url="https://www.ebay.com/itm/110000000932",
                seller=SellerInfo(username="pc_handheld_depot", feedback_percentage=Decimal("99.4"), feedback_score=6400),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
        ),
        "gta6": (
            Candidate(
                item_id="demo-gta-941",
                source="demo_ebay",
                title="Grand Theft Auto VI (GTA 6) Standard Edition PS5 Physical Disc — Sealed",
                price=Decimal("69.99"),
                currency="USD",
                condition="New",
                brand="Rockstar Games",
                model="Grand Theft Auto VI",
                categories=("Video Games & Consoles", "Video Games"),
                aspects={"Platform": ("Sony PlayStation 5",), "Publisher": ("Rockstar Games",), "Format": ("Physical Disc",)},
                item_web_url="https://www.ebay.com/itm/110000000941",
                seller=SellerInfo(username="vice_city_games_us", feedback_percentage=Decimal("99.8"), feedback_score=24600),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-gta-942",
                source="demo_ebay",
                title="Grand Theft Auto VI GTA 6 PS5 Standard Edition Physical Game New",
                price=Decimal("74.99"),
                currency="USD",
                condition="New",
                brand="Rockstar Games",
                model="Grand Theft Auto VI",
                categories=("Video Games & Consoles", "Video Games"),
                aspects={"Platform": ("Sony PlayStation 5",), "Publisher": ("Rockstar Games",)},
                item_web_url="https://www.ebay.com/itm/110000000942",
                seller=SellerInfo(username="leonida_arcade_shop", feedback_percentage=Decimal("99.2"), feedback_score=8100),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-gta-943",
                source="demo_ebay",
                title="Grand Theft Auto VI (GTA 6) Vice City Deluxe Steelbook Edition PS5",
                price=Decimal("89.99"),
                currency="USD",
                condition="New",
                brand="Rockstar Games",
                model="Grand Theft Auto VI Deluxe",
                categories=("Video Games & Consoles", "Video Games"),
                aspects={
                    "Platform": ("Sony PlayStation 5",),
                    "Publisher": ("Rockstar Games",),
                    "Features": ("SteelBook", "Leonida Map Poster"),
                },
                item_web_url="https://www.ebay.com/itm/110000000943",
                seller=SellerInfo(username="rockstar_collectors_hub", feedback_percentage=Decimal("99.6"), feedback_score=14900),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                details_loaded=True,
            ),
            Candidate(
                item_id="demo-gta-944",
                source="demo_ebay",
                title="Grand Theft Auto VI (GTA 6) Lucia & Jason Collector's Box Edition PS5",
                price=Decimal("229.00"),
                currency="USD",
                condition="New",
                brand="Rockstar Games",
                model="Grand Theft Auto VI Collector's Edition",
                categories=("Video Games & Consoles", "Video Games"),
                aspects={"Platform": ("Sony PlayStation 5",), "Features": ("Collector's Box",)},
                item_web_url="https://www.ebay.com/itm/110000000944",
                seller=SellerInfo(username="rare_editions_ny", feedback_percentage=Decimal("99.4"), feedback_score=5300),
                shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                details_loaded=True,
            ),
        ),
    }


class DemoSearchBackend:
    """Backend sintético em memória compatível com SearchBackend (zero rede/disco)."""

    def __init__(self) -> None:
        self._catalog = _demo_catalog()

    def search(
        self,
        query: SearchQuery,
        *,
        budget: RequestCallBudget | None = None,
        request_id: str | None = None,
    ) -> SearchResponse:
        if budget is not None:
            budget.search_calls_used += 1

        q_lower = query.query_text.casefold()
        if any(k in q_lower for k in ("headphone", "earbud", "wh-1000", "soundcore", "jbl", "fone")):
            candidates = self._catalog["fone de ouvido"]
        elif any(k in q_lower for k in ("monitor", "display", "ultragear", "ultrasharp")):
            candidates = self._catalog["monitor"]
        elif any(k in q_lower for k in ("smartphone", "cell phone", "iphone", "galaxy", "motorola")):
            candidates = self._catalog["smartphone"]
        elif any(k in q_lower for k in ("laptop", "notebook", "ideapad", "inspiron", "zenbook", "thinkpad")):
            candidates = self._catalog["notebook"]
        elif any(k in q_lower for k in ("espresso", "coffee", "cafeteira", "delonghi", "breville")):
            candidates = self._catalog["espresso"]
        elif any(k in q_lower for k in ("keyboard", "teclado", "keychron", "g915")):
            candidates = self._catalog["keyboard"]
        elif any(k in q_lower for k in ("camera", "mirrorless", "zv-e10", "eos")):
            candidates = self._catalog["camera"]
        elif any(k in q_lower for k in ("book", "books", "livro", "clean code", "pragmatic")):
            candidates = self._catalog["book"]
        elif any(k in q_lower for k in ("running shoes", "sneaker", "tenis", "pegasus", "novablast")):
            candidates = self._catalog["running_shoes"]
        elif any(k in q_lower for k in ("jacket", "coat", "jaqueta", "columbia", "waterproof")):
            candidates = self._catalog["jacket"]
        elif any(k in q_lower for k in ("gta 6", "gta vi", "grand theft auto")):
            candidates = self._catalog["gta6"]
        elif any(k in q_lower for k in ("console", "nintendo", "switch", "steam deck", "videogame")):
            candidates = self._catalog["console"]
        else:
            label = query.query_text.strip().title() or "Product"
            candidates = (
                Candidate(
                    item_id="demo-open-501",
                    source="demo_ebay",
                    title=f"{label} Essential Edition",
                    price=Decimal("24.90"),
                    currency="USD",
                    condition="New",
                    categories=(label,),
                    item_web_url="https://www.ebay.com/itm/110000000501",
                    seller=SellerInfo(username="everyday_deals_us", feedback_percentage=Decimal("99.1"), feedback_score=4100),
                    shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=6),
                    details_loaded=True,
                ),
                Candidate(
                    item_id="demo-open-502",
                    source="demo_ebay",
                    title=f"{label} Plus — Complete Kit",
                    price=Decimal("52.00"),
                    currency="USD",
                    condition="New",
                    categories=(label,),
                    item_web_url="https://www.ebay.com/itm/110000000502",
                    seller=SellerInfo(username="prime_deals_hub", feedback_percentage=Decimal("99.3"), feedback_score=5800),
                    shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=5),
                    details_loaded=True,
                ),
                Candidate(
                    item_id="demo-open-503",
                    source="demo_ebay",
                    title=f"{label} Pro Series — Factory Sealed",
                    price=Decimal("119.00"),
                    currency="USD",
                    condition="New",
                    categories=(label,),
                    item_web_url="https://www.ebay.com/itm/110000000503",
                    seller=SellerInfo(username="global_store_us", feedback_percentage=Decimal("99.6"), feedback_score=9200),
                    shipping=ShippingInfo(free_shipping=True, cost=Decimal("0.00"), currency="USD", estimated_max_days=4),
                    details_loaded=True,
                ),
            )
        return SearchResponse(
            candidates=candidates[: query.limit],
            total_estimated=len(candidates),
            limit=query.limit,
            offset=0,
            calls_used=1,
        )

    def get_item_details(
        self,
        item_id: str,
        *,
        marketplace_id: str | None = None,
        budget: RequestCallBudget | None = None,
        request_id: str | None = None,
    ) -> Candidate | None:
        if budget is not None:
            budget.get_item_calls_used += 1
        for group in self._catalog.values():
            for cand in group:
                if cand.item_id == item_id:
                    return cand
        return None


def build_demo_orchestrator(
    *,
    usd_brl_rate: Decimal = Decimal("5.50"),
    rate_updated_at: str = "demo",
) -> tuple[SearchOrchestrator, CurrencyConverter]:
    """Constrói um SearchOrchestrator completo usando dados sintéticos em memória."""
    converter = CurrencyConverter(
        FixedEnvExchangeRateProvider(
            rate=usd_brl_rate,
            updated_at=rate_updated_at,
            source="demo_fixed_rate",
        )
    )
    registry = load_default_registry()
    query_builder = QueryBuilder(currency_converter=converter)
    backend = DemoSearchBackend()
    embedding_service = EmbeddingService(DeterministicStubEmbeddingProvider())
    deps = OrchestrationDependencies(
        extractor=DemoIntentExtractor(),
        query_builder=query_builder,
        search_backend=backend,
        semantic_processor=SemanticSearchProcessor(embedding_service),
        validation_pipeline=ValidationPipeline(
            registry=registry,
            currency_converter=converter,
            search_backend=backend,
            query_builder=query_builder,
        ),
        ranking_pipeline=RankingPipeline(converter=converter, profile_registry=registry),
        quota_guard=QuotaGuard(),
    )
    return SearchOrchestrator(deps), converter
