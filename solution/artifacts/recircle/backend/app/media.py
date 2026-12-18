"""Synthetic media: flat SVG product illustrations and evidence photos with a finding marker.
Evidence file names: syn-<SKU>-<variant>.svg (e.g. syn-APP-JKT-0101-zipper.svg)."""
import hashlib

CAT_BG = {"apparel": "#EEF2F7", "small_electronics": "#EDF1F4", "homeware": "#F3F0EA", "personal_care": "#F2EEF3"}
PALETTE = ["#2F4B6E", "#5B7C99", "#8A6E4B", "#3E6B5A", "#7A4E5D", "#4A4E69", "#9C6644", "#33658A", "#6D597A", "#55828B"]

SHAPES = {
    "top": '<path d="M150 70 L190 55 Q200 75 210 55 L250 70 L290 110 L265 135 L250 122 L250 250 L150 250 L150 122 L135 135 L110 110 Z" fill="{c}"/>',
    "jacket": '<path d="M150 65 L185 52 L200 80 L215 52 L250 65 L295 120 L270 140 L255 125 L255 255 L145 255 L145 125 L130 140 L105 120 Z" fill="{c}"/><rect x="198" y="80" width="4" height="175" fill="#D9DDE3"/><rect x="194" y="160" width="12" height="18" rx="3" fill="#C9CED6"/>',
    "jeans": '<path d="M155 55 L245 55 L255 250 L212 250 L200 120 L188 250 L145 250 Z" fill="{c}"/><rect x="155" y="55" width="90" height="12" fill="#00000022"/>',
    "dress": '<path d="M175 55 L225 55 L232 110 L270 250 L130 250 L168 110 Z" fill="{c}"/>',
    "saree": '<path d="M120 70 L280 70 L280 240 L120 240 Z" fill="{c}"/><path d="M120 200 L280 200 L280 240 L120 240 Z" fill="#00000026"/>',
    "swim": '<path d="M165 60 L180 60 L190 110 L210 110 L220 60 L235 60 L245 150 Q240 200 215 230 L185 230 Q160 200 155 150 Z" fill="{c}"/>',
    "earbuds": '<rect x="135" y="120" width="130" height="90" rx="40" fill="#F7F8FA" stroke="{c}" stroke-width="6"/><circle cx="175" cy="165" r="18" fill="{c}"/><circle cx="225" cy="165" r="18" fill="{c}"/>',
    "block": '<rect x="130" y="80" width="140" height="170" rx="18" fill="{c}"/><rect x="150" y="100" width="100" height="10" rx="5" fill="#FFFFFF55"/>',
    "watch": '<rect x="180" y="50" width="40" height="200" rx="10" fill="{c}"/><rect x="160" y="105" width="80" height="90" rx="20" fill="#1F2933"/><rect x="170" y="115" width="60" height="70" rx="12" fill="#3E4C59"/>',
    "speaker": '<rect x="125" y="90" width="150" height="150" rx="28" fill="{c}"/><circle cx="200" cy="165" r="45" fill="#00000033"/><circle cx="200" cy="165" r="18" fill="#00000044"/>',
    "headphones": '<path d="M130 180 Q130 70 200 70 Q270 70 270 180" fill="none" stroke="{c}" stroke-width="14"/><rect x="115" y="165" width="40" height="70" rx="16" fill="{c}"/><rect x="245" y="165" width="40" height="70" rx="16" fill="{c}"/>',
    "wand": '<rect x="180" y="50" width="40" height="210" rx="18" fill="{c}"/><rect x="186" y="60" width="28" height="22" rx="6" fill="#FFFFFF55"/>',
    "glass": '<path d="M150 80 L250 80 L238 245 L162 245 Z" fill="#DCE8EE" stroke="{c}" stroke-width="5"/>',
    "pan": '<circle cx="180" cy="165" r="70" fill="{c}"/><circle cx="180" cy="165" r="55" fill="#00000022"/><rect x="245" y="155" width="90" height="20" rx="10" fill="#3A3A3A"/>',
    "textile": '<rect x="115" y="110" width="170" height="120" rx="10" fill="{c}"/><rect x="115" y="110" width="170" height="30" rx="10" fill="#FFFFFF40"/>',
    "lamp": '<path d="M150 70 L250 70 L275 140 L125 140 Z" fill="{c}"/><rect x="195" y="140" width="10" height="90" fill="#8A8F98"/><rect x="160" y="230" width="80" height="16" rx="6" fill="#5F6672"/>',
    "kettle": '<path d="M140 110 L260 110 L270 245 L130 245 Z" fill="{c}"/><path d="M260 135 Q305 150 270 215" fill="none" stroke="{c}" stroke-width="12"/><rect x="170" y="95" width="60" height="18" rx="6" fill="#3A3A3A"/>',
    "bottle": '<rect x="185" y="55" width="30" height="35" rx="4" fill="#3A3A3A"/><rect x="150" y="88" width="100" height="160" rx="22" fill="{c}"/><rect x="165" y="140" width="70" height="50" rx="6" fill="#FFFFFFAA"/>',
    "tube": '<rect x="185" y="60" width="30" height="80" rx="8" fill="{c}"/><rect x="175" y="140" width="50" height="110" rx="8" fill="#2B2D33"/>',
}

SUB_SHAPE = {
    "jacket": "jacket", "jeans": "jeans", "kurta": "dress", "dress": "dress", "tshirt": "top", "saree": "saree",
    "swimwear": "swim", "innerwear": "swim", "earbuds": "earbuds", "power_bank": "block", "charger": "block",
    "camera": "block", "keyboard": "textile", "mouse": "block", "smartwatch": "watch", "speaker": "speaker",
    "headphones": "headphones", "trimmer": "wand", "hair_dryer": "wand", "glassware": "glass", "cookware": "pan",
    "dinnerware": "pan", "bedsheet": "textile", "cushion": "textile", "storage": "textile", "lamp": "lamp",
    "kettle": "kettle", "lipstick": "tube", "toothbrush_heads": "wand",
}

VARIANTS = {  # variant: (marker x, y, ok?, chip label)
    "front": (None, None, True, None), "tag": (230, 95, True, "Tags attached"), "zipper": (200, 175, False, "Zipper pull broken"),
    "liner": (200, 180, False, "Hygiene liner removed"), "stain": (175, 190, False, "Stain"), "wear": (215, 225, False, "Wear on hem"),
    "seal": (200, 72, False, "Seal broken"), "box": (200, 160, True, "Box opened, contents present"), "missing": (200, 105, False, "Component missing"),
    "damage": (210, 150, False, "Damage"), "odour": (200, 140, False, "Perfume odour noted"),
}


def _colour(key: str) -> str:
    return PALETTE[int(hashlib.md5(key.encode()).hexdigest(), 16) % len(PALETTE)]


def product_svg(product: dict) -> str:
    shape = SHAPES[SUB_SHAPE.get(product["subcategory"], "bottle")].format(c=_colour(product["sku"]))
    bg = CAT_BG.get(product["category"], "#F1F3F5")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" width="400" height="300">'
            f'<rect width="400" height="300" fill="{bg}"/><ellipse cx="200" cy="262" rx="110" ry="10" fill="#00000012"/>{shape}</svg>')


def evidence_svg(product: dict, variant: str) -> str:
    x, y, ok, label = VARIANTS.get(variant, VARIANTS["front"])
    shape = SHAPES[SUB_SHAPE.get(product["subcategory"], "bottle")].format(c=_colour(product["sku"]))
    overlay = ""
    if x is not None:
        colour = "#2E7D5B" if ok else "#C2410C"
        overlay = (f'<circle cx="{x}" cy="{y}" r="26" fill="none" stroke="{colour}" stroke-width="4"/>'
                   f'<rect x="16" y="16" width="{len(label) * 7.4 + 24:.0f}" height="28" rx="14" fill="{colour}"/>'
                   f'<text x="28" y="35" font-family="Inter, Arial, sans-serif" font-size="13" fill="#FFFFFF">{label}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" width="400" height="300">'
            f'<rect width="400" height="300" fill="#E4E2DD"/><rect x="0" y="235" width="400" height="65" fill="#D5D2CB"/>'
            f'{shape}{overlay}</svg>')


def parse_evidence_name(name: str):
    if not (name.startswith("syn-") and name.endswith(".svg")):
        return None, None
    parts = name[4:-4].split("-")
    if len(parts) < 4:
        return None, None
    return "-".join(parts[:3]), "-".join(parts[3:])
