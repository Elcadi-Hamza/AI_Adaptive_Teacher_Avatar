import re


def strip_outer_group(text):

    while text.startswith("{") and text.endswith("}"):

        depth = 0

        for index, char in enumerate(text):

            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1

            if depth == 0:
                break

        if depth != 0 or index != len(text) - 1:
            break

        text = text[1:-1]

    return text


def normalize_latex(text):

    text = re.sub(
        r"\\(?:left|right|quad|qquad|enspace|thinspace)\b",
        "",
        text
    )

    text = re.sub(r"\\[,;:! ]", "", text)
    text = re.sub(r"\s+", "", text)

    text = re.sub(
        r"\\underline(\{+)(\}+)",
        lambda m: "" if len(m.group(1)) == len(m.group(2))
        else m.group(0),
        text
    )

    text = re.sub(r"\^\{([0-9])\}", r"^\1", text)

    text = strip_outer_group(text)

    if "=" in text:

        left, right = text.split("=", 1)

        text = (
            strip_outer_group(left)
            + "="
            + strip_outer_group(right)
        )

    # Same extended normalization used in our rescored benchmark
    text = re.sub(
        r"(^|=)\{(\\frac\{[^{}]+\}\{[^{}]+\})\}(?=[+\-=]|$)",
        r"\1\2",
        text
    )

        # Remove redundant grouping around simple square roots.
    text = re.sub(
        r"(^|=|\+|-)\{(\\sqrt\{[^{}]+\})\}(?=[+\-=]|$)",
        r"\1\2",
        text
    )

    return text


def edit_distance(reference, prediction):

    previous = list(range(len(prediction) + 1))

    for i, ref_char in enumerate(reference, 1):

        current = [i]

        for j, pred_char in enumerate(prediction, 1):

            current.append(min(
                current[j - 1] + 1,
                previous[j] + 1,
                previous[j - 1] + (ref_char != pred_char)
            ))

        previous = current

    return previous[-1]