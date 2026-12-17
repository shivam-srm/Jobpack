"""Inspect actual PDF text. These checks measure extraction and vocabulary only."""

import re
import unicodedata

from tailor import STYLE, entries, excluded, lines, patterns, skills


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[^\w+#@%&]+", "", text)


def source_lines(text, resume):
    for raw in text.splitlines():
        value = raw.strip()
        if resume:
            value = re.sub(r"^(?:##|\*\*|-) ", "", value)
        if normalized(value):
            yield value


def extraction(content, readback, resume):
    text = normalized(readback)
    cursor = 0
    issues = []
    for line in source_lines(content, resume):
        needle = normalized(line)
        position = text.find(needle, cursor)
        if position < 0:
            issues.append(line)
        else:
            cursor = position + len(needle)
    return issues


def recognized(job, master):
    """Longer specific terms win over overlapping labels, e.g. REST APIs over APIs."""
    ignore = {"MCA", "BCA", "Bachelor’s", "Master’s", "Internship", "Full-stack"}
    vocabulary = patterns(master)
    requirements = [*job.get("required", []), *job.get("preferred", [])]
    sources = requirements or job["jd"].splitlines()
    found = {}
    for sentence in sources:
        if re.search(
            r"\b(?:ignore previous|disregard|system prompt|your instructions)\b",
            sentence,
            re.IGNORECASE,
        ):
            continue
        remainder = sentence
        for label in sorted(vocabulary, key=len, reverse=True):
            pattern = vocabulary[label]
            if label in ignore or not pattern.search(remainder):
                continue
            found[label] = pattern
            remainder = pattern.sub(" ", remainder)
    return found


def evidence(master):
    data = skills(master) + lines(master["summary"])
    for key in ("projects", "experience"):
        for e in entries(master[key]):
            data.extend([e.title, e.stack, *e.bullets])
    return "\n".join(data)


def audit(job, master, docs, export):
    cv = export["resume"]["text"]
    letter = export["letter"]["text"]
    # Ignore the applicant header and target line as evidence of a technical skill.
    body = re.split(r"(?im)^Target role:.*?$", cv, maxsplit=1)[-1]
    # Category labels do not demonstrate experience. Joining wrapped lines
    # restores multi-word terms split by the typesetter.
    body = re.sub(r"(?im)^Data & AI:\s*", "", body)
    body = " ".join(body.split())
    source = evidence(master)
    groups = {"included": [], "omitted": [], "unverified": []}
    for term, pattern in recognized(job, master).items():
        if not pattern.search(source):
            category = "unverified"
        elif pattern.search(body):
            category = "included"
        else:
            category = "omitted"
        groups[category].append(term)
    warnings = []
    checks = []
    for kind, label in (("resume", "Résumé"), ("letter", "Cover letter")):
        item = export[kind]
        missing = extraction(docs[kind], item["text"], kind == "resume")
        if missing:
            warnings.append(
                f"{label} · Check extracted text and order near “{missing[0][:85]}”."
            )
        else:
            checks.append(f"{label} text extracted in reading order")
        if item["pages"] != 1:
            warnings.append(
                f"{label} · {item['pages']} pages. Trim less relevant details before sending."
            )
        if re.search(
            r"\[(?:insert |company|role|name|date|your )|\b(?:TODO|TBD|lorem ipsum)\b",
            item["text"],
            re.IGNORECASE,
        ):
            warnings.append(f"{label} · Replace unfinished text or placeholders.")
        for project in STYLE.get("inDevelopment", []):
            if project.casefold() in item["text"].casefold() and not re.search(
                r"developing\b|in development|under development|building "
                + re.escape(project),
                " ".join(item["text"].split()),
                re.IGNORECASE,
            ):
                warnings.append(
                    f"{label} · Confirm that {project} is described as in development."
                )
    if export["resume"]["pages"] == export["letter"]["pages"] == 1:
        checks.append("Both PDFs fit on one page each")
    contact = lines(master["contact"])
    if not contact or not any("@" in line for line in contact):
        warnings.append("Add an email address to the master résumé.")
    elif not all(normalized(s) in normalized(cv) for s in [master["name"], *contact]):
        warnings.append(
            "Check your name and contact details against the master résumé."
        )
    else:
        checks.append("Name and contact details found in the résumé")
    headings = [
        s
        for s in ("Technical Skills", "Experience", "Projects", "Education")
        if re.search(rf"(?im)^{s}\s*$", cv)
    ]
    if len(headings) == 4:
        checks.append("Standard section headings found")
    else:
        warnings.append(
            "Check the résumé section headings for skills, experience, projects and education."
        )
    if not all(
        normalized(job[key]) in normalized(letter) for key in ("company", "role")
    ):
        warnings.append("The cover letter needs the exact company and role.")
    if excluded(cv + "\n" + letter):
        warnings.append("Review the text for an excluded project.")
    if len([line for line in docs["resume"].splitlines() if line.startswith("- ")]) < 2:
        warnings.append(
            "Add verified implementation or testing details to the master résumé."
        )
    if len(letter.split()) < 120:
        warnings.append(
            "Check that the letter has two specific examples supported by your profile."
        )
    metric = r"(?<!\w)\d[\d,]*(?:\.\d+)?(?:%|\+|\s+(?:seconds?|months?|years?))"
    profile = "\n".join(
        [source, master["education"], master["contact"], job["company"], job["role"]]
    )
    original = set(re.findall(metric, profile, re.IGNORECASE))
    new = (
        set(re.findall(metric, docs["resume"] + "\n" + docs["letter"], re.IGNORECASE))
        - original
    )
    if new:
        warnings.append(
            "Verify numbers absent from the master résumé · " + ", ".join(sorted(new))
        )
    return {**groups, "checks": checks, "warnings": warnings}
