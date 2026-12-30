import warnings
from dataclasses import dataclass, field
from typing import Optional, Self, TextIO, Union

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

from .body import _Edition, _Head
from .header import _History, _ProfileDesc
from .normalize import _normalize, _normalized_get_text, _must_find_sub_tag


@dataclass
class EpiDoc:

    title: Optional[str] = None
    idno: dict[str, str] = field(default_factory=dict)
    authority: Optional[str] = None
    availability: Optional[str] = None
    material: Optional[str] = None
    origin_dates: list[dict[str, str]] = field(default_factory=list)
    origin_place: dict[str, str] = field(default_factory=dict)
    provenances: dict[str, list[dict[str, Union[str, list]]]] = field(default_factory=dict)
    terms: list[dict[str, str]] = field(default_factory=list)
    languages: dict[str, str] = field(default_factory=dict)
    commentary: Optional[str] = None
    edition_language: Optional[str] = None
    edition_foreign_languages: dict[str, int] = field(default_factory=dict)
    reprint_from: list[str] = field(default_factory=list)
    reprint_in: list[str] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        title: str,
        idno: dict[str, str],
        authority: Optional[str] = None,
        availability: Optional[str] = None,
        material: Optional[str] = None,
        origin_dates: Optional[list[dict[str, str]]] = None,
        origin_place: Optional[dict[str, str]] = None,
        provenances: Optional[dict[str, list[dict[str, Union[str, list]]]]] = None,
        terms: Optional[list[dict[str, str]]] = None,
        languages: Optional[dict[str, str]] = None,
        commentary: Optional[str] = None,
        edition_language: Optional[str] = None,
        edition_foreign_languages: Optional[dict[str, int]] = None,
        reprint_from: Optional[list[str]] = None,
        reprint_in: Optional[list[str]] = None,
    ) -> Self:
        """Kept for backwards compatibility: unlike the constructor, it accepts None for collection fields."""
        return cls(
            title=title,
            idno=idno,
            authority=authority,
            availability=availability,
            material=material,
            origin_dates=origin_dates if origin_dates is not None else [],
            origin_place=origin_place if origin_place is not None else {},
            provenances=provenances if provenances is not None else {},
            terms=terms if terms is not None else [],
            languages=languages if languages is not None else {},
            commentary=commentary,
            edition_language=edition_language,
            edition_foreign_languages=edition_foreign_languages if edition_foreign_languages is not None else {},
            reprint_from=reprint_from if reprint_from is not None else [],
            reprint_in=reprint_in if reprint_in is not None else [],
        )

    def __repr__(self) -> str:
        return f'<EpiDoc "{self.title}">'


def load(fp: TextIO) -> EpiDoc:
    return loads(fp.read())


def loads(s: str) -> EpiDoc:
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    soup = BeautifulSoup(s, features="lxml")
    doc = EpiDoc()

    teiheader = _must_find_sub_tag(soup, "teiheader")
    filedesc = _must_find_sub_tag(teiheader, "filedesc")
    title = _must_find_sub_tag(filedesc, "titlestmt", "title")
    doc.title = title.getText()
    idnos = {}
    publication_stmt = _must_find_sub_tag(filedesc, "publicationstmt")
    for idno in publication_stmt.find_all("idno"):
        typ = _normalize(idno.attrs.get("type"))
        if not typ:
            continue
        value = _normalize(idno.getText())
        if not value:
            continue
        idnos[typ] = value
    doc.idno = idnos
    authority = publication_stmt.find("authority")
    if isinstance(authority, Tag):
        doc.authority = _normalized_get_text(authority)
    availability = publication_stmt.availability
    if availability:
        availability_text = _normalized_get_text(availability)
        license = availability.find("ref", type="license")
        if availability_text and isinstance(license, Tag):
            license_target = license.attrs.get("target")
            if license_target:
                availability_text += f" {license_target}"
        doc.availability = availability_text

    sourcedesc = filedesc.sourcedesc
    if sourcedesc:
        msdesc = sourcedesc.msdesc
        if msdesc:
            msidentifier = msdesc.msidentifier
            if msidentifier:
                idno = msidentifier.idno
                if idno and hasattr(idno, "type"):
                    if idno.get("type") == "invNo":
                        doc.idno["invno"] = idno.text
            physdesc = msdesc.physdesc
            if physdesc:
                objectdesc = physdesc.objectdesc
                if objectdesc:
                    support = objectdesc.support
                    if support and hasattr(support, "material"):
                        doc.material = _normalize(_normalized_get_text(support.material))

            history = msdesc.history
            if history:
                doc.origin_dates = _History.origin_dates(history)
                doc.origin_place = _History.origin_place(history)
                doc.provenances = _History.provenances(history)

    profile_desc = teiheader.profiledesc
    if profile_desc:
        doc.languages = _ProfileDesc.lang_usage(profile_desc)
        doc.terms = _ProfileDesc.keyword_terms(profile_desc)

    body = _must_find_sub_tag(soup, "body")
    commentary = body.find("div", type="commentary", subtype="general")
    if isinstance(commentary, Tag):
        doc.commentary = _normalized_get_text(commentary)
    doc.edition_language = _Edition.language(body)
    doc.edition_foreign_languages = _Edition.foreign_languages(body)

    doc.reprint_from = _Head.reprint_from(body)
    doc.reprint_in = _Head.reprint_in(body)

    return doc
