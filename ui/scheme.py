"""Reaction scheme for display: reactant structures + arrow (reagents above, solvent and
conditions below) + product structure. Structures are drawn by RDKit as SVG; every name from
the user or a paper is escaped before it is placed in the HTML."""

from __future__ import annotations

import html
import re
from functools import lru_cache
from typing import Optional

from gms.chem.structure import rdkit
from gms.model import Reaction

ABOVE = ("reagent", "catalyst", "base", "additive")
INK = (0.106, 0.141, 0.125)        # the theme's text colour (#1b2420) for bonds and carbon labels


@lru_cache(maxsize=256)
def structure_svg(smiles: str, width: int = 210, height: int = 150) -> Optional[str]:
    """SVG of one molecule (transparent background), or None if RDKit cannot read the SMILES."""
    Chem = rdkit()
    from rdkit.Chem.Draw import rdMolDraw2D
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0:
        return None
    d = rdMolDraw2D.MolDraw2DSVG(width, height)
    o = d.drawOptions()
    o.clearBackground = False
    o.bondLineWidth = 2
    o.padding = 0.08
    o.fixedBondLength = 26          # same bond length in every structure, so sizes are comparable
    o.updateAtomPalette({6: INK})
    o.setSymbolColour(INK)
    d.DrawMolecule(rdMolDraw2D.PrepareMolForDrawing(mol))
    d.FinishDrawing()
    svg = d.GetDrawingText()
    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
    return svg.replace("<svg ", '<svg class="gms-mol" role="img" ', 1)


_MD = {c: f"&#{ord(c)};" for c in "\\`*_{}[]()#+!|~$"}


def text(x) -> str:
    """Plain text for HTML that Streamlit also reads as Markdown: HTML special characters and
    Markdown characters become entities, so a name can never become a tag, a link or formatting."""
    return "".join(_MD.get(ch) or html.escape(ch, quote=True) for ch in str(x))


_esc = text


def _name(name: str, mark: Optional[str]) -> str:
    return f'<span class="gms-chg {mark}">{_esc(name)}</span>' if mark else _esc(name)


def _molecule(c, mark: Optional[str] = None) -> str:
    svg = structure_svg(c.smiles) if c.smiles else None
    pic = svg or '<div class="gms-mol-missing">structure not recognised</div>'
    return f'<figure class="gms-sch-mol">{pic}<figcaption>{_name(c.name, mark)}</figcaption></figure>'


def _conditions(r: Reaction) -> list[str]:
    out = []
    if r.temperature_c is not None:
        out.append("reflux" if r.reflux else f"{r.temperature_c:g} °C")
    elif r.reflux:
        out.append("reflux")
    if r.time_h is not None:
        out.append(f"{r.time_h:g} h")
    if r.atmosphere and r.atmosphere not in ("air", "not stated"):
        out.append(r.atmosphere)
    return out


def scheme_html(r: Reaction, compact: bool = False, marked: frozenset = frozenset(),
                mark: str = "new") -> str:
    """The scheme as one HTML block. Reactants and product are drawn; reagents, catalysts,
    bases and additives are named above the arrow; reaction solvents and conditions below.
    Materials whose name is in `marked` are highlighted ("new": added; "old": replaced)."""
    m = lambda name: mark if name in marked else None
    reactants = r.by_role("reactant")
    product = r.product
    above = [_name(c.name, m(c.name)) for c in r.by_role(*ABOVE)]
    below = [_name(c.name, m(c.name)) for c in r.by_role("reaction_solvent")] + [_esc(x) for x in _conditions(r)]
    left = '<span class="gms-sch-plus">+</span>'.join(_molecule(c, m(c.name)) for c in reactants) or \
        '<div class="gms-mol-missing">no reactant</div>'
    right = _molecule(product) if product else '<div class="gms-mol-missing">no product</div>'
    arrow = (f'<div class="gms-sch-arrow"><div class="a">{"<br>".join(above)}</div>'
             '<div class="line"></div>'
             f'<div class="b">{"<br>".join(below)}</div></div>')
    return (f'<div class="gms-scheme{" compact" if compact else ""}" aria-label="Reaction scheme">'
            f'{left}{arrow}{right}</div>')


def changed_names(original: Reaction, edited: Reaction) -> tuple[frozenset, frozenset]:
    """(names only in the original, names only in the edited copy), compared by name and role."""
    a = {(c.name, c.role) for c in original.components}
    b = {(c.name, c.role) for c in edited.components}
    return frozenset(n for n, _ in a - b), frozenset(n for n, _ in b - a)
