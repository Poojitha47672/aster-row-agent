import re
import glob
import os
from dataclasses import dataclass, field


@dataclass
class Chunk:
    doc_id: str
    heading: str
    text: str
    metadata: dict = field(default_factory=dict)


def parse_front_matter(raw_text: str):
    # front matter looks like: --- \n key: value \n --- \n rest of file
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", raw_text, re.DOTALL)
    if not match:
        return {}, raw_text

    front_matter_raw, body = match.groups()

    metadata = {}
    for line in front_matter_raw.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip()] = value.strip()

    return metadata, body


def split_into_chunks(body_text: str):
    heading_pattern = re.compile(r"^##\s+(.+)$", re.MULTILINE)
    matches = list(heading_pattern.finditer(body_text))

    sections = []

    if not matches:
        cleaned = body_text.strip()
        if cleaned:
            sections.append(("Full Document", cleaned))
        return sections

    intro = body_text[: matches[0].start()].strip()
    intro = re.sub(r"^#\s+.+$", "", intro, flags=re.MULTILINE).strip()
    if intro:
        sections.append(("Intro", intro))

    for i, m in enumerate(matches):
        heading_text = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body_text)
        section_text = body_text[start:end].strip()
        if section_text:
            sections.append((heading_text, section_text))

    return sections


def load_knowledge_base(folder_path: str) -> list[Chunk]:
    chunks = []

    for filepath in sorted(glob.glob(os.path.join(folder_path, "*.md"))):
        doc_id = os.path.basename(filepath)
        with open(filepath, "r", encoding="utf-8") as f:
            raw = f.read()

        metadata, body = parse_front_matter(raw)
        sections = split_into_chunks(body)

        for heading, text in sections:
            chunks.append(Chunk(doc_id=doc_id, heading=heading, text=text, metadata=metadata))

    return chunks


if __name__ == "__main__":
    kb_path = os.path.join(os.path.dirname(__file__), "..", "knowledge-base")
    all_chunks = load_knowledge_base(kb_path)

    print(f"Loaded {len(all_chunks)} chunks from knowledge-base/\n")

    for c in all_chunks[:4]:
        print(f"--- {c.doc_id} :: {c.heading} ---")
        print(f"metadata: {c.metadata}")
        print(f"text: {c.text[:120]}...")
        print()