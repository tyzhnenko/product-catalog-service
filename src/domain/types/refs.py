from typing import Annotated

from pydantic import Field

type ObjectIdRef = Annotated[
    str,
    Field(
        pattern=r"^[0-9a-fA-F]{24}$",
        description="24-character hex ObjectId",
    ),
]

SLUG_REF_PATTERN = r"^s-.{1,512}$"

type SlugRef = Annotated[
    str,
    Field(
        pattern=SLUG_REF_PATTERN,
        description="Slug ref, prefixed with 's-'",
    ),
]
