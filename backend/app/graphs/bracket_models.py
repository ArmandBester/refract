"""Explicit source models for generating graph brackets from post-hoc results."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.stats.dunn_models import DunnPosthocParams
from app.stats.dunnett_models import DunnettParams
from app.stats.dunnett_t3_models import DunnettT3Params
from app.stats.fisher_lsd_models import FisherLSDParams
from app.stats.games_howell_models import GamesHowellParams
from app.stats.holm_sidak_models import HolmSidakParams
from app.stats.nemenyi_models import NemenyiParams
from app.stats.newman_keuls_models import NewmanKeulsParams
from app.stats.tamhane_t2_models import TamhaneT2Params
from app.stats.tukey_hsd_models import TukeyHsdParams


class _BracketSourceBase(BaseModel):
    only_significant: bool = True


class TukeyHsdBracketSource(_BracketSourceBase):
    analysis: Literal["tukey-hsd"] = "tukey-hsd"
    params: TukeyHsdParams = Field(default_factory=TukeyHsdParams)


class GamesHowellBracketSource(_BracketSourceBase):
    analysis: Literal["games-howell"] = "games-howell"
    params: GamesHowellParams = Field(default_factory=GamesHowellParams)


class TamhaneT2BracketSource(_BracketSourceBase):
    analysis: Literal["tamhane-t2"] = "tamhane-t2"
    params: TamhaneT2Params = Field(default_factory=TamhaneT2Params)


class FisherLsdBracketSource(_BracketSourceBase):
    analysis: Literal["fisher-lsd"] = "fisher-lsd"
    params: FisherLSDParams = Field(default_factory=FisherLSDParams)


class HolmSidakBracketSource(_BracketSourceBase):
    analysis: Literal["holm-sidak"] = "holm-sidak"
    params: HolmSidakParams = Field(default_factory=HolmSidakParams)


class DunnettT3BracketSource(_BracketSourceBase):
    analysis: Literal["dunnett-t3"] = "dunnett-t3"
    params: DunnettT3Params = Field(default_factory=DunnettT3Params)


class NewmanKeulsBracketSource(_BracketSourceBase):
    analysis: Literal["newman-keuls"] = "newman-keuls"
    params: NewmanKeulsParams = Field(default_factory=NewmanKeulsParams)


class DunnettBracketSource(_BracketSourceBase):
    analysis: Literal["dunnett"] = "dunnett"
    params: DunnettParams = Field(default_factory=DunnettParams)


class DunnBracketSource(_BracketSourceBase):
    analysis: Literal["dunn-posthoc"] = "dunn-posthoc"
    params: DunnPosthocParams = Field(default_factory=DunnPosthocParams)


class NemenyiBracketSource(_BracketSourceBase):
    analysis: Literal["nemenyi"] = "nemenyi"
    params: NemenyiParams = Field(default_factory=NemenyiParams)


PosthocBracketSource = Annotated[
    TukeyHsdBracketSource
    | GamesHowellBracketSource
    | TamhaneT2BracketSource
    | FisherLsdBracketSource
    | HolmSidakBracketSource
    | DunnettT3BracketSource
    | NewmanKeulsBracketSource
    | DunnettBracketSource
    | DunnBracketSource
    | NemenyiBracketSource,
    Field(discriminator="analysis"),
]

__all__ = [
    "DunnBracketSource",
    "DunnettBracketSource",
    "DunnettT3BracketSource",
    "FisherLsdBracketSource",
    "GamesHowellBracketSource",
    "HolmSidakBracketSource",
    "NemenyiBracketSource",
    "NewmanKeulsBracketSource",
    "PosthocBracketSource",
    "TamhaneT2BracketSource",
    "TukeyHsdBracketSource",
]
