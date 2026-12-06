"""PNML interchange and the plain P/T expansion of a Strategic Petri Net.

`to_pnml(net)` writes ISO/IEC 15909-2 PNML (P/T net type). Read arcs and
inhibitor arcs use the common `<type value="test|inhibitor"/>` arc extension
(PIPE, TAPAAL, GreatSPN); dispatch class, priority, guard and the `once` /
capacity attributes travel in a `<toolspecific tool="StratagemDSL">` block,
so tools that ignore it still see a faithful net *structure*.

Document IDs use disjoint ordinal namespaces: n0 (net), page0, p0... (places),
t0... (transitions), a1... (arcs), in IR iteration order. Names remain in
<name>; arc endpoints use the same per-document node maps, never name cleaning.

`expand_plain(net)` removes the two non-standard place rules so external
P/T tools explore the same token rules:

  capacity c on p   complement place p~ with c - m0(p) tokens; a transition
                    whose net effect on p is +d consumes d from p~, -d refills it
  once p            complement place p^ (1 token while p was never entered);
                    each transition producing into p splits into a "fresh"
                    variant (consumes p^, produces p) and a "stale" variant
                    (inhibited by p^, drops the token)
  halting           place halt; every transition is inhibited by it and
                    every arc into a terminal also produces into it (the
                    clearing of other places is not expressible without
                    reset arcs; the halted net simply stops)

Auxiliary names prefer p~, p^, halt and transition#flags. All original node
names are reserved first; collisions take the first free #1, #2, ... suffix.
Every generated name is reserved immediately and all arcs use its allocation.

Guards, priorities and maximal progress are deliberately *not* expanded: the
plain net is the untimed, guard-free skeleton (every guard may be true).
"""
from __future__ import annotations

from itertools import product
from xml.etree import ElementTree as ET

from stratagemdsl.frontend.unparse import _print_expr
from stratagemdsl.net.model import IMMEDIATE, NetArc, NetPlace, NetTransition, PetriNet

PTNET = "http://www.pnml.org/version-2009/grammar/ptnet"


def _fresh_name(preferred: str, used: set[str]) -> str:
    name = preferred
    suffix = 0
    while name in used:
        suffix += 1
        name = f"{preferred}#{suffix}"
    used.add(name)
    return name


def to_pnml(net: PetriNet, *, plain: bool = False) -> str:
    if plain:
        net = expand_plain(net)
    place_ids = {p.id: f"p{i}" for i, p in enumerate(net.places.values())}
    transition_ids = {t.id: f"t{i}" for i, t in enumerate(net.transitions)}
    root = ET.Element("pnml", xmlns="http://www.pnml.org/version-2009/grammar/pnml")
    n = ET.SubElement(root, "net", id="n0", type=PTNET)
    ET.SubElement(ET.SubElement(n, "name"), "text").text = net.name
    page = ET.SubElement(n, "page", id="page0")
    for p in net.places.values():
        el = ET.SubElement(page, "place", id=place_ids[p.id])
        ET.SubElement(ET.SubElement(el, "name"), "text").text = p.id
        if p.initial:
            ET.SubElement(ET.SubElement(el, "initialMarking"), "text").text = str(p.initial)
        ts = ET.SubElement(el, "toolspecific", tool="StratagemDSL", version="0.6")
        ET.SubElement(ts, "place", kind=p.kind, origin=p.origin, once=str(p.once).lower(),
                      capacity="" if p.capacity is None else str(p.capacity), terminal=p.terminal or "")
    arc_no = 0
    for t in net.transitions:
        el = ET.SubElement(page, "transition", id=transition_ids[t.id])
        ET.SubElement(ET.SubElement(el, "name"), "text").text = t.id
        ts = ET.SubElement(el, "toolspecific", tool="StratagemDSL", version="0.6")
        attrs = {"dispatch": t.dispatch, "priority": str(t.priority), "order": str(t.order),
                 "silent": str(t.silent).lower()}
        if t.event is not None:
            attrs["event"] = _print_expr(t.event)
        if t.guard is not None:
            attrs["guard"] = _print_expr(t.guard)
        ET.SubElement(ts, "transition", **attrs)
        for a in t.inputs:
            arc_no += 1
            arc = ET.SubElement(page, "arc", id=f"a{arc_no}", source=place_ids[a.place], target=transition_ids[t.id])
            if a.weight != 1:
                ET.SubElement(ET.SubElement(arc, "inscription"), "text").text = str(a.weight)
            if a.kind != "normal":
                ET.SubElement(arc, "type", value="test" if a.kind == "read" else "inhibitor")
        for a in t.outputs:
            arc_no += 1
            arc = ET.SubElement(page, "arc", id=f"a{arc_no}", source=transition_ids[t.id], target=place_ids[a.place])
            if a.weight != 1:
                ET.SubElement(ET.SubElement(arc, "inscription"), "text").text = str(a.weight)
    ET.indent(root)
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def from_pnml(text: str) -> dict:
    """Structure of a PNML document: {places: {id: m0}, transitions: [...], arcs: [...]}.

    Enough to round-trip what `to_pnml` writes (used by tests and tools).
    Duplicate document IDs or same-kind display names raise ValueError rather
    than silently merging nodes in this name-keyed structural representation.
    """
    root = ET.fromstring(text)
    ids = set()
    node_names = set()
    places, transitions, arcs = {}, [], []
    names = {}
    for el in root.iter():
        ident = el.get("id")
        if ident is not None:
            if ident in ids:
                raise ValueError(f"Duplicate PNML id: {ident!r}")
            ids.add(ident)
        tag = el.tag.split("}")[-1]
        if tag in ("place", "transition") and el.get("id"):
            name_el = next((c for c in el if c.tag.split("}")[-1] == "name"), None)
            name = next(iter(name_el)).text if name_el is not None else el.get("id")
            if (tag, name) in node_names:
                raise ValueError(f"Duplicate PNML {tag} name: {name!r}")
            node_names.add((tag, name))
            names[el.get("id")] = name
            if tag == "place":
                im = next((c for c in el if c.tag.split("}")[-1] == "initialMarking"), None)
                places[name] = int(next(iter(im)).text) if im is not None else 0
            else:
                transitions.append(name)
    for el in root.iter():
        if el.tag.split("}")[-1] != "arc":
            continue
        weight, kind = 1, "normal"
        for c in el:
            t = c.tag.split("}")[-1]
            if t == "inscription":
                weight = int(next(iter(c)).text)
            elif t == "type":
                kind = {"test": "read", "inhibitor": "inhibit"}.get(c.get("value"), "normal")
        arcs.append((names[el.get("source")], names[el.get("target")], weight, kind))
    return {"places": places, "transitions": transitions, "arcs": arcs}


def expand_plain(net: PetriNet) -> PetriNet:
    out = PetriNet(net.name + "_plain", halting=False, derived=net.derived)
    used = {p.id for p in net.places.values()} | {t.id for t in net.transitions}
    once_places = {}
    capacity_places = {}
    for p in net.places.values():
        out.places[p.id] = NetPlace(p.id, p.kind, p.origin, p.initial, None, False, p.terminal, p.label)
        if p.once:
            name = once_places[p.id] = _fresh_name(p.id + "^", used)
            out.places[name] = NetPlace(name, "control", p.origin, 0 if p.initial else 1, None)
        if p.capacity is not None and not p.once:
            name = capacity_places[p.id] = _fresh_name(p.id + "~", used)
            out.places[name] = NetPlace(name, "control", p.origin, p.capacity - p.initial, None)
    if net.halting:
        halt = _fresh_name("halt", used)
        out.places[halt] = NetPlace(halt, "control", "", 0, None)

    for t in net.transitions:
        once_outs = [a for a in t.outputs if net.places[a.place].once]
        variants = product((True, False), repeat=len(once_outs)) if once_outs else [()]
        for fresh_flags in variants:
            fresh = dict(zip((a.place for a in once_outs), fresh_flags))
            ins = [NetArc(a.place, a.weight, a.kind) for a in t.inputs]
            outs: list[NetArc] = []
            # Capacity complements follow the *net* change of each place, so a
            # self-loop (take one, put one back) needs no free room -- the same
            # rule as TokenGame.enabled (m - consumed + produced <= capacity).
            delta: dict[str, int] = {}
            for a in t.inputs:
                if a.kind == "normal":
                    delta[a.place] = delta.get(a.place, 0) - a.weight
            for a in t.outputs:
                if not net.places[a.place].once:
                    delta[a.place] = delta.get(a.place, 0) + a.weight
            for place, d in delta.items():
                p = net.places[place]
                if p.capacity is None or p.once or d == 0:
                    continue
                (ins if d > 0 else outs).append(NetArc(capacity_places[place], abs(d)))
            for a in t.outputs:
                p = net.places[a.place]
                if p.once:
                    if fresh[a.place]:
                        ins.append(NetArc(once_places[a.place], 1))
                        outs.append(NetArc(a.place, a.weight))
                    else:
                        ins.append(NetArc(once_places[a.place], 1, "inhibit"))
                    continue
                outs.append(NetArc(a.place, a.weight))
            if net.halting:
                ins.append(NetArc(halt, 1, "inhibit"))
                if any(net.places[a.place].terminal and fresh.get(a.place, True) for a in t.outputs):
                    outs.append(NetArc(halt, 1))
            suffix = "" if not once_outs else "#" + "".join("f" if f else "s" for f in fresh_flags)
            name = _fresh_name(t.id + suffix, used) if suffix else t.id
            out.transitions.append(NetTransition(
                name, t.origin, t.dispatch, _merge(ins), _merge(outs), t.priority, t.order,
                silent=t.silent, trigger=t.trigger, guard_static=None if t.guard_static is not False else False))
    return out


def _merge(arcs: list[NetArc]) -> list[NetArc]:
    """Combine normal arcs to the same place (a refill and a take cancel out
    only in the firing rule, so keep both directions separate)."""
    merged: dict[tuple[str, str], int] = {}
    order: list[tuple[str, str]] = []
    for a in arcs:
        k = (a.place, a.kind)
        if k not in merged:
            order.append(k)
            merged[k] = 0
        merged[k] = max(merged[k], a.weight) if a.kind != "normal" else merged[k] + a.weight
    return [NetArc(p, merged[(p, kind)], kind) for p, kind in order]


def plain_reachability(net: PetriNet, limit: int = 200_000) -> set[tuple[tuple[str, int], ...]]:
    """Reachable markings of a plain net under interleaving semantics, every
    guard free (static-false transitions excluded). Markings are sorted
    (place, tokens) tuples of the marked places."""
    places = list(net.places)
    idx = {p: i for i, p in enumerate(places)}
    ts = [t for t in net.transitions if t.guard_static is not False]
    init = tuple(net.places[p].initial for p in places)
    seen = {init}
    stack = [init]
    while stack and len(seen) < limit:
        m = stack.pop()
        for t in ts:
            ok = True
            for a in t.inputs:
                v = m[idx[a.place]]
                if (a.kind in ("normal", "read") and v < a.weight) or (a.kind == "inhibit" and v >= a.weight):
                    ok = False
                    break
            if not ok:
                continue
            nm = list(m)
            for a in t.inputs:
                if a.kind == "normal":
                    nm[idx[a.place]] -= a.weight
            for a in t.outputs:
                nm[idx[a.place]] += a.weight
            nm = tuple(nm)
            if nm not in seen:
                seen.add(nm)
                stack.append(nm)
    return {tuple((places[i], v) for i, v in enumerate(m) if v) for m in seen}
