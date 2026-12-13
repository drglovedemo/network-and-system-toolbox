"""Turning what the owner typed into a host name, for every tool that asks for a site (DNS, Traceroute). No Qt."""
from __future__ import annotations


def clean_name(text: str) -> str:
    """What was typed or pasted → a host name: 'https://www.Example.com/page?x' → 'www.example.com'."""
    name = text.strip().lower()
    if '://' in name:
        name = name.split('://', 1)[1]
    name = name.split('/', 1)[0].split('?', 1)[0].split('#', 1)[0]
    if '@' in name:
        name = name.rsplit('@', 1)[1]
    if name.count(':') == 1:                    # a port: example.com:8080
        name = name.split(':', 1)[0]
    return name.rstrip('.')
