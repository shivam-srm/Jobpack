"""Public, read-only job pages. Never run scripts, follow application links or send a résumé."""

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from datetime import UTC, date, datetime
from urllib.parse import quote, urljoin, urlsplit

from lxml import etree, html

LIMIT = 3_000_000


def destination(url):
    parsed = urlsplit(url)
    host = parsed.hostname
    if (
        parsed.scheme != "https"
        or not host
        or parsed.port not in (443, None)
        or parsed.username is not None
        or "\\" in url
        or "%" in host
        or re.search(r"[\x00-\x20\x7f]", url)
    ):
        raise ValueError("Use a public HTTPS job URL without credentials on port 443.")
    host = host.encode("idna").decode("ascii").rstrip(".")
    if host.split(".")[-1] in (
        "localhost",
        "local",
        "internal",
        "lan",
        "home",
        "onion",
    ):
        raise ValueError("Private network addresses are blocked.")
    records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    for record in records:
        ip = ipaddress.ip_address(record[4][0])
        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_unspecified
            or getattr(ip, "ipv4_mapped", None)
            or (
                ip.version == 6
                and (
                    ip.sixtofour
                    or ip.teredo
                    or ip in ipaddress.ip_network("64:ff9b::/96")
                )
            )
        ):
            raise ValueError("Private or reserved network addresses are blocked.")
    target = quote(parsed.path or "/", safe="/%:@-._~!$&'()*+,;=")
    if parsed.query:
        target += "?" + quote(parsed.query, safe="/?%:@-._~!$&'()*+,;=")
    return host, records[0][4][0], target


def request_page(host, address, target, timeout):
    # Connect to the validated numeric address, preserving the hostname for TLS and Host.
    conn = http.client.HTTPSConnection(
        host, timeout=timeout, context=ssl.create_default_context()
    )
    conn._create_connection = lambda *a, **kw: socket.create_connection(
        (address, 443), timeout
    )
    try:
        conn.request(
            "GET",
            target,
            headers={
                "User-Agent": "JobPack/1.0",
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        response = conn.getresponse()
        if response.status in (301, 302, 303, 307, 308) and response.getheader(
            "Location"
        ):
            return response.getheader("Location"), None
        if response.status != 200:
            raise ValueError(
                f"The site returned HTTP {response.status}. Its posting could not be read."
            )
        if response.headers.get_content_type() not in (
            "text/html",
            "application/xhtml+xml",
        ):
            raise ValueError("This URL does not return a job page.")
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("The page exceeds the 3 MB safety limit.")
        return None, data.decode(
            response.headers.get_content_charset() or "utf-8", errors="replace"
        )
    finally:
        conn.close()


def fetch(url):
    end = time.monotonic() + 18
    for _ in range(5):
        params = destination(url)
        remaining = end - time.monotonic()
        if remaining <= 0:
            raise ValueError("The site took too long to respond.")
        redirect, markup = request_page(*params, min(8, remaining))
        if not redirect:
            return parse_page(markup)
        url = urljoin(url, redirect)
    raise ValueError("Too many redirects. Check that this is an individual posting.")


def clean(s):
    return " ".join(s.split()) if isinstance(s, str) else ""


def visible(node):
    for sub in node.xpath(
        ".//script|.//style|.//noscript|.//svg|.//nav|.//footer|.//form|.//template|.//*[@hidden]"
    ):
        sub.drop_tree()
    for sub in node.iter(
        "p", "li", "div", "section", "br", "h1", "h2", "h3", "h4", "h5", "tr"
    ):
        sub.text = "\n" + (sub.text or "")
        sub.tail = "\n" + (sub.tail or "")
    return "\n".join(filter(None, map(clean, node.text_content().splitlines())))


def as_list(value):
    return value if isinstance(value, list) else [value]


def postings(data):
    for item in as_list(data):
        if isinstance(item, dict):
            if "JobPosting" in as_list(item.get("@type")):
                yield item
            for key in ("@graph", "mainEntity", "itemListElement", "item"):
                if key in item:
                    yield from postings(item[key])


def location_of(place):
    if not isinstance(place, dict):
        return clean(place)
    addr = place.get("address", place)
    if isinstance(addr, str):
        return clean(addr)
    fields = []
    if isinstance(addr, dict):
        for k in ("addressLocality", "addressRegion", "addressCountry"):
            value = addr.get(k)
            fields.append(
                clean(value.get("name") if isinstance(value, dict) else value)
            )
    return ", ".join(filter(None, fields)) or clean(place.get("name"))


CLOSED = re.compile(
    r"\b(?:(?:this |the )?(?:job|posting|position|vacancy|role|listing|applications?|opening|requisition)(?: posting)? (?:is |has |are |have |has been |have been )?(?:now )?(?:closed|expired|filled|no longer (?:available|open|accepting applications|active))|no longer accepting applications|applications? (?:are |is )?no longer (?:being )?accepted)\b",
    re.IGNORECASE,
)
SIGNIN = re.compile(
    r"(?:sign in|log in|login|subscribe) (?:to|for) (?:see|view|read|access|continue)|verify you are human|access denied|enable javascript to continue",
    re.IGNORECASE,
)
REQ = r"(?:minimum |basic |essential |required |mandatory |key |technical |job )?(?:requirements?|qualifications?|skills?|experience|competencies)|what (?:we.re looking for|you.ll need|you bring)|who you are|must[- ]haves?(?: skills?)?|you should have|you have|required"
PREF = r"preferred(?: skills?| qualifications?| requirements?| experience)?|desirable(?: skills)?|nice[- ]to[- ]haves?(?: skills?)?|bonus(?: points)?|good to have|optional"
RULE = re.compile(
    r"\b(?:eligib\w+|deadlines?|apply (?:by|before)|closing date|applications? (?:close|due)|valid through|last date|visa|sponsor\w*|citizen\w*|(?:work|employment) authori\w+|authori[sz]ed to work|right to work|work permits?|residen\w*|relocat\w*|must (?:live|be based)|(?:in[- ]office|hybrid|on[- ]site|remote|time zone|clearance)|graduate\w*|graduation|batch|degree|bachelor\w*|master['’]?s|enroll\w*|enrolment|CGPA|GPA|BCA|MCA|B\.?Tech|class of|start date|availability|(?:years?|months?) (?:of )?(?:\w+ ){0,3}experience|(?:\d+|one|two|three|four|five)\+?\s+(?:yrs?|years?|months?)|internship eligibility)\b",
    re.IGNORECASE,
)
STOP = re.compile(
    r"^(?:benefits?|perks|responsibilities|what (?:we offer|you.ll do)|about .+|compensation|salary|how to apply|equal opportunity|your role|the role|our offer|location|employment type|job description|duties|why .+|pay and benefits|eligibility|logistics|application deadline|deadline|additional information|apply now)\s*:?",
    re.IGNORECASE,
)


def extract(jd, deadline="", closed=False):
    buckets = {"required": [], "preferred": [], "rules": []}

    def add(key, text):
        if text and text not in buckets[key]:
            buckets[key].append(text)

    if deadline:
        add("rules", f"Valid through: {deadline}")
        try:
            until = datetime.fromisoformat(deadline)
            expired = (
                until < datetime.now(UTC)
                if until.tzinfo
                else until.date() < date.today()
            )
            closed = closed or expired
        except ValueError:
            pass
    section = None
    jd = re.sub(
        r"(?<=[.;]) +(?=(?:preferred|required|eligibility|deadline|location|job id|nice to have)\b)",
        "\n",
        jd,
        flags=re.IGNORECASE,
    )
    jd = re.sub(
        r"^(application deadline|deadline|apply by):?[ \t]*\n[ \t]*",
        r"\1: ",
        jd,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    for raw in jd.splitlines():
        line = clean(raw).lstrip("•*-– ")
        if not line:
            continue
        if re.match(
            r"^(?:eligibility|work authori[sz]ation|deadline|application deadline|logistics|visa|location|job id|job location)(?:$|\s*:)",
            line,
            re.IGNORECASE,
        ):
            section = None
            if not re.match("job id|location|job location", line, re.IGNORECASE):
                section = "rules"
                if ":" in line and line.split(":", 1)[1].strip():
                    add("rules", line)
                    section = None
            continue
        for key, pattern in (("preferred", PREF), ("required", REQ)):
            match = re.fullmatch(
                f"(?:{pattern})" + r"\s*(?::\s*(.*))?", line, re.IGNORECASE
            )
            if match:
                section = key
                line = (match[1] or "").strip()
                break
        else:
            if STOP.match(line):
                section = None
        if not line:
            continue
        for part in (
            re.split(r"(?<=[.!?;])\s+(?=[A-Z])", line) if not section else [line]
        ):
            if RULE.search(part):
                add("rules", part)
            if section == "rules":
                add("rules", part)
            elif re.search(
                r"preferred|nice to have|is a plus|bonus points|desirable",
                part,
                re.IGNORECASE,
            ):
                add("preferred", part)
            elif section:
                add(section, part)
            elif re.search(
                r"\b(required|must have|proficiency in|familiarity with|experience (?:with|in)|knowledge of|you need)\b",
                part,
                re.IGNORECASE,
            ):
                add("required", part)
    return {**buckets, "closed": bool(closed or CLOSED.search(jd))}


def labeled(jd, field):
    found = re.search(
        rf"^(?:{field})[ \t]*:[ \t]*([^\n]{{1,160}})$", jd, re.MULTILINE | re.IGNORECASE
    )
    return clean(found[1]) if found else ""


def parse_page(markup):
    try:
        root = html.fromstring(markup)
    except (etree.ParserError, ValueError):
        raise ValueError("This page has no readable job description.") from None
    jobs = []
    for script in root.xpath('//script[contains(@type,"ld+json")]'):
        try:
            jobs.extend(postings(json.loads(script.text or "")))
        except (ValueError, RecursionError):
            continue
    if len(jobs) > 1:
        raise ValueError(
            "This link contains multiple jobs. Open one individual posting."
        )
    job = jobs[0] if jobs else {}
    candidates = root.xpath(
        '//*[@itemprop="description" or @id="job-description" or @id="content" or contains(@class,"job-description")]'
    )
    scope = (candidates or root.xpath("//main|//article") or [root])[0]
    headings = root.xpath("//h1")
    title = clean(headings[0].text_content()) if len(headings) == 1 else ""
    if title.lower() in {
        "careers",
        "job details",
        "open roles",
        "job description",
        "job opening",
        "apply now",
        "jobs",
    }:
        title = ""
    desc = job.get("description")
    if isinstance(desc, str) and desc.strip():
        jd = visible(html.fragment_fromstring(desc, create_parent="div"))
    else:
        jd = visible(scope)
    page = visible(root)
    closed = CLOSED.search(page)
    if (
        SIGNIN.search(page[:1200]) or job.get("isAccessibleForFree") is False
    ) and not closed:
        raise ValueError("The site requires sign-in or blocks access.")
    deadline = clean(job.get("validThrough"))
    for place in as_list(job.get("applicantLocationRequirements")):
        restriction = location_of(place)
        if restriction and restriction not in jd:
            jd += f"\nEligibility: Applicant location — {restriction}"
    for key, prefix in (
        ("skills", "Skills"),
        ("qualifications", "Qualifications"),
        ("experienceRequirements", "Experience"),
        ("educationRequirements", "Education"),
        ("eligibilityToWorkRequirement", "Eligibility"),
    ):
        for value in as_list(job.get(key)):
            entry = clean(value)
            if entry and entry not in jd:
                jd += f"\n{prefix}: {entry}"
    if len(jd) > 60000:
        raise ValueError("This page is too long to isolate a single posting.")
    facts = extract(jd, deadline, closed)
    if not facts["closed"] and (
        len(jd) < 90
        or (
            not job
            and not (
                facts["preferred"]
                or facts["required"]
                or re.search(
                    r"responsibilities|about the role|what you.ll do", jd, re.IGNORECASE
                )
            )
        )
    ):
        raise ValueError("No individual job description was exposed by this page.")
    company = job.get("hiringOrganization")
    ident = job.get("identifier")
    if isinstance(ident, dict):
        ident = ident.get("value")
    location = "; ".join(
        filter(None, map(location_of, as_list(job.get("jobLocation"))))
    )
    if job.get("jobLocationType") == "TELECOMMUTE":
        location = ("Remote · " + location).rstrip(" ·")
    return dict(
        jd=jd,
        role=clean(job.get("title"))
        or labeled(jd, "job title|role")
        or (title if not closed else ""),
        company=clean(company.get("name") if isinstance(company, dict) else company)
        or labeled(page, "company|employer"),
        jobId=(
            str(ident)
            if isinstance(ident, (str, int))
            else labeled(page, "job id|requisition id|job number")
        ),
        location=location or labeled(page, "location|job location"),
        deadline=deadline,
        **facts,
    )
