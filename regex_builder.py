import re

def synthesize_regex(example):
    '''
    Synthesize a regular expression pattern from the given example string.
    The pattern will match sequences of digits, letters, and non-word characters.

    Example:
        pattern = synthesize_regex("ID-4457-XYZ")
        print(pattern)
    '''
    if not isinstance(example, str):
        raise TypeError("example must be a string")

    tokens = re.findall(r"\d+|[A-Za-z]+|\W", example)
    parts = []
    for t in tokens:
        if t.isdigit():
            parts.append(r"\d+")
        elif t.isalpha():
            parts.append(r"[A-Za-z]+")
        else:
            parts.append(re.escape(t))
    return "".join(parts)




def regex_from_examples(examples):
    '''
    Synthesize a regular expression pattern that matches all the given example strings.

    Example:
        pattern = regex_from_examples(["A12X", "B34Y", "C99Z"])
        print(pattern)
    '''
    if not examples:
        raise ValueError("examples must be a non-empty sequence")

    if any(not isinstance(example, str) for example in examples):
        raise TypeError("all examples must be strings")

    base = examples[0]
    pattern = []

    for i, ch in enumerate(base):
        column = {ex[i] for ex in examples if i < len(ex)}
        if len(column) == 1:
            pattern.append(re.escape(ch))
        else:
            # Mixed characters → generalize
            if all(c.isdigit() for c in column):
                pattern.append(r"\d")
            elif all(c.isalpha() for c in column):
                pattern.append(r"[A-Za-z]")
            else:
                pattern.append(r".")
    return "".join(pattern)


