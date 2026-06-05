from __future__ import annotations


def strip_comments_and_strings(text: str) -> str:
    result: list[str] = []
    index = 0
    length = len(text)
    while index < length:
        current = text[index]
        next_char = text[index + 1] if index + 1 < length else ""

        if current == "/" and next_char == "/":
            result.extend("  ")
            index += 2
            while index < length and text[index] != "\n":
                result.append(" ")
                index += 1
            continue

        if current == "/" and next_char == "*":
            result.extend("  ")
            index += 2
            while index < length - 1 and not (text[index] == "*" and text[index + 1] == "/"):
                result.append("\n" if text[index] == "\n" else " ")
                index += 1
            if index < length - 1:
                result.extend("  ")
                index += 2
            continue

        if current == '"':
            result.append(" ")
            index += 1
            while index < length:
                if text[index] == "\\":
                    result.append(" ")
                    if index + 1 < length:
                        result.append(" ")
                    index += 2
                    continue
                if text[index] == '"':
                    result.append(" ")
                    index += 1
                    break
                result.append("\n" if text[index] == "\n" else " ")
                index += 1
            continue

        result.append(current)
        index += 1
    return "".join(result)
