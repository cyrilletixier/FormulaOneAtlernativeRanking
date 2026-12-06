"""Mini-parseur YAML (sous-ensemble suffisant pour f1db): listes de dicts,
dicts imbriques, listes imbriquees, chaines entre guillemets, scalaires.
Zero dependance (pas besoin de pyyaml).
"""
from __future__ import annotations


def _scalar(v: str):
    v = v.strip()
    if v in ("", "~") or v.lower() == "null":
        return None
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    if v.lower() == "true":
        return True
    if v.lower() == "false":
        return False
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def load(text: str):
    import re
    # le connecteur GitHub peut préfixer le contenu d'une ligne "successfully downloaded ... (SHA: ...)"
    text = re.sub(r"successfully downloaded text file \(SHA: [0-9a-f]+\)", "", text)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[0].startswith("successfully downloaded"):
        lines = lines[1:]
    lines = [l for l in lines if l.strip() != "" and not l.strip().startswith("#")]
    if not lines:
        return None
    val, _ = _parse_any(lines, 0, _indent(lines[0]))
    return val


def _parse_any(lines, i, ind):
    if lines[i].lstrip().startswith("-"):
        return _parse_list(lines, i, ind)
    return _parse_dict(lines, i, ind)


def _parse_dict(lines, i, ind):
    d = {}
    while i < len(lines):
        line = lines[i]
        if _indent(line) != ind or line.lstrip().startswith("-"):
            break
        key, _, val = line.lstrip().partition(":")
        key = key.strip()
        if val.strip() != "":
            d[key] = _scalar(val)
            i += 1
        else:
            i += 1
            if i < len(lines) and _indent(lines[i]) > ind:
                d[key], i = _parse_any(lines, i, _indent(lines[i]))
            else:
                d[key] = None
    return d, i


def _parse_list(lines, i, ind):
    lst = []
    while i < len(lines):
        line = lines[i]
        if _indent(line) != ind or not line.lstrip().startswith("-"):
            break
        rest = line.lstrip()[1:].lstrip()  # contenu apres '-'
        if rest == "":
            i += 1
            if i < len(lines) and _indent(lines[i]) > ind:
                val, i = _parse_any(lines, i, _indent(lines[i]))
            else:
                val = None
        elif ":" in rest:
            # item-dict en ligne: on remplace "- " par deux espaces et on parse
            # le dict a cette indentation
            lines[i] = " " * (ind + 2) + rest
            val, i = _parse_dict(lines, i, ind + 2)
        else:
            val = _scalar(rest)
            i += 1
        lst.append(val)
    return lst, i
