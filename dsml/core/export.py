"""The two export shapes: an address string to paste, and a CSV to keep.

They differ on blank emails on purpose. The address string SKIPS them and
reports how many, because pasting an empty slot into a To: field is a silent
half-send. The CSV KEEPS them, because the file is a record and a gap in it
is information.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Sequence

from dsml.core.model import Member

HEADER = ("Username", "Name", "Email", "Department")
DELIMITER = "; "
# Windows forbids these in a filename; a list called "Dev / SQA" would
# otherwise produce a save dialog that fails on OK with a message naming
# neither the character nor the list.
_FORBIDDEN = '<>:"/\\|?*'


def addresses_string(members: Sequence[Member], delimiter: str = DELIMITER
                     ) -> tuple[str, int]:
    """Return (joined addresses, number skipped for a blank address)."""
    usable = [m.email.strip() for m in members if m.email.strip()]
    return delimiter.join(usable), len(members) - len(usable)


def csv_text(members: Sequence[Member]) -> str:
    """RFC 4180 CSV with CRLF line endings, header included.

    Built with the csv module rather than f-strings: a display name containing
    a comma or a quote is not hypothetical, and hand-rolled joining is how a
    roster export turns into a column-shifted file nobody notices until the
    wrong people get mailed.
    """
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(HEADER)
    for member in members:
        writer.writerow((member.username, member.display_name, member.email,
                         member.department))
    return buffer.getvalue()


def default_filename(list_name: str, today: str) -> str:
    """`<list>-<YYYY-MM-DD>.csv`, with characters Windows rejects replaced."""
    safe = "".join("-" if c in _FORBIDDEN else c for c in list_name).strip()
    return f"{safe or 'mailing-list'}-{today}.csv"
