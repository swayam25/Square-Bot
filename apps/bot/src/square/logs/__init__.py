"""
Server logs.

Features describe what happened as an `Entry` and call `emit`. The sender filters by settings, queues per channel and
posts batched cards through a webhook.
"""

from square.logs.acting import acted_for, acting
from square.logs.card import Entry, clip, person, person_id, when
from square.logs.catalog import EVENTS, Event, Log
from square.logs.sender import bind, edit, emit, ignored, post, wanted

__all__ = [
    "EVENTS",
    "Entry",
    "Event",
    "Log",
    "acted_for",
    "acting",
    "bind",
    "clip",
    "edit",
    "emit",
    "ignored",
    "person",
    "person_id",
    "post",
    "wanted",
    "when",
]
